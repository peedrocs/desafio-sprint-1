-- Verificação 2: valores nulos ou vazios em chunks
SELECT
  SUM(CASE WHEN doc_id IS NULL THEN 1 ELSE 0 END) AS doc_id_nulo,
  SUM(CASE WHEN secao IS NULL THEN 1 ELSE 0 END) AS secao_nula,
  SUM(CASE WHEN texto IS NULL OR TRIM(texto) = '' THEN 1 ELSE 0 END) AS texto_vazio,
  SUM(CASE WHEN status IS NULL THEN 1 ELSE 0 END) AS status_nulo
FROM chunks;
