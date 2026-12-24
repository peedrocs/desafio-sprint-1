# Evidências

## Parte 0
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
			"Action": [
				"logs:CreateLogStream",
				"logs:PutLogEvents"
			],
			"Resource": "arn:aws:logs:us-east-1:018687644390:log-group:/aws/lambda/desafio1-ingestao:*"
		}
	]
}
```

Justificativa de cada permissão:
 
| Permissão | Recurso | Por que é necessária |
|---|---|---|
| s3:GetObject | raw/* | Apenas ler os arquivos recebidos na zona raw |
| s3:PutObject | trusted/* e refined/* | Gravar os dados processados e os registros de quarentena |
| logs:CreateLogGroup | grupo de log da função | Criar o grupo de log da função |
| logs:CreateLogStream, logs:PutLogEvents | grupo de log da função | Registrar as execuções no CloudWatch |

Teste de acesso negado (código em `src/teste_acesso_negado.py`), tentando `s3:DeleteObject` com a mesma role:
 
```
NEGADO: An error occurred (AccessDenied) when calling the DeleteObject operation: User: arn:aws:sts::018687644390:assumed-role/desafio1-lambda-role/desafio1-ingestao is not authorized to perform: s3:DeleteObject on resource: "arn:aws:s3:::desafio1-pedro-018687644390/raw/teste.txt" because no identity-based policy allows the s3:DeleteObject action
```
 
Resultado: a ação fora da política foi negada.