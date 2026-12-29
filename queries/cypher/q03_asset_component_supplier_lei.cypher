MATCH (a:Asset)-[:HAS_PART]->(c:Component)-[:SUPPLIED_BY]->(sup:Supplier)
RETURN a.canonicalAssetId AS assetId,
       c.label AS componentLabel,
       sup.label AS supplierLabel,
       sup.lei AS lei
ORDER BY assetId, componentLabel