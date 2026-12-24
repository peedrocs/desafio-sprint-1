# Desafio 1: do dado ao assistente na nuvem
 
## Decisões tomadas
 
### Parte 0
- Bucket privado (acesso público bloqueado), com três prefixos: raw, trusted e refined.
- Role do Lambda com menor privilégio: leitura só em `raw/`, gravação só em `trusted/` e `refined/`, e logs só do próprio grupo de log. Sem permissão de exclusão.
- Teste de acesso negado: a mesma role tentou `s3:DeleteObject` e foi negada.
 
 