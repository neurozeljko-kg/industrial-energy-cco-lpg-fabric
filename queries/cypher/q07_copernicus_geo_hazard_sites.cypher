MATCH (s:FacilitySite)-[:IN_HAZARD_ZONE]->(hz:GeoHazardZone)
RETURN s.siteCode AS siteCode,
       hz.zoneId AS hazardZone,
       hz.hazardType AS hazardType,
       hz.hazardRiskLevel AS riskLevel,
       hz.sourceSystem AS sourceSystem
ORDER BY siteCode