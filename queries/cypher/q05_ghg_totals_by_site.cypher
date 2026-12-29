MATCH (s:FacilitySite)-[:HAS_EMISSION]->(e:EmissionRecord)
RETURN s.siteCode AS siteCode,
       round(sum(e.co2eTonnes), 3) AS totalCo2eTonnes
ORDER BY totalCo2eTonnes DESC