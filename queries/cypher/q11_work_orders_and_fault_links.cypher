MATCH (w:WorkOrder)
OPTIONAL MATCH (f:FaultEvent)-[:TRIGGERED_WORK_ORDER]->(w)
OPTIONAL MATCH (f)-[:AFFECTS_ASSET]->(a:Asset)
RETURN w.workOrderId AS woId,
       w.label AS label,
       w.status AS status,
       w.priority AS priority,
       f.faultId AS faultId,
       a.canonicalAssetId AS assetId
ORDER BY woId