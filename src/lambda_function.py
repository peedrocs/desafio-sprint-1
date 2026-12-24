"""Lambda de ingestao por evento: raw -> trusted.

Gatilho: S3 ObjectCreated no prefixo raw/.
- raw/metadados.csv        -> trusted/documentos/documentos.parquet
- raw/<arquivo>.md         -> trusted/chunks/status=<status>/<doc_id>.parquet
Idempotencia: a chave de saida e deterministica, entao reenviar o mesmo
arquivo sobrescreve o resultado em vez de duplicar.
"""
import io
import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import unquote_plus

import pandas as pd

COLUNAS_DOCUMENTOS = ["doc_id", "titulo", "area_responsavel",
                      "vigencia_inicio", "versao", "status", "arquivo"]
CHAVE_METADADOS = "raw/metadados.csv"
CHAVE_DOCUMENTOS = "trusted/documentos/documentos.parquet"


def log(**campos):
    print(json.dumps(campos, ensure_ascii=False))


def ler_metadados(s3, bucket):
    corpo = s3.get_object(Bucket=bucket, Key=CHAVE_METADADOS)["Body"].read()
    df = pd.read_csv(io.BytesIO(corpo), dtype=str, encoding="utf-8")
    df.columns = [c.strip() for c in df.columns]
    return df[COLUNAS_DOCUMENTOS]


def separar_secoes(texto):
    """Uma secao por titulo '## '. O cabecalho antes do primeiro '##' nao conta."""
    secoes, titulo, linhas = [], None, []
    for linha in texto.splitlines():
        if linha.startswith("## "):
            if titulo is not None:
                secoes.append((titulo, "\n".join(linhas).strip()))
            titulo, linhas = linha[3:].strip(), []
        elif titulo is not None:
            linhas.append(linha)
    if titulo is not None:
        secoes.append((titulo, "\n".join(linhas).strip()))
    return secoes


def montar_chunks(doc_id, texto):
    secoes = separar_secoes(texto)
    return pd.DataFrame(
        {"doc_id": [doc_id] * len(secoes),
         "secao": [s for s, _ in secoes],
         "texto": [t for _, t in secoes]}
    )


def gravar_parquet(s3, bucket, chave, df):
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    s3.put_object(Bucket=bucket, Key=chave, Body=buf.getvalue())


def processar_metadados(s3, bucket):
    df = ler_metadados(s3, bucket)
    gravar_parquet(s3, bucket, CHAVE_DOCUMENTOS, df)
    return {"acao": "documentos", "linhas": len(df)}


def processar_documento(s3, bucket, chave):
    arquivo = os.path.basename(chave)
    meta = ler_metadados(s3, bucket)
    linha = meta[meta["arquivo"] == arquivo]
    if linha.empty:
        # falha de qualidade: documento sem registro em metadados.csv
        quarentena = f"refined/quarentena/{arquivo}.json"
        motivo = {"arquivo": arquivo, "motivo": "ausente em metadados.csv"}
        s3.put_object(Bucket=bucket, Key=quarentena,
                      Body=json.dumps(motivo, ensure_ascii=False).encode())
        return {"acao": "quarentena", "arquivo": arquivo, "destino": quarentena}

    doc_id = linha.iloc[0]["doc_id"]
    status = linha.iloc[0]["status"]
    texto = s3.get_object(Bucket=bucket, Key=chave)["Body"].read().decode("utf-8")
    chunks = montar_chunks(doc_id, texto)
    chunks["status"] = status
    # 'status' vira particao (pasta), por isso nao fica dentro do arquivo
    destino = f"trusted/chunks/status={status}/{doc_id}.parquet"
    gravar_parquet(s3, bucket, destino, chunks.drop(columns=["status"]))
    return {"acao": "chunks", "doc_id": doc_id, "secoes": len(chunks),
            "destino": destino}


def lambda_handler(event, context=None, s3=None):
    if s3 is None:
        import boto3
        s3 = boto3.client("s3")
    resultados = []
    for rec in event["Records"]:
        bucket = rec["s3"]["bucket"]["name"]
        chave = unquote_plus(rec["s3"]["object"]["key"])
        head = s3.head_object(Bucket=bucket, Key=chave)
        log(evento="arquivo_recebido", bucket=bucket, nome=chave,
            tamanho_bytes=head["ContentLength"],
            ultima_modificacao=head["LastModified"].isoformat(),
            processado_em=datetime.now(timezone.utc).isoformat())
        if chave == CHAVE_METADADOS:
            res = processar_metadados(s3, bucket)
        elif chave.endswith(".md"):
            res = processar_documento(s3, bucket, chave)
        else:
            res = {"acao": "ignorado", "nome": chave}
        log(evento="processado", nome=chave, **res)
        resultados.append(res)
    return resultados