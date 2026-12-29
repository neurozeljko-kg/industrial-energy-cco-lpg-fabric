MATCH (f:FaultEvent)-[:AFFECTS_ASSET]->(a:Asset)-[:HAS_PART]->(c:Component)-[:SUPPLIED_BY]->(sup:Supplier)
RETURN sup.supplierId AS supplierId,
       sup.label AS supplierLabel,
       count(DISTINCT f) AS linkedFaults,
       collect(DISTINCT a.canonicalAssetId) AS impactedAssets
ORDER BY linkedFaults DESC, supplierId