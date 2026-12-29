MATCH (s:FacilitySite)-[:HAS_EMISSION]->(e:EmissionRecord)
WHERE e.citationConfidence >= 0.90
RETURN s.siteCode AS siteCode,
       e.emissionId AS emissionId,
       e.scope AS scope,
       e.co2eTonnes AS co2eTonnes,
       e.citationConfidence AS confidence
ORDER BY confidence DESC