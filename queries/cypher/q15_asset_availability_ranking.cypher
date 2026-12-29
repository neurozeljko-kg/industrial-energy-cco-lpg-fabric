MATCH (a:Asset)
WHERE a.mtbfHours IS NOT NULL AND a.mttrHours IS NOT NULL
RETURN a.canonicalAssetId AS assetId,
       a.mtbfHours AS mtbf,
       a.mttrHours AS mttr,
       round(toFloat(a.mtbfHours) / (toFloat(a.mtbfHours) + toFloat(a.mttrHours)), 6) AS availability
ORDER BY availability DESC