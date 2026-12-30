# Desafio 1: do dado ao assistente na nuvem

Pipeline de dados sem servidor na AWS para as políticas da Horizonte Tech (empresa fictícia) e assistente de perguntas e respostas com geração no Amazon Bedrock, sempre com a fonte citada.

Fluxo: um arquivo chega a `raw/` no S3 e dispara o Lambda, que grava Parquet em `trusted/`. O Glue cataloga as tabelas e o Athena as consulta. O assistente lê o corpus de `raw/`, busca o trecho mais parecido com a pergunta e pede ao Bedrock uma resposta baseada só nesse trecho.

As evidências de cada Parte estão em `saidas.md` e a reflexão está em `reflexao.md`.

| Pasta | Conteúdo |
|---|---|
| `infra/` | Política IAM da role do Lambda |
| `src/` | Função Lambda, teste de acesso negado e assistente (`src/assistente/`) |
| `sql/` | Consultas e verificações de qualidade do Athena |

## Decisões tomadas

### Parte 0: setup

- Bucket privado (acesso público bloqueado), com três prefixos: raw, trusted e refined.
- Role do Lambda com menor privilégio: leitura só em `raw/`, gravação só em `trusted/` e `refined/`, e logs só do próprio grupo de log. Sem permissão de exclusão.
- Teste de acesso negado: a mesma role tentou `s3:DeleteObject` e foi negada.

### Parte 1: ingestão por evento

- O evento de criação de objeto do S3, filtrado pelo prefixo `raw/`, chama o Lambda diretamente. Como a função só grava em outros prefixos, ela não dispara a si mesma.
- O nome do arquivo de saída é fixo por documento. Reenviar um arquivo sobrescreve o resultado anterior, sem duplicar. No teste com a FAQ-001, `trusted/` continuou com 13 objetos.
- `metadados.csv` é enviado antes dos documentos, porque o Lambda busca nele o `doc_id` e o `status` de cada um.

### Parte 2: catálogo e consultas

- As tabelas `documentos` (12 linhas) e `chunks` (46 linhas) são gravadas em Parquet, formato que permite ao Athena ler só as colunas usadas.
- `chunks` é particionada por `status`, porque o assistente só usa documentos vigentes. Na mesma consulta, o filtro reduziu os dados varridos de 11,45 KB para 10,65 KB (cerca de 7%) e excluiu a linha do POL-004, revogado.
- O crawler do Glue foi executado uma única vez, sob demanda, porque é cobrado a cada execução.

### Parte 3: qualidade e reconciliação

- Contagem, nulos e duplicidade são verificados com SQL no Athena, e o schema é conferido no Glue Data Catalog. A reconciliação fechou em 12 documentos e 46 seções, sem diferença entre raw e trusted.
- Um documento que não consta em `metadados.csv` não entra em `trusted/`. O Lambda registra o caso em `refined/quarentena/`, com o motivo. O teste com `DOC-TESTE.md` comprovou esse tratamento.

### Parte 4: assistente no Bedrock

- `buscar()` não mudou em relação ao Bootcamp: TF-IDF com similaridade do cosseno, só sobre documentos vigentes.
- `responder()` envia ao modelo `qwen.qwen3-next-80b-a3b` apenas o trecho mais bem pontuado, com temperatura 0 e a instrução de não acrescentar informação.
- FONTE e SCORE vêm da busca, e não do texto gerado. Assim, o modelo não tem como inventar uma citação.
- Há duas proteções contra resposta inventada. Abaixo do threshold de 0,28, o modelo nem é chamado. Acima dele, o modelo ainda pode devolver `NAO_ENCONTRADO` se o trecho não tiver a resposta.
- O threshold de 0,28 fica entre o score da P10, que não tem resposta (0,21), e o menor score com resposta (0,36).

### Parte 5: custo e operação

- O crawler e os resultados temporários do Athena foram removidos ao final. Os logs do Lambda e do crawler têm retenção de 30 dias.
- Bucket, Lambda e tabelas foram mantidos para permitir a conferência, porque quase não geram custo parados.

## Trade-offs

