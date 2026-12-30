"""Roda as 10 perguntas do gabarito nas versoes extrativa e gerada e monta
a tabela comparativa (fidelidade, custo e latencia).

Uso:
  export BEDROCK_MODEL_ID=<modelo liberado>
  export PRECO_ENTRADA_1M=<US$ por 1M tokens de entrada>
  export PRECO_SAIDA_1M=<US$ por 1M tokens de saida>
  python comparar_versoes.py caminho/perguntas_gabarito.csv

Grava saidas_parte4.md (NAO sobrescreve o saidas.md da entrega).
"""
import os
import re
import sys
import time
import unicodedata

import pandas as pd

import p0_leitura
import p1_chunking
import p2_indexacao
import p3_recuperacao
import p4_resposta as p4

DIR = os.path.dirname(os.path.abspath(__file__))


def normalizar(texto):
    sem_acento = unicodedata.normalize("NFD", texto)
    return "".join(c for c in sem_acento if unicodedata.category(c) != "Mn").lower()


def fidelidade_auto(resposta, chunk):
    """Verificacao automatica (apoio): numeros e palavras da resposta no trecho."""
    r, c = normalizar(resposta), normalizar(chunk)
    nums_ok = set(re.findall(r"\d+", r)) <= set(re.findall(r"\d+", c))
    palavras = [p for p in re.findall(r"[a-z]{4,}", r)]
    cobertura = (sum(p in c for p in palavras) / len(palavras)) if palavras else 1.0
    return "sim" if (nums_ok and cobertura >= 0.7) else "revisar"


def ms(t0):
    return (time.perf_counter() - t0) * 1000


def fmt_custo(v):
    return "n/d" if v is None else f"{v:.6f}"


def main(s3=None, cliente=None, caminho_gab=None, saida=None):
    caminho_gab = caminho_gab or (sys.argv[1] if len(sys.argv) > 1 else "perguntas_gabarito.csv")
    saida = saida or os.path.join(DIR, "saidas_parte4.md")

    df_meta = p0_leitura.carregar_corpus(s3)
    df_chunks = p1_chunking.criar_chunks(df_meta)
    vet, mat = p2_indexacao.construir_indice_escolhido(df_chunks)
    p3_recuperacao.configurar(df_chunks, vet, mat)
    df_gab = pd.read_csv(caminho_gab, encoding="utf-8")
    assert {"pergunta_id", "pergunta", "doc_esperado"} <= set(df_gab.columns), \
        "perguntas_gabarito.csv invalido: use o arquivo do pacote de insumos do desafio"
    assert list(df_gab["pergunta_id"]) == [f"P{i:02d}" for i in range(1, 11)], \
        "o gabarito deve ter as perguntas P01 a P10"

    # Confere se o threshold ainda separa a P10 das perguntas com resposta
    # nos dados atuais (mesma checagem do Bootcamp).
    topo = {q["pergunta_id"]: p3_recuperacao.buscar(q["pergunta"], k=1).iloc[0]
            for _, q in df_gab.iterrows()}
    score_p10 = topo["P10"]["score"]
    menor_resp = min(v["score"] for k, v in topo.items() if k != "P10")
    assert score_p10 < p4.THRESHOLD <= menor_resp, (
        f"threshold {p4.THRESHOLD} fora da folga: P10={score_p10:.2f}, "
        f"menor score com resposta={menor_resp:.2f}")
    acertos = sum(topo[q["pergunta_id"]]["doc_id"] == q["doc_esperado"]
                  for _, q in df_gab.iterrows() if q["pergunta_id"] != "P10")
    print(f"Verificacao: Hit@1 = {acertos} de 9; P10 = {score_p10:.2f}; "
          f"menor score com resposta = {menor_resp:.2f}; threshold = {p4.THRESHOLD:.2f}")
    cliente = cliente or p4.criar_cliente_bedrock()

    linhas, blocos = [], []
    custo_total = 0.0
    for _, q in df_gab.iterrows():
        t0 = time.perf_counter()
        ext = p4.montar_resposta(q["pergunta"], modo="extrativa")
        lat_ext = ms(t0)
        t0 = time.perf_counter()
        ger = p4.montar_resposta(q["pergunta"], modo="gerada", cliente=cliente)
        lat_ger = ms(t0)
        custo = p4.custo_usd(ger["tokens_entrada"], ger["tokens_saida"])
        custo_total += custo or 0.0
        if ger["status"] == "encontrado":
            fid = fidelidade_auto(ger["resposta"], ger["chunk"])
        else:
            fid = "n/a"
        linhas.append(
            f"| {q['pergunta_id']} | {q['doc_esperado']} | {ext['status']} | {ger['status']} "
            f"| {ger['doc_id'] or 'nenhuma'} | {ger['score']:.2f} "
            f"| {ger['tokens_entrada']}/{ger['tokens_saida']} | {lat_ext:.0f} | {lat_ger:.0f} "
            f"| {fmt_custo(custo)} | {fid} | |")
        blocos.append(f"### {q['pergunta_id']}\n\nVersão extrativa:\n\n```\n{p4.formatar(ext)}\n```\n\n"
                      f"Versão gerada:\n\n```\n{p4.formatar(ger)}\n```\n")
        if q["pergunta_id"] == "P10":
            assert ger["status"] == "nao_encontrado" and ger["tokens_entrada"] == 0, \
                "P10 deveria ser nao_encontrado sem chamar o modelo"

    cab = ("| Pergunta | Doc esperado | STATUS extrativa | STATUS gerada | Fonte | Score "
           "| Tokens ent/saída | Latência extrativa (ms) | Latência gerada (ms) "
           "| Custo gerada (US$) | Fidelidade (automática) | Fidelidade (revisão manual) |\n"
           "|---|---|---|---|---|---|---|---|---|---|---|---|\n")
    md = (
        "## Parte 4: assistente no Bedrock\n\n"
        f"Modelo: `{p4.MODEL_ID}` (região {p4.REGIAO}, API Converse, temperatura 0).\n\n"
        f"Corpus e metadados lidos de `s3://{p0_leitura.BUCKET}/raw/`. Threshold: {p4.THRESHOLD:.2f}. "
        "A função `buscar()` não foi alterada.\n\n"
        "### Saída das 10 perguntas nas duas versões\n\n" + "\n".join(blocos) + "\n"
        "### Tabela comparativa\n\n" + cab + "\n".join(linhas) + "\n\n"
        f"Custo total estimado da versão gerada nas 10 perguntas: US$ {custo_total:.6f}.\n\n"
        "A latência da versão gerada inclui a busca mais a chamada ao modelo; a da extrativa "
        "inclui só a busca. A P10 fica abaixo do threshold nas duas versões e o modelo não é chamado.\n")
    with open(saida, "w", encoding="utf-8") as f:
        f.write(md)
    print(md)
    print("Gravado em:", saida)


if __name__ == "__main__":
    main()