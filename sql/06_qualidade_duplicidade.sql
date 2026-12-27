-- Verificação 3: duplicidade
SELECT doc_id, secao, COUNT(*) AS n
FROM chunks
GROUP BY doc_id, secao
HAVING COUNT(*) > 1;