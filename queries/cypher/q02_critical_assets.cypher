MATCH (a:Asset {criticalityBand: 'Critical'})-[:LOCATED_AT]->(s:FacilitySite)
RETURN a.canonicalAssetId AS assetId,
       a.label AS label,
       a.criticalityScore AS score,
       s.siteCode AS siteCode
ORDER BY score DESC