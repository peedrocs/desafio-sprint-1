-- Consulta 3 (sem filtro de partição): varre todas as partições de status
SELECT doc_id, secao, texto
FROM chunks
WHERE texto LIKE '%dias%';

-- Consulta 3 (com filtro de partição): lê só a partição status=vigente
SELECT doc_id, secao, texto
FROM chunks
WHERE texto LIKE '%dias%'
  AND status = 'vigente';
