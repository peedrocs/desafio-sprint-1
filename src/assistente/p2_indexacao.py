from sklearn.feature_extraction.text import TfidfVectorizer

# Lista de stopwords montada com base nas palavras que mais se repetem e não trazem significado para a resposta,
#  escritas sem acento porque o vetorizador remove os acentos antes de filtrar.
STOPWORDS = [
    "a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "por", "para", "com", "sobre", "ao", "aos",
    "e", "ou", "que", "se", "qual", "quais", "quanto", "quantos", "quanta", "quantas",
    "como", "quando", "onde", "posso", "devo", "pode", "podem", "ha", "sao", "ser",
    "meu", "minha", "meus", "minhas", "seu", "sua", "seus", "suas",
    "mais", "menos", "muito", "ja", "tambem",
]


def construir_indice(df_chunks, strip_accents=None, stop_words=None):
    """Cria o vetorizador TF-IDF e a matriz de chunks parametrizada para comparar variantes."""
    vetorizador = TfidfVectorizer(lowercase=True, strip_accents=strip_accents,
                                  stop_words=stop_words)
    matriz = vetorizador.fit_transform(df_chunks["texto"])
    return vetorizador, matriz


def construir_indice_escolhido(df_chunks):
    """Variante escolhida: minúsculas + sem acentos + sem stopwords."""
    return construir_indice(df_chunks, strip_accents="unicode", stop_words=STOPWORDS)


def secao_saidas(matriz_chunks, comparacao):
    """Texto da Parte 2. 'comparacao' vem de p5_avaliacao.comparar_variantes."""
    s_base, s_sw = comparacao["base"], comparacao["escolhida"]
    decisao_preproc = (
        "Converti para minúsculas, removi acentos para que perguntas sem "
        "acento ainda casem com o texto e removi as palavras de parada (stopwords) "
        "porque palavras como 'de', 'para' e 'que' aparecem em muitos chunks e ajudam "
        f"pouco a distinguir um trecho do outro. No gabarito as variantes acertaram o mesmo Hit@1 ({s_sw['hit1']} de 9), "
        f"mas com stopwords a margem entre o menor score de uma pergunta com resposta "
        f"({s_sw['min_resp']:.2f}) e o score da P10 ({s_sw['p10']:.2f}) é {s_sw['min_resp'] - s_sw['p10']:.2f}, "
        f"contra {s_base['min_resp'] - s_base['p10']:.2f} só com minúsculas, o que me ajudou na decisão o threshold."
    )
    return (
        "## Parte 2: Indexação com TF-IDF\n\n"
        f"Forma da matriz (chunks x vocabulário): {matriz_chunks.shape}\n\n"
        f"Tamanho do vocabulário: {matriz_chunks.shape[1]} termos\n\n"
        "Pré-processamento: " + decisao_preproc + "\n\n"
        "Comparação das variantes (gabarito):\n\n```\n" + comparacao["tabela"] + "\n```\n\n"
    )