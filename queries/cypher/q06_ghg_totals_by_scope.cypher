MATCH (e:EmissionRecord)
RETURN e.scope AS scope,
       round(sum(e.co2eTonnes), 3) AS scopeTotalTonnes
ORDER BY scope