# Evidências

## Parte 0: setup

Conta AWS individual, região us-east-1.

Bucket: `desafio1-pedro-018687644390`
Prefixos: `raw/`, `trusted/`, `refined/`

Política IAM da role `desafio1-lambda-role` (arquivo `infra/iam-policy.json`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "LerRaw",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::desafio1-pedro-018687644390/raw/*"
    },
    {
      "Sid": "GravarTrustedERefined",
      "Effect": "Allow",
      "Action": "s3:PutObject",
      "Resource": [
        "arn:aws:s3:::desafio1-pedro-018687644390/trusted/*",
        "arn:aws:s3:::desafio1-pedro-018687644390/refined/*"
      ]
    },
    {
      "Sid": "CriarGrupoDeLog",
      "Effect": "Allow",
      "Action": "logs:CreateLogGroup",
      "Resource": "arn:aws:logs:us-east-1:018687644390:log-group:/aws/lambda/desafio1-ingestao:*"
    },
    {
      "Sid": "GravarLogs",
      "Effect": "Allow",
      "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
      "Resource": "arn:aws:logs:us-east-1:018687644390:log-group:/aws/lambda/desafio1-ingestao:*"
    }
  ]
}
```

Justificativa de cada permissão:

| Permissão | Recurso | Por que é necessária |
|---|---|---|
| s3:GetObject | raw/* | Ler os arquivos recebidos na zona raw |
| s3:PutObject | trusted/* e refined/* | Gravar os dados processados e os registros de quarentena |
| logs:CreateLogGroup | grupo de log da função | Criar o grupo de log da função |
| logs:CreateLogStream, logs:PutLogEvents | grupo de log da função | Registrar as execuções no CloudWatch |

Teste de acesso negado (código em `src/teste_acesso_negado.py`), tentando `s3:DeleteObject` com a mesma role:

```
NEGADO: An error occurred (AccessDenied) when calling the DeleteObject operation: User: arn:aws:sts::018687644390:assumed-role/desafio1-lambda-role/desafio1-ingestao is not authorized to perform: s3:DeleteObject on resource: "arn:aws:s3:::desafio1-pedro-018687644390/raw/teste.txt" because no identity-based policy allows the s3:DeleteObject action
```

Resultado: a ação fora da política foi negada.

## Parte 1: ingestão por evento

Função: `desafio1-ingestao` (Python 3.12, 512 MB, role `desafio1-lambda-role`), com a camada gerenciada AWSSDKPandas-Python312. Código em `src/lambda_function.py`.

Configuração do evento:

- Origem: S3, bucket `desafio1-pedro-018687644390`
- Tipo de evento: todos os eventos de criação de objeto
- Prefixo: `raw/`
- Destino: função Lambda `desafio1-ingestao`
- A função grava só em `trusted/` e `refined/`, então não há invocação recursiva.

Fluxo: o envio de um arquivo para `raw/` dispara o Lambda, que registra nome, tamanho e data/hora no CloudWatch e grava o resultado na zona trusted.

- `raw/metadados.csv` gera `trusted/documentos/documentos.parquet`.
- Cada `raw/<arquivo>.md` gera `trusted/chunks/status=<status>/<doc_id>.parquet`, com uma linha por seção. O status vem do `metadados.csv`, que foi enviado primeiro.
- Arquivo sem registro no `metadados.csv` vai para `refined/quarentena/`.

Trecho do log (CloudWatch, grupo `/aws/lambda/desafio1-ingestao`) do envio de `metadados.csv`:

```
{"evento": "arquivo_recebido", "bucket": "desafio1-pedro-018687644390", "nome": "raw/metadados.csv", "tamanho_bytes": 1402, "ultima_modificacao": "2026-12-27T15:38:31+00:00", "processado_em": "2026-12-27T15:38:36.015674+00:00"}
{"evento": "processado", "nome": "raw/metadados.csv", "acao": "documentos", "linhas": 12}
REPORT RequestId: e7e432ff-46de-4fa7-9159-929cb3f0abf9	Duration: 1728.45 ms	Billed Duration: 4397 ms	Memory Size: 512 MB	Max Memory Used: 208 MB	Init Duration: 2668.37 ms
```

Trecho do log do envio dos documentos:

```
{"evento": "arquivo_recebido", "bucket": "desafio1-pedro-018687644390", "nome": "raw/POL-011_codigo_conduta.md", "tamanho_bytes": 714, "ultima_modificacao": "2026-12-27T16:19:46+00:00", "processado_em": "2026-12-27T16:19:50.786787+00:00"}
{"evento": "processado", "nome": "raw/POL-011_codigo_conduta.md", "acao": "chunks", "doc_id": "POL-011", "secoes": 4, "destino": "trusted/chunks/status=vigente/POL-011.parquet"}
{"evento": "arquivo_recebido", "bucket": "desafio1-pedro-018687644390", "nome": "raw/FAQ-001_perguntas_frequentes.md", "tamanho_bytes": 893, "ultima_modificacao": "2026-12-27T16:23:19+00:00", "processado_em": "2026-12-27T16:23:19.622141+00:00"}
{"evento": "processado", "nome": "raw/FAQ-001_perguntas_frequentes.md", "acao": "chunks", "doc_id": "FAQ-001", "secoes": 6, "destino": "trusted/chunks/status=vigente/FAQ-001.parquet"}
```

Registro de cada arquivo no log, no primeiro envio:

| Arquivo em `raw/` | Tamanho (bytes) | Processado em (UTC) | Resultado registrado |
|---|---|---|---|
| `metadados.csv` | 1402 | 27/12/2026 15:38:36 | tabela `documentos`, 12 linhas |
| `FAQ-001_perguntas_frequentes.md` | 893 | 27/12/2026 16:19:46 | FAQ-001, 6 seções |
| `POL-001_onboarding.md` | 986 | 27/12/2026 16:19:45 | POL-001, 3 seções |
| `POL-002_ferias.md` | 806 | 27/12/2026 16:19:46 | POL-002, 4 seções |
| `POL-003_beneficios.md` | 809 | 27/12/2026 16:19:46 | POL-003, 4 seções |
| `POL-004_home_office_v1_REVOGADA.md` | 607 | 27/12/2026 16:19:47 | POL-004, 3 seções |
| `POL-005_trabalho_hibrido_v2.md` | 742 | 27/12/2026 16:19:47 | POL-005, 3 seções |
| `POL-006_reembolso.md` | 763 | 27/12/2026 16:19:47 | POL-006, 4 seções |
| `POL-007_avaliacao_desempenho.md` | 727 | 27/12/2026 16:19:48 | POL-007, 4 seções |
| `POL-008_desligamento.md` | 726 | 27/12/2026 16:19:49 | POL-008, 4 seções |
| `POL-009_seguranca_informacao.md` | 969 | 27/12/2026 16:19:49 | POL-009, 4 seções |
| `POL-010_treinamento.md` | 617 | 27/12/2026 16:19:50 | POL-010, 3 seções |
| `POL-011_codigo_conduta.md` | 714 | 27/12/2026 16:19:50 | POL-011, 4 seções |

Os 13 arquivos têm os eventos `arquivo_recebido` e `processado` no log. As seções somam 46.

Resultado em `trusted/` após enviar `metadados.csv` e os 12 documentos para `raw/`:

| Local | Arquivos |
|---|---|
| `trusted/documentos/` | 1 (`documentos.parquet`) |
| `trusted/chunks/status=vigente/` | 11 |
| `trusted/chunks/status=revogada/` | 1 (POL-004) |
| Total | 13 |

Reprocessamento: o arquivo `FAQ-001_perguntas_frequentes.md` foi enviado uma segunda vez para `raw/`. Os dois processamentos no log:

```
{"evento": "arquivo_recebido", "bucket": "desafio1-pedro-018687644390", "nome": "raw/FAQ-001_perguntas_frequentes.md", "tamanho_bytes": 893, "ultima_modificacao": "2026-12-27T16:19:41+00:00", "processado_em": "2026-12-27T16:19:46.065029+00:00"}
{"evento": "processado", "nome": "raw/FAQ-001_perguntas_frequentes.md", "acao": "chunks", "doc_id": "FAQ-001", "secoes": 6, "destino": "trusted/chunks/status=vigente/FAQ-001.parquet"}
{"evento": "arquivo_recebido", "bucket": "desafio1-pedro-018687644390", "nome": "raw/FAQ-001_perguntas_frequentes.md", "tamanho_bytes": 893, "ultima_modificacao": "2026-12-27T16:23:19+00:00", "processado_em": "2026-12-27T16:23:19.622141+00:00"}
{"evento": "processado", "nome": "raw/FAQ-001_perguntas_frequentes.md", "acao": "chunks", "doc_id": "FAQ-001", "secoes": 6, "destino": "trusted/chunks/status=vigente/FAQ-001.parquet"}
```

| Momento | Objetos em `trusted/` |
|---|---|
| Antes do reenvio | 13 |
| Depois do reenvio | 13 |

O reenvio sobrescreveu `trusted/chunks/status=vigente/FAQ-001.parquet` e não criou arquivo novo, porque o nome de saída é fixo por documento. A contagem feita depois no Athena (Parte 3) continuou em 46 seções. O resultado não foi duplicado.

## Parte 2: catálogo e consultas

Tabelas gravadas na zona trusted em formato Parquet e registradas no Glue Data Catalog (banco `desafio1_db`) por um crawler.

Crawler: `desafio1-crawler`, sob demanda, executado uma vez. Fontes: `s3://desafio1-pedro-018687644390/trusted/documentos/` e `s3://desafio1-pedro-018687644390/trusted/chunks/`. Role: `AWSGlueServiceRole-desafio1`.

Tabela `documentos` (a partir de `metadados.csv`, 12 linhas, mesmas 7 colunas):

| Coluna | Tipo |
|---|---|
| doc_id | string |
| titulo | string |
| area_responsavel | string |
| vigencia_inicio | string |
| versao | string |
| status | string |
| arquivo | string |

Tabela `chunks` (uma linha por seção, 46 linhas), particionada por `status`:

| Coluna | Tipo |
|---|---|
| doc_id | string |
| secao | string |
| texto | string |
| status (partição 0) | string |

Local dos resultados do Athena: `s3://desafio1-pedro-018687644390/athena-results/`.

### Consultas

Consulta 1 (`sql/01_documentos.sql`):

```sql
SELECT doc_id, titulo, area_responsavel, versao, status
FROM documentos
ORDER BY doc_id;
```

Resultado: 12 linhas (um registro por documento). Dados varridos: 0,96 KB.

| doc_id | titulo | area_responsavel | versao | status |
|---|---|---|---|---|
| FAQ-001 | Perguntas Frequentes de Novos Colaboradores | Pessoas e Cultura | 1.2 | vigente |
| POL-001 | Política de Onboarding | Pessoas e Cultura | 2.0 | vigente |
| POL-002 | Política de Férias | Pessoas e Cultura | 3.1 | vigente |
| POL-003 | Política de Benefícios | Pessoas e Cultura | 4.0 | vigente |
| POL-004 | Política de Home Office (versão 1) | Pessoas e Cultura | 1.0 | revogada |
| POL-005 | Política de Trabalho Híbrido (versão 2) | Pessoas e Cultura | 2.0 | vigente |
| POL-006 | Política de Reembolso de Despesas | Financeiro | 2.2 | vigente |
| POL-007 | Política de Avaliação de Desempenho | Pessoas e Cultura | 1.3 | vigente |
| POL-008 | Política de Desligamento | Pessoas e Cultura | 1.1 | vigente |
| POL-009 | Política de Segurança da Informação | Segurança da Informação | 3.0 | vigente |
| POL-010 | Política de Treinamento e Desenvolvimento | Pessoas e Cultura | 2.0 | vigente |
| POL-011 | Código de Conduta e Canal de Denúncias | Compliance | 1.0 | vigente |

Consulta 2, com junção das duas tabelas (`sql/02_join_secoes_por_documento.sql`):

```sql
SELECT d.doc_id, d.titulo, d.status, COUNT(*) AS secoes
FROM documentos d
JOIN chunks c ON c.doc_id = d.doc_id
GROUP BY d.doc_id, d.titulo, d.status
ORDER BY d.doc_id;
```

Resultado: 12 linhas (um registro por documento, com a contagem de seções). Dados varridos: 1,60 KB.

| doc_id | titulo | status | secoes |
|---|---|---|---|
| FAQ-001 | Perguntas Frequentes de Novos Colaboradores | vigente | 6 |
| POL-001 | Política de Onboarding | vigente | 3 |
| POL-002 | Política de Férias | vigente | 4 |
| POL-003 | Política de Benefícios | vigente | 4 |
| POL-004 | Política de Home Office (versão 1) | revogada | 3 |
| POL-005 | Política de Trabalho Híbrido (versão 2) | vigente | 3 |
| POL-006 | Política de Reembolso de Despesas | vigente | 4 |
| POL-007 | Política de Avaliação de Desempenho | vigente | 4 |
| POL-008 | Política de Desligamento | vigente | 4 |
| POL-009 | Política de Segurança da Informação | vigente | 4 |
| POL-010 | Política de Treinamento e Desenvolvimento | vigente | 3 |
| POL-011 | Código de Conduta e Canal de Denúncias | vigente | 4 |

A soma da coluna `secoes` é 46, o total de seções do corpus.

Consulta 3, sem e com filtro de partição (`sql/03_consultas.sql`):

```sql
-- sem filtro de partição
SELECT doc_id, secao, texto
FROM chunks
WHERE texto LIKE '%dias%';

-- com filtro de partição
SELECT doc_id, secao, texto
FROM chunks
WHERE texto LIKE '%dias%'
  AND status = 'vigente';
```

| Execução | Linhas | Dados varridos |
|---|---|---|
| Sem filtro de partição | 19 | 11,45 KB |
| Com `status = 'vigente'` | 18 | 10,65 KB |

Linhas devolvidas, em ordem de `doc_id` para facilitar a leitura (a consulta não define ordem). A última coluna informa se a linha também aparece na execução com filtro. Só a linha do POL-004, revogado, não aparece.

| doc_id | secao | texto | Aparece com filtro |
|---|---|---|---|
| FAQ-001 | Quando recebo meus acessos? | Em até 2 dias úteis após a admissão. Veja a POL-001. | sim |
| FAQ-001 | Posso trabalhar remoto todos os dias? | Não. A regra vigente permite até 3 dias remotos por semana. Veja a POL-005. | sim |
| FAQ-001 | Como peço reembolso? | Envie a nota no portal Financeiro em até 15 dias. Veja a POL-006. | sim |
| POL-001 | Objetivo | Esta política define as etapas dos primeiros 30 dias de um novo colaborador na Horizonte Tech. | sim |
| POL-001 | Primeira semana | Todo novo colaborador recebe um buddy. O buddy é um colega da mesma área que acompanha a integração nas primeiras 4 semanas. Os acessos a sistemas são liberados em até 2 dias úteis após a admissão. O pedido de acessos é feito pelo gestor direto no portal de TI. O treinamento de segurança da informação é obrigatório e deve ser concluído na primeira semana. | sim |
| POL-001 | Primeiro mês | Ao final de 30 dias, o gestor realiza uma conversa de alinhamento com o colaborador. Essa conversa não gera nota. O objetivo é revisar expectativas e o plano de trabalho. O checklist de onboarding fica disponível no portal de Pessoas e Cultura e deve ser concluído até o dia 30. | sim |
| POL-002 | Direito a férias | O colaborador tem direito a 30 dias de férias após completar 12 meses de trabalho. | sim |
| POL-002 | Fracionamento | As férias podem ser divididas em até 3 períodos. Um dos períodos deve ter no mínimo 14 dias corridos. Os demais períodos devem ter no mínimo 5 dias corridos cada. | sim |
| POL-002 | Como solicitar | A solicitação é feita no portal de Pessoas e Cultura com antecedência mínima de 30 dias em relação ao início das férias. O gestor direto aprova ou recusa em até 5 dias úteis. | sim |
| POL-002 | Venda de dias | O colaborador pode vender até 10 dias de férias. Esse pedido é feito junto com a solicitação de férias. | sim |
| POL-003 | Vale-transporte | O vale-transporte é oferecido para os dias presenciais. O colaborador informa a rota no portal de Pessoas e Cultura. | sim |
| POL-004 | Regra de trabalho remoto | O colaborador pode trabalhar de forma remota em até 2 dias por semana. Os dias remotos são combinados com o gestor direto. | não |
| POL-005 | Regra de trabalho remoto | O colaborador pode trabalhar de forma remota em até 3 dias por semana. Os dias presenciais obrigatórios são terça-feira e quinta-feira. | sim |
| POL-005 | Auxílio para trabalho remoto | O auxílio para trabalho remoto é de 120 reais por mês. O valor é pago junto com o salário e não depende do número de dias remotos. | sim |
| POL-005 | Equipamento | A empresa fornece notebook corporativo, monitor externo e cadeira ergonômica. O pedido de equipamento é feito no portal de TI e atendido em até 15 dias úteis. | sim |
| POL-006 | Prazo para envio | A nota fiscal deve ser enviada no portal Financeiro em até 15 dias corridos após a data da despesa. Notas enviadas fora do prazo não são reembolsadas. | sim |
| POL-008 | Aviso | O período de aviso é de 30 dias, tanto para pedido de demissão quanto para desligamento pela empresa. | sim |
| POL-008 | Devolução de equipamentos | O colaborador deve devolver notebook, monitor, cadeira e crachá em até 5 dias úteis após o último dia de trabalho. A devolução é agendada com o time de TI. | sim |
| POL-009 | Senhas | As senhas devem ter no mínimo 12 caracteres, com letras, números e símbolos. A troca de senha é obrigatória a cada 180 dias. | sim |

### Justificativa da coluna de partição

O assistente só responde com documentos vigentes, e o POL-004 (revogado) fica fora do ranqueamento. Por isso, quase toda consulta sobre `chunks` precisa filtrar por `status`. Particionar por essa coluna faz o Athena ler só a pasta `status=vigente` e ignorar a `status=revogada`. A consulta sem filtro também devolve linhas do documento revogado, o que a consulta com filtro evita. Medido no Athena: a consulta com filtro varreu 10,65 KB contra 11,45 KB da consulta sem filtro, ou seja, 0,80 KB a menos (cerca de 7%), e devolveu 18 linhas em vez de 19. A linha que sai é a do documento revogado. Como o corpus é pequeno, a diferença absoluta é pequena e a cobrança mínima do Athena é de 10 MB por consulta, mas o padrão se mantém se o volume crescer.

## Parte 3: qualidade e reconciliação

Quatro verificações sobre a zona trusted, executadas no Athena (banco `desafio1_db`). Consultas em `sql/04_qualidade_contagem.sql`, `sql/05_qualidade_nulos.sql` e `sql/06_qualidade_duplicidade.sql`.

| Verificação | Consulta ou método | Esperado | Resultado |
|---|---|---|---|
| 1. Contagem de registros | `04_qualidade_contagem.sql` | documentos = 12 e chunks = 46 | Aprovada: 12 e 46 |
| 2. Valores nulos | `05_qualidade_nulos.sql` (doc_id, secao, texto e status) | todas as contagens = 0 | Aprovada: nenhum nulo ou texto vazio |
| 3. Duplicidade | `06_qualidade_duplicidade.sql` (grupo doc_id + secao) | nenhuma linha | Aprovada: nenhuma linha devolvida |
| 4. Schema | colunas e tipos no Glue Data Catalog | colunas conforme o enunciado | Aprovada: ver abaixo |

Schema verificado:

- `documentos`: doc_id, titulo, area_responsavel, vigencia_inicio, versao, status e arquivo, todas `string` (as 7 colunas de `metadados.csv`).
- `chunks`: doc_id, secao e texto (`string`), mais a partição `status` (`string`). A coluna `status` não fica dentro dos arquivos Parquet, e sim no nome da pasta.

### Reconciliação raw x trusted

| Item | raw | trusted | Diferença | Explicação |
|---|---|---|---|---|
| Objetos | 13 (12 `.md` + `metadados.csv`) | 13 (1 `documentos.parquet` + 12 de `chunks`) | 0 | Cada `.md` vira um Parquet de chunks e `metadados.csv` vira `documentos.parquet`. São arquivos diferentes, com a mesma contagem |
| Documentos | 12 | 12 | 0 | Uma linha por documento em `documentos`; `chunks` tem 12 arquivos, um por documento |
| Seções | 46 | 46 | 0 | Cada título `##` do corpus virou uma linha em `chunks` |
| Documento revogado (POL-004) | 1 documento, 3 seções | mantido em `status=revogada` | 0 | O documento não é removido da trusted: só é excluído do ranqueamento do assistente |
| Partições de `chunks` | — | `status=vigente` (11 arquivos) e `status=revogada` (1 arquivo) | — | 11 + 1 = 12 arquivos |

Linhas de cabeçalho antes do primeiro `##` de cada documento não são seções e não entram em `chunks`. Por isso o total de linhas de texto da origem é maior que 46, mas o número de seções coincide.

Como as contagens coincidem em todos os itens, nenhuma verificação falhou nesta execução.

### Falha de qualidade detectada e tratada

Para provar que o pipeline detecta dado fora do padrão, foi enviado para `raw/` o arquivo `DOC-TESTE.md`, que não consta em `metadados.csv`.

Detecção: o Lambda não encontrou o arquivo em `metadados.csv` e não o promoveu para a zona trusted. Trecho do log (CloudWatch, grupo `/aws/lambda/desafio1-ingestao`):

```
{
    "evento": "processado",
    "nome": "raw/DOC-TESTE.md",
    "acao": "quarentena",
    "arquivo": "DOC-TESTE.md",
    "destino": "refined/quarentena/DOC-TESTE.md.json"
}
```

Tratamento aplicado:

- O arquivo foi isolado: o Lambda gravou o registro `refined/quarentena/DOC-TESTE.md.json`, com o nome do arquivo e o motivo (ausente em `metadados.csv`).
- Nada foi gravado em `trusted/`, então `documentos` e `chunks` não foram afetados.
- Após o teste, `DOC-TESTE.md` foi removido de `raw/`, voltando a zona raw para 13 objetos. O registro de quarentena foi mantido como evidência.

## Parte 4: assistente no Bedrock

Código em `src/assistente/`. O assistente do Bootcamp foi mantido (`p1_chunking.py`, `p2_indexacao.py` e `p3_recuperacao.py` sem alteração, inclusive a função `buscar()`), com duas mudanças:

- `p0_leitura.py`: lê `metadados.csv` e os 12 documentos de `s3://desafio1-pedro-018687644390/raw/`, e não mais do computador.
- `p4_resposta.py`: `responder()` gera a resposta com o modelo `qwen.qwen3-next-80b-a3b` (Amazon Bedrock, região us-east-1, API Converse, temperatura 0), usando só o trecho recuperado. Com `modo="extrativa"`, reproduz a versão do Bootcamp.

Regras mantidas: o POL-004 (revogado) fica fora do ranqueamento, o threshold continua 0,28 (abaixo dele o modelo não é chamado e o STATUS é `nao_encontrado`) e a saída tem os cinco campos PERGUNTA, RESPOSTA, FONTE, SCORE e STATUS. FONTE e SCORE vêm de `buscar()`, e não do texto gerado. Se o modelo responder `NAO_ENCONTRADO`, o STATUS também vira `nao_encontrado`.

Execução: `python src/assistente/comparar_versoes.py perguntas_gabarito.csv`. Verificação impressa no início da execução: Hit@1 = 9 de 9; P10 = 0.21; menor score com resposta = 0.36; threshold = 0.28.

Preços usados no custo: US$ 0,14 por 1 milhão de tokens de entrada e US$ 1,20 por 1 milhão de tokens de saída, os valores cobrados na fatura da AWS (Parte 5). O custo foi recalculado com esses preços a partir dos tokens medidos na execução.

### Saída das 10 perguntas nas duas versões

### P01

Versão extrativa:

```
PERGUNTA: Com quantos dias de antecedência devo solicitar minhas férias?
RESPOSTA: A solicitação é feita no portal de Pessoas e Cultura com antecedência mínima de 30 dias em relação ao início das férias. O gestor direto aprova ou recusa em até 5 dias úteis.
FONTE: POL-002 | Política de Férias | Seção: Como solicitar
SCORE: 0.42
STATUS: encontrado
```

Versão gerada:

```
PERGUNTA: Com quantos dias de antecedência devo solicitar minhas férias?
RESPOSTA: Você deve solicitar suas férias com antecedência mínima de 30 dias em relação ao início delas.
FONTE: POL-002 | Política de Férias | Seção: Como solicitar
SCORE: 0.42
STATUS: encontrado
```

### P02

Versão extrativa:

```
PERGUNTA: Quantos dias por semana posso trabalhar de forma remota?
RESPOSTA: O colaborador pode trabalhar de forma remota em até 3 dias por semana. Os dias presenciais obrigatórios são terça-feira e quinta-feira.
FONTE: POL-005 | Política de Trabalho Híbrido (versão 2) | Seção: Regra de trabalho remoto
SCORE: 0.54
STATUS: encontrado
```

Versão gerada:

```
PERGUNTA: Quantos dias por semana posso trabalhar de forma remota?
RESPOSTA: Você pode trabalhar de forma remota em até 3 dias por semana.
FONTE: POL-005 | Política de Trabalho Híbrido (versão 2) | Seção: Regra de trabalho remoto
SCORE: 0.54
STATUS: encontrado
```

### P03

Versão extrativa:

```
PERGUNTA: Qual é o valor do vale-refeição por dia?
RESPOSTA: O valor do vale-refeição é de 40 reais por dia útil trabalhado. O crédito é feito no primeiro dia útil de cada mês.
FONTE: POL-003 | Política de Benefícios | Seção: Vale-refeição
SCORE: 0.54
STATUS: encontrado
```

Versão gerada:

```
PERGUNTA: Qual é o valor do vale-refeição por dia?
RESPOSTA: O valor do vale-refeição é de 40 reais por dia útil trabalhado.
FONTE: POL-003 | Política de Benefícios | Seção: Vale-refeição
SCORE: 0.54
STATUS: encontrado
```

### P04

Versão extrativa:

```
PERGUNTA: Qual é o prazo para enviar uma nota fiscal de reembolso?
RESPOSTA: A nota fiscal deve ser enviada no portal Financeiro em até 15 dias corridos após a data da despesa. Notas enviadas fora do prazo não são reembolsadas.
FONTE: POL-006 | Política de Reembolso de Despesas | Seção: Prazo para envio
SCORE: 0.39
STATUS: encontrado
```

Versão gerada:

```
PERGUNTA: Qual é o prazo para enviar uma nota fiscal de reembolso?
RESPOSTA: O prazo para enviar a nota fiscal de reembolso é de até 15 dias corridos após a data da despesa.
FONTE: POL-006 | Política de Reembolso de Despesas | Seção: Prazo para envio
SCORE: 0.39
STATUS: encontrado
```

### P05

Versão extrativa:

```
PERGUNTA: Qual é o tamanho mínimo da senha corporativa?
RESPOSTA: As senhas devem ter no mínimo 12 caracteres, com letras, números e símbolos. A troca de senha é obrigatória a cada 180 dias.
FONTE: POL-009 | Política de Segurança da Informação | Seção: Senhas
SCORE: 0.38
STATUS: encontrado
```

Versão gerada:

```
PERGUNTA: Qual é o tamanho mínimo da senha corporativa?
RESPOSTA: O tamanho mínimo da senha corporativa é de 12 caracteres.
FONTE: POL-009 | Política de Segurança da Informação | Seção: Senhas
SCORE: 0.38
STATUS: encontrado
```

### P06

Versão extrativa:

```
PERGUNTA: Em quais meses acontece a avaliação de desempenho?
RESPOSTA: A avaliação de desempenho ocorre duas vezes por ano, nos meses de junho e dezembro.
FONTE: POL-007 | Política de Avaliação de Desempenho | Seção: Ciclo
SCORE: 0.54
STATUS: encontrado
```

Versão gerada:

```
PERGUNTA: Em quais meses acontece a avaliação de desempenho?
RESPOSTA: A avaliação de desempenho ocorre nos meses de junho e dezembro.
FONTE: POL-007 | Política de Avaliação de Desempenho | Seção: Ciclo
SCORE: 0.54
STATUS: encontrado
```

### P07

Versão extrativa:

```
PERGUNTA: Em quantos dias devo devolver o notebook após o desligamento?
RESPOSTA: O colaborador deve devolver notebook, monitor, cadeira e crachá em até 5 dias úteis após o último dia de trabalho. A devolução é agendada com o time de TI.
FONTE: POL-008 | Política de Desligamento | Seção: Devolução de equipamentos
SCORE: 0.38
STATUS: encontrado
```

Versão gerada:

```
PERGUNTA: Em quantos dias devo devolver o notebook após o desligamento?
RESPOSTA: Você deve devolver o notebook em até 5 dias úteis após o último dia de trabalho.
FONTE: POL-008 | Política de Desligamento | Seção: Devolução de equipamentos
SCORE: 0.38
STATUS: encontrado
```

### P08

Versão extrativa:

```
PERGUNTA: Posso colocar dados de clientes em uma ferramenta de inteligência artificial externa?
RESPOSTA: É proibido inserir dados de clientes, dados pessoais ou código-fonte proprietário em ferramentas de inteligência artificial externas sem aprovação prévia da área de Segurança da Informação. O pedido de aprovação é feito por chamado no portal de TI.
FONTE: POL-009 | Política de Segurança da Informação | Seção: Uso de ferramentas de inteligência artificial externas
SCORE: 0.49
STATUS: encontrado
```

Versão gerada:

```
PERGUNTA: Posso colocar dados de clientes em uma ferramenta de inteligência artificial externa?
RESPOSTA: Não, é proibido inserir dados de clientes em ferramentas de inteligência artificial externas sem aprovação prévia da área de Segurança da Informação.
FONTE: POL-009 | Política de Segurança da Informação | Seção: Uso de ferramentas de inteligência artificial externas
SCORE: 0.49
STATUS: encontrado
```

### P09

Versão extrativa:

```
PERGUNTA: Qual é o orçamento anual de treinamento por colaborador?
RESPOSTA: Cada colaborador tem um orçamento anual de 2000 reais para treinamentos. O saldo não utilizado não é transferido para o ano seguinte.
FONTE: POL-010 | Política de Treinamento e Desenvolvimento | Seção: Orçamento
SCORE: 0.36
STATUS: encontrado
```

Versão gerada:

```
PERGUNTA: Qual é o orçamento anual de treinamento por colaborador?
RESPOSTA: O orçamento anual de treinamento por colaborador é de 2000 reais.
FONTE: POL-010 | Política de Treinamento e Desenvolvimento | Seção: Orçamento
SCORE: 0.36
STATUS: encontrado
```

### P10

Versão extrativa:

```
PERGUNTA: Qual é a política de estacionamento da empresa?
RESPOSTA: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.
FONTE: nenhuma
SCORE: 0.21
STATUS: nao_encontrado
```

Versão gerada:

```
PERGUNTA: Qual é a política de estacionamento da empresa?
RESPOSTA: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.
FONTE: nenhuma
SCORE: 0.21
STATUS: nao_encontrado
```

### Tabela comparativa

| Pergunta | Doc esperado | STATUS extrativa | STATUS gerada | Fonte | Score | Tokens ent/saída | Latência extrativa (ms) | Latência gerada (ms) | Custo gerada (US$) | Fidelidade (automática) | Fidelidade (revisão manual) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P01 | POL-002 | encontrado | encontrado | POL-002 | 0.42 | 192/27 | 8 | 2477 | 0.000059 | revisar | fiel |
| P02 | POL-005 | encontrado | encontrado | POL-005 | 0.54 | 181/17 | 8 | 638 | 0.000046 | sim | fiel |
| P03 | POL-003 | encontrado | encontrado | POL-003 | 0.54 | 167/22 | 8 | 1014 | 0.000050 | sim | fiel |
| P04 | POL-006 | encontrado | encontrado | POL-006 | 0.39 | 185/31 | 9 | 858 | 0.000063 | sim | fiel |
| P05 | POL-009 | encontrado | encontrado | POL-009 | 0.38 | 170/15 | 9 | 660 | 0.000042 | revisar | fiel |
| P06 | POL-007 | encontrado | encontrado | POL-007 | 0.54 | 159/19 | 8 | 777 | 0.000045 | sim | fiel |
| P07 | POL-008 | encontrado | encontrado | POL-008 | 0.38 | 183/22 | 6 | 1085 | 0.000052 | sim | fiel |
| P08 | POL-009 | encontrado | encontrado | POL-009 | 0.49 | 210/37 | 13 | 1281 | 0.000074 | sim | fiel, com ressalva |
| P09 | POL-010 | encontrado | encontrado | POL-010 | 0.36 | 177/24 | 8 | 913 | 0.000054 | sim | fiel |
| P10 | nao_encontrado | nao_encontrado | nao_encontrado | nenhuma | 0.21 | 0/0 | 11 | 8 | 0.000000 | n/a | n/a |

A latência da versão gerada inclui a busca mais a chamada ao modelo; a da extrativa inclui só a busca.

### Fidelidade ao documento

Cada resposta gerada foi comparada com o trecho da fonte (o texto que a versão extrativa devolve).

- As 9 respostas geradas trazem apenas informações presentes no trecho, sem acréscimos.
- Na verificação automática, P01 e P05 ficaram como "revisar" porque o critério confere palavras: elas usam termos que não aparecem no trecho, como "você", "solicitar" (o trecho diz "solicitação") e "corporativa" (termo da pergunta). Na revisão manual, ambas são fiéis.
- P08: a resposta começa com "Não" e mantém a condição "sem aprovação prévia da área de Segurança da Informação". Está fiel, mas o "Não" isolado simplifica a regra, que admite o uso com aprovação.
- As respostas geradas omitem detalhes que a extrativa traz e que a pergunta não pedia, como o prazo de 5 dias úteis para o gestor decidir (P01) e os dias presenciais obrigatórios (P02).
- P10: nas duas versões o STATUS é `nao_encontrado`, FONTE é `nenhuma` e o modelo não foi chamado (0 tokens de entrada e saída).

### Custo e latência

| Medida | Extrativa | Gerada |
|---|---|---|
| Tokens nas 9 perguntas com resposta (entrada / saída) | 0 / 0 | 1624 / 214 |
| Custo total estimado das 10 perguntas | US$ 0,00 | US$ 0,000484 |
| Latência média nas 9 perguntas com resposta | cerca de 9 ms | cerca de 1078 ms (mediana 913 ms) |

A pergunta P01 foi a mais lenta (2477 ms), provavelmente por ser a primeira chamada ao modelo.

### Trade-offs

- A versão gerada responde direto ao que foi perguntado, com uma frase curta, mas é mais de 100 vezes mais lenta e tem custo por chamada, embora pequeno (cerca de US$ 0,000054 por pergunta).
- A versão extrativa é instantânea e gratuita, e por construção não inventa nada, mas devolve o trecho inteiro, com informações extras.
- A geração pode omitir condições do documento (P02 e P08), por isso FONTE e SCORE continuam vindo da busca e a resposta precisa ser conferida com o trecho.

## Parte 5: custo e operação

### Premissas de uso (mensal, us-east-1, sem descontar o nível gratuito)

- 1 recarga completa do corpus: 13 arquivos em `raw/`, ou seja, 13 execuções do Lambda (512 MB, 4,4 s cobrados, o valor medido na primeira execução).
- 1 execução do crawler, com 0,1176 DPU-hora, a quantidade medida na execução real.
- 100 consultas no Athena, cada uma com a cobrança mínima de 10 MB.
- 1.000 perguntas ao assistente, com 180 tokens de entrada e 24 de saída (média medida na Parte 4). Por segurança, todas chamam o modelo e releem os 13 arquivos do bucket.
- Armazenamento no S3 e logs no CloudWatch arredondados para cima, para 0,01 GB cada.

### Estimativa mensal

| Serviço | Quantidade | Preço unitário (US$) | Custo mensal (US$) |
|---|---|---|---|
| Bedrock (Qwen3 Next 80B A3B) | 180 mil tokens de entrada e 24 mil de saída | 0,14 e 1,20 por milhão | 0,0540 |
| Glue crawler | 0,1176 DPU-hora | 0,44 por DPU-hora | 0,0517 |
| S3, leituras | 15.000 GET | 0,0004 por mil | 0,0060 |
| Athena | 100 consultas de 10 MB | 5,00 por TB | 0,0050 |
| CloudWatch Logs | 0,01 GB | 0,50 por GB | 0,0050 |
| S3, gravações | 230 PUT | 0,005 por mil | 0,0012 |
| Lambda | 28,6 GB-segundo | 0,0000166667 por GB-segundo | 0,0005 |
| S3, armazenamento | 0,01 GB | 0,023 por GB | 0,0002 |
| Total calculado | | | cerca de 0,12 |

Valor no AWS Pricing Calculator: US$ 0,16 por mês (US$ 1,92 em 12 meses), em estimativa criada em 30/12/2026. Link da estimativa: https://calculator.aws/#/estimate?id=3d5ed8fa3a2fbe69bbb416168429fdd7996070f4

| Serviço na calculadora | Entrada informada | Custo mensal (US$) |
|---|---|---|
| Bedrock (Qwen3 Coder 30B A3B, como aproximação) | 1 chamada por minuto, 1 hora por dia, 180 tokens de entrada e 24 de saída | 0,07 |
| Glue crawler | 1 crawler, 10 minutos | 0,07 |
| S3 | 0,01 GB, 230 PUT e 15.000 GET | 0,01 |
| CloudWatch Logs | 0,01 GB | 0,01 |
| Athena | 100 consultas de 10 MB | 0,00 |
| Lambda | 13 execuções | 0,00 |
| Total | | 0,16 |

A calculadora ficou US$ 0,04 acima do total calculado por dois motivos:

- Bedrock: o Qwen3 Next 80B A3B, usado pelo assistente, não estava na lista da calculadora. Foi usado o Qwen3 Coder 30B A3B, com preço próximo (US$ 0,15 e US$ 0,60 por milhão de tokens). Os campos de uso não aceitaram decimais, então o menor volume possível foi de cerca de 1.800 perguntas por mês, e não 1.000.
- Glue: a calculadora aplica o mínimo de 10 minutos por execução (0,17 hora x US$ 0,44). Na fatura, a execução real foi cobrada por 0,118 DPU-hora.

Gasto real em dezembro de 2026, consultado no console (Billing) em 30/12/2026: US$ 0,49, valor ainda estimado pela AWS. Limite do programa: US$ 5,00.

| Serviço na fatura | Quantidade | Valor (US$) |
|---|---|---|
| AWS Config | 145 itens de configuração registrados | 0,44 |
| Glue crawler | 0,118 DPU-hora | 0,05 |
| Bedrock | 1.638 tokens de entrada e 216 de saída | 0,00 |
| Demais serviços (S3, Lambda, Athena, CloudWatch e outros) | uso abaixo de um centavo ou no nível gratuito | 0,00 |

O AWS Config registra mudanças de configuração na conta e não é um componente deste pipeline. Por isso, ele aparece no gasto real, mas não na estimativa. Os componentes do desafio somaram US$ 0,05, quase tudo do crawler.

Na estimativa, o Bedrock e o crawler respondem juntos por cerca de 85% do custo. O crawler é cobrado a cada execução, por isso roda sob demanda, só quando a estrutura dos dados muda. O custo do Bedrock cresce com o número de perguntas: 10.000 por mês custariam cerca de US$ 0,54.

Os preços vêm da lista pública da AWS, e os do Bedrock e do crawler foram confirmados na fatura. São os mesmos preços do Bedrock usados na Parte 4.

### Localização dos logs

| Componente | Onde ficam os registros |
|---|---|
| Lambda | CloudWatch Logs, grupo `/aws/lambda/desafio1-ingestao` |
| Glue crawler | CloudWatch Logs, grupo `/aws-glue/crawlers`, stream `desafio1-crawler` |
| Athena | Histórico de consultas no console do Athena, por 45 dias. Os resultados ficavam em `athena-results/` |
| Bedrock | Chamadas no histórico de eventos do CloudTrail e métricas no CloudWatch (`AWS/Bedrock`). O log do conteúdo das chamadas é opcional e não foi ativado |
| S3 | Operações de bucket no CloudTrail. O recebimento de cada arquivo é registrado pelo Lambda |
| Assistente | Roda localmente: a saída aparece no terminal e é gravada em `saidas_parte4.md` |

### Recursos removidos

Remoção feita em 30/12/2026 e conferida no mesmo dia, às 18h57 (UTC), pelo CloudShell.

| Recurso | Motivo | Conferência |
|---|---|---|
| Crawler `desafio1-crawler` | As tabelas já estão no catálogo e não dependem dele | `aws glue get-crawler` devolveu `EntityNotFoundException`: `Crawler entry with name desafio1-crawler does not exist` |
| Objetos em `athena-results/` | Resultados temporários, já registrados neste arquivo | `aws s3 rm --recursive`, repetido na conferência, não encontrou nenhum objeto para remover |

### Recursos mantidos até a devolutiva

| Recurso | Motivo |
|---|---|
| Bucket com `raw/`, `trusted/` e `refined/` | Fonte do assistente e das tabelas, com menos de 1 MB |
| Lambda `desafio1-ingestao`, evento do S3 e role | Só geram custo quando um arquivo chega |
| Banco `desafio1_db` e suas tabelas | Permitem repetir as consultas |
| Grupos de log `/aws/lambda/desafio1-ingestao` e `/aws-glue/crawlers` | Evidência da ingestão e do crawler, com retenção de 30 dias |