# Parte 4: leitura do corpus e do metadados.csv direto do bucket do desafio no prefixo raw.

import io
import os

import boto3
import pandas as pd

BUCKET = os.environ.get("DESAFIO_BUCKET", "desafio1-pedro-018687644390")
REGIAO = os.environ.get("AWS_REGION", "us-east-1")
PREFIXO_RAW = "raw/"


def criar_cliente_s3():
    return boto3.client("s3", region_name=REGIAO)


def ler_objeto(s3, bucket, chave):
    return s3.get_object(Bucket=bucket, Key=chave)["Body"].read().decode("utf-8")


def carregar_corpus(s3=None, bucket=BUCKET):
    """Le metadados.csv e o texto de cada documento da zona raw do bucket."""
    s3 = s3 or criar_cliente_s3()
    csv = ler_objeto(s3, bucket, PREFIXO_RAW + "metadados.csv")
    df_meta = pd.read_csv(io.StringIO(csv))
    df_meta["texto"] = df_meta["arquivo"].apply(
        lambda a: ler_objeto(s3, bucket, PREFIXO_RAW + a))
    df_meta["n_palavras"] = df_meta["texto"].str.split().str.len()

    assert len(df_meta) == 12
    # Garante que cada arquivo do bucket e mesmo o documento que o metadados diz
    for _, doc in df_meta.iterrows():
        assert doc["texto"].lstrip().startswith(f"# {doc['doc_id']}"), \
            f"{doc['arquivo']} nao corresponde ao doc_id {doc['doc_id']}"
    contagem = df_meta["status"].value_counts()
    assert contagem["vigente"] == 11 and contagem["revogada"] == 1
    return df_meta