MATCH (n)
WHERE n.dataClassification = 'CLASSIFIED'
RETURN labels(n)[0] AS entityLabel,
       coalesce(n.canonicalAssetId, n.siteCode, n.lineId, n.supplierId, n.componentId) AS entityId,
       n.label AS label
ORDER BY entityLabel, entityId