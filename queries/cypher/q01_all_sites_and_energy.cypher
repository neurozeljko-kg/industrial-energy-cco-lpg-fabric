MATCH (s:FacilitySite)
RETURN s.siteCode AS siteCode,
       s.label AS label,
       s.countryIso AS country,
       s.energyMwh AS energyMwh
ORDER BY siteCode