| Escolha | O que se ganha | O que se perde |
|---|---|---|
| Resposta gerada, em vez de extrativa | Resposta curta e direta ao que foi perguntado | Latência média de cerca de 1.078 ms, contra 9 ms; custo por chamada; risco de omitir condições do documento |
| Só o melhor trecho vai para o modelo | Menos tokens e uma fonte única, fácil de conferir | Perguntas que dependem de mais de um documento podem ficar incompletas |
| Busca por TF-IDF | Simples, sem custo e com o mesmo comportamento do Bootcamp (9 acertos em 9) | Depende das palavras usadas: uma pergunta só com sinônimos pode ficar abaixo do threshold |
| Threshold fixo de 0,28 | A pergunta sem resposta é barrada sem gastar tokens | Foi ajustado com apenas 10 perguntas; um corpus maior exige nova calibração |
| Um Parquet por documento | Reprocessamento idempotente e simples | Muitos arquivos pequenos se o corpus crescer. Se o `status` de um documento mudar, o arquivo antigo fica na outra partição e precisa ser removido à parte |
| Partição por `status` | Acompanha o filtro usado pelo assistente e isola o documento revogado | Economia pequena neste corpus, porque 11 dos 12 documentos são vigentes |
| Crawler, em vez de criar as tabelas por SQL | Identifica colunas e partições sem escrever o schema | Custo por execução: foi quase todo o gasto do desafio |
| Quarentena, em vez de interromper com erro | Os outros arquivos seguem sendo processados e o motivo fica registrado | Não há alerta: alguém precisa consultar a pasta |
| Camada pandas no Lambda | Grava Parquet com pouco código | Inicialização mais lenta: 2,7 s na primeira execução |

## Custo estimado

| Medida | Valor (US$) |
|---|---|
| Estimativa mensal no AWS Pricing Calculator | 0,16 |
| Estimativa mensal calculada com os preços e as medições reais | 0,12 |
| Gasto real da conta em dezembro de 2026, consultado em 30/12/2026 | 0,49 |
| Parte do gasto real que vem dos componentes do desafio | 0,05 |
| Limite do programa, por mês | 5,00 |

- Premissas mensais do cálculo: 1.000 perguntas ao assistente, 100 consultas no Athena, 1 recarga do corpus e 1 execução do crawler.
- A calculadora fica acima do cálculo porque aplica o mínimo de 10 minutos ao crawler e usa cerca de 1.800 perguntas. Ela também não oferecia o Qwen3 Next, então foi usado um modelo de preço próximo.
- A diferença entre US$ 0,49 e US$ 0,05 é do AWS Config, que registra mudanças na conta e não faz parte do pipeline.
- Com mais uso, o custo que mais cresce é o do Bedrock: cerca de US$ 0,54 para 10.000 perguntas por mês.

O detalhamento por serviço está na Parte 5 de `saidas.md`.

## Como usei IA

Ferramentas usadas: Claude Code.

### Uso em cada Parte

| Parte | O que pedi à IA | Como validei |
|---|---|---|
| 0. Setup | Utilizei IA para verificar se minha política de IAM tinha funcionado | Foi gerado um teste para verificar se o acesso ficaria negado por ações que não eram contempladas na role |
| 1. Ingestão | ajuda no código do Lambda. Na revisão, pedi para comparar o `saidas.md` com os logs exportados da conta e montar a tabela dos 13 arquivos | Conferi o log no CloudWatch e os arquivos em `trusted/` |
| 2. Qualidade | Utilizei para verificar se o resultado das consultas utilizadas batiam com o resultado guardado no Bucket | Executei as consultas e conferi 12 documentos e 46 seções |
| 3. Assistente | Auxílio para utilizar o Bedrock. Na revisão, pedi para recalcular o custo com o preço da fatura | Comparei cada resposta gerada com o trecho da fonte |
| 4. Custo e operação | Pedi as premissas, o cálculo da estimativa e o texto da seção | Preenchi a estimativa no AWS Pricing Calculator e comparei com a fatura da conta.|

### Sugestão que aceitei

A IA comparou o `saidas.md` com os logs do CloudWatch e apontou que o arquivo reenviado no teste de idempotência era a FAQ-001, e não o POL-002, como eu tinha escrito. Aceitei porque o log mostra dois envios da FAQ-001 e só um do POL-002.

### Sugestão que rejeitei

A IA sugeriu mudar o código do Lambda no fim do desafio, para tratar arquivos em `raw/` que não são `.md` nem o `metadados.csv`. Rejeitei porque preferi manter ao que é apenas necessário para o desafio. O que se perde com essa escolha: um arquivo de outro tipo em `raw/` faz a execução terminar com erro.
