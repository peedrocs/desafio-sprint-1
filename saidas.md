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