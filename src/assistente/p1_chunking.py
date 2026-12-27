import re
import pandas as pd


def criar_chunks(df_meta):
    """Um chunk por seção '##', o cabeçalho não vira chunk."""
    chunks = []
    for _, doc in df_meta.iterrows():
        pedacos = re.split(r"^## ", doc["texto"], flags=re.M)[1:]
        for pedaco in pedacos:
            nome_secao, _, corpo = pedaco.partition("\n")
            chunks.append({
                "doc_id": doc["doc_id"],
                "titulo": doc["titulo"],
                "secao": nome_secao.strip(),
                "status": doc["status"],
                "texto": corpo.strip(),
            })
    df_chunks = pd.DataFrame(chunks)
    assert len(df_chunks) == 46
    assert not df_chunks["texto"].str.contains("Empresa:").any()
    assert not df_chunks["texto"].str.contains("##").any()
    assert (df_chunks["texto"].str.len() > 0).all()
    df_chunks["n_palavras"] = df_chunks["texto"].str.split().str.len()
    return df_chunks


def secao_saidas(df_chunks):
    """Texto da Parte 1 para o saidas.md."""
    por_doc = df_chunks.groupby("doc_id").size()
    menor = df_chunks.loc[df_chunks["n_palavras"].idxmin()]
    maior = df_chunks.loc[df_chunks["n_palavras"].idxmax()]
    mediana = df_chunks["n_palavras"].median()

    exemplo = df_chunks[(df_chunks["doc_id"] == "POL-005") &
                        (df_chunks["secao"] == "Regra de trabalho remoto")].iloc[0]
    texto_exemplo = "\n".join(f"{campo}: {exemplo[campo]}"
                              for campo in ["doc_id", "titulo", "secao", "status", "texto"])

    observacao_tamanhos = (
        f"Os {len(df_chunks)} chunks são curtos: a mediana é de {mediana:.0f} palavras, "
        f"com mínimo de {menor['n_palavras']} ({menor['doc_id']}, seção '{menor['secao']}') e "
        f"máximo de {maior['n_palavras']} ({maior['doc_id']}, seção '{maior['secao']}'). "
        "Como cada seção trata de apenas um assunto específico como por exemplo, vale-refeição ou regra de "
        "trabalho remoto, usar a seção como unidade mantém o vocabulário de cada chunk "
        "focado, e o trecho recuperado já é a resposta completa e pode ser citado com "
        "documento e seção. Se o documento inteiro fosse um único chunk, o TF-IDF "
        "misturaria vários assuntos e a resposta extrativa traria texto irrelevante junto para a resposta final da pergunta. "
        "A desvantagem é que chunks pequenos, como o menor que foi citado acima, têm poucas palavras para o "
        "TF-IDF comparar, o que pode deixar os scores mais instáveis e sensíveis mas eu achei que valia a pena fazer isso para refinar as respostas."
    )
    return (
        "## Parte 1: Chunking por seção\n\n"
        f"Total de chunks: {len(df_chunks)}\n\n"
        "Chunks por documento:\n\n```\n" + por_doc.to_string() + "\n```\n\n"
        "Exemplo de chunk completo:\n\n```\n" + texto_exemplo + "\n```\n\n"
        "Observação sobre tamanhos: " + observacao_tamanhos + "\n\n"
    )