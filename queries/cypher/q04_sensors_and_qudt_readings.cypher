MATCH (a:Asset)-[:MONITORED_BY]->(sen:Sensor)-[:PRODUCED_OBSERVATION]->(o:Observation)
RETURN a.canonicalAssetId AS assetId,
       o.observableProperty AS obsProp,
       o.numericValue AS value,
       o.unit AS unit,
       o.resultTime AS resultTime
ORDER BY assetId