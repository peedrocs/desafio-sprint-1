-- Consulta 1: documentos e status de vigência
SELECT doc_id, titulo, area_responsavel, versao, status
FROM documentos
ORDER BY doc_id;
