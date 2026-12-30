# Parte 4: resposta extrativa e resposta gerada.

import math
import os

import boto3

from p3_recuperacao import buscar

MSG_NAO_ENCONTRADO = ("Não encontrei essa informação nas políticas vigentes. "
                      "Procure a área de Pessoas e Cultura.")

THRESHOLD = 0.28

REGIAO = os.environ.get("AWS_REGION", "us-east-1")
# Id do modelo
MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "")
# Precos em US$ por 1 milhao de tokens.
PRECO_ENTRADA_1M = float(os.environ.get("PRECO_ENTRADA_1M", "nan"))
PRECO_SAIDA_1M = float(os.environ.get("PRECO_SAIDA_1M", "nan"))

SINAL_NAO_ENCONTRADO = "NAO_ENCONTRADO"
SISTEMA = (
    "Você responde perguntas sobre políticas internas da Horizonte Tech usando "
    "SOMENTE o trecho fornecido. Responda em português, em no máximo duas frases, "
    "sem acrescentar nenhuma informação que não esteja no trecho. "
    f"Se o trecho não contiver a resposta, responda exatamente: {SINAL_NAO_ENCONTRADO}."
)


def criar_cliente_bedrock():
    return boto3.client("bedrock-runtime", region_name=REGIAO)


def custo_usd(tokens_entrada, tokens_saida):
    """Custo estimado da chamada; None se os precos nao foram informados."""
    if math.isnan(PRECO_ENTRADA_1M) or math.isnan(PRECO_SAIDA_1M):
        return None
    return (tokens_entrada * PRECO_ENTRADA_1M + tokens_saida * PRECO_SAIDA_1M) / 1e6


def gerar_texto(cliente, pergunta, fonte, trecho):
    """Chama o modelo e devolve texto, tokens e latencia."""
    if not MODEL_ID:
        raise RuntimeError("Defina a variavel BEDROCK_MODEL_ID com o modelo liberado.")
    usuario = f"Trecho ({fonte}):\n{trecho}\n\nPergunta: {pergunta}"
    resp = cliente.converse(
        modelId=MODEL_ID,
        system=[{"text": SISTEMA}],
        messages=[{"role": "user", "content": [{"text": usuario}]}],
        inferenceConfig={"maxTokens": 300, "temperature": 0},
    )
    return {
        "texto": resp["output"]["message"]["content"][0]["text"].strip(),
        "tokens_entrada": resp["usage"]["inputTokens"],
        "tokens_saida": resp["usage"]["outputTokens"],
        "latencia_modelo_ms": resp["metrics"]["latencyMs"],
    }


def montar_resposta(pergunta, modo="gerada", cliente=None):
    """Busca o melhor chunk vigente e decide entre encontrado e nao_encontrado."""
    melhor = buscar(pergunta, k=1).iloc[0]
    base = {"pergunta": pergunta, "score": melhor["score"], "chunk": melhor["texto"],
            "tokens_entrada": 0, "tokens_saida": 0, "latencia_modelo_ms": 0}
    if melhor["score"] < THRESHOLD:
        return {**base, "resposta": MSG_NAO_ENCONTRADO, "fonte": "nenhuma",
                "status": "nao_encontrado", "doc_id": None}

    fonte = f"{melhor['doc_id']} | {melhor['titulo']} | Seção: {melhor['secao']}"
    if modo == "extrativa":
        resposta = melhor["texto"]
    else:
        cliente = cliente or criar_cliente_bedrock()
        g = gerar_texto(cliente, pergunta, fonte, melhor["texto"])
        base.update(tokens_entrada=g["tokens_entrada"], tokens_saida=g["tokens_saida"],
                    latencia_modelo_ms=g["latencia_modelo_ms"])
        if SINAL_NAO_ENCONTRADO in g["texto"]:
            return {**base, "resposta": MSG_NAO_ENCONTRADO, "fonte": "nenhuma",
                    "status": "nao_encontrado", "doc_id": None}
        resposta = g["texto"]
    return {**base, "resposta": resposta, "fonte": fonte,
            "status": "encontrado", "doc_id": melhor["doc_id"]}


def formatar(r):
    """Modelo de saida acessivel: texto puro com exatamente cinco campos."""
    return (f"PERGUNTA: {r['pergunta']}\n"
            f"RESPOSTA: {r['resposta']}\n"
            f"FONTE: {r['fonte']}\n"
            f"SCORE: {r['score']:.2f}\n"
            f"STATUS: {r['status']}")


def responder(pergunta, modo="gerada", cliente=None):
    """Versao gerada por padrao; modo='extrativa' reproduz o Bootcamp."""
    return formatar(montar_resposta(pergunta, modo, cliente))