-- Consulta 2: junta as duas tabelas e conta as seções por documento
SELECT d.doc_id, d.titulo, d.status, COUNT(*) AS secoes
FROM documentos d
JOIN chunks c ON c.doc_id = d.doc_id
GROUP BY d.doc_id, d.titulo, d.status
ORDER BY d.doc_id;
