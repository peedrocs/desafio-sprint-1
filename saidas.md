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

Resultado em `trusted/` após enviar `metadados.csv` e os 12 documentos para `raw/`:

| Local | Arquivos |
|---|---|
| `trusted/documentos/` | 1 (`documentos.parquet`) |
| `trusted/chunks/status=vigente/` | 11 |
| `trusted/chunks/status=revogada/` | 1 (POL-004) |
| Total | 13 |

Reprocessamento: o arquivo `POL-002_ferias.md` foi enviado uma segunda vez para `raw/`.

| Momento | Objetos em `trusted/` |
|---|---|
| Antes do reenvio | 13 |
| Depois do reenvio | 13 |

O reenvio sobrescreveu `trusted/chunks/status=vigente/POL-002.parquet` e não criou arquivo novo, porque o nome de saída é fixo por documento. O resultado não foi duplicado.

Teste local complementar (`src/teste_local.py`, com S3 simulado em memória):

```
documentos=12 chunks=46 arquivos_trusted=13
idempotencia ok: 13 arquivos em trusted, nada duplicado
quarentena ok: ['refined/quarentena/DOC-FALSO.md.json']
```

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

Consulta 2, com junção das duas tabelas (`sql/02_join_secoes_por_documento.sql`):

```sql
SELECT d.doc_id, d.titulo, d.status, COUNT(*) AS secoes
FROM documentos d
JOIN chunks c ON c.doc_id = d.doc_id
GROUP BY d.doc_id, d.titulo, d.status
ORDER BY d.doc_id;
```

Resultado: 12 linhas (um registro por documento, com a contagem de seções). Dados varridos: 1,60 KB.

Consulta 3, sem e com filtro de partição (`sql/03a_...sql` e `sql/03b_...sql`):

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