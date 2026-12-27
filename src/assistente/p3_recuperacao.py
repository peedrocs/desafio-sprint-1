from sklearn.metrics.pairwise import cosine_similarity

# Índice usado pela buscar preenchido por configurar() que é implementado na main 
_indice = {}


def configurar(df_chunks, vetorizador, matriz):
    _indice.update(df_chunks=df_chunks, vetorizador=vetorizador, matriz=matriz)


def buscar(pergunta, k=3, apenas_vigentes=True, vet=None, mat=None):
    """Devolve os k chunks mais parecidos com a pergunta calculado via similaridade do cosseno."""
    df_chunks = _indice["df_chunks"]
    vet = _indice["vetorizador"] if vet is None else vet
    mat = _indice["matriz"] if mat is None else mat
    resultado = df_chunks[["doc_id", "titulo", "secao", "status", "texto"]].copy()
    resultado["score"] = cosine_similarity(vet.transform([pergunta]), mat).ravel()
    if apenas_vigentes: 
        resultado = resultado[resultado["status"] == "vigente"]
    return resultado.nlargest(k, "score").reset_index(drop=True)


def secao_saidas(df_gab):
    """Texto da Parte 3: top-3 de P01, P02 e P10."""
    blocos = []
    for pid in ["P01", "P02", "P10"]:
        pergunta = df_gab.loc[df_gab["pergunta_id"] == pid, "pergunta"].iloc[0]
        r = buscar(pergunta, k=3)
        if pid == "P02":
            assert "POL-004" not in r["doc_id"].tolist(), "POL-004 (revogada) apareceu na P02"
        linhas = [f"{i}. {row.doc_id} | Seção: {row.secao} | score {row.score:.2f}"
                  for i, row in enumerate(r.itertuples(), start=1)]
        blocos.append(f"{pid}: {pergunta}\n" + "\n".join(linhas))
    return (
        "## Parte 3: Recuperação top-k com regra de vigência\n\n"
        "Regra de vigência: só entram no ranqueamento chunks com status igual a "
        "\"vigente\". Esse status vem da coluna status do metadados.csv. Por isso, a POL-004 "
        "que foi revogada não aparece na resposta da P02.\n\n"
        "```\n" + "\n\n".join(blocos) + "\n```\n\n"
    )