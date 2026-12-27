-- Verificação 1: contagem de registros
SELECT 'documentos' AS tabela, COUNT(*) AS linhas FROM documentos
UNION ALL
SELECT 'chunks', COUNT(*) FROM chunks;