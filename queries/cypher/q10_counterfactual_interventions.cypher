MATCH (f:FaultEvent)-[:MITIGATED_BY]->(i:CounterfactualIntervention)
RETURN i.interventionId AS intervention,
       i.label AS label,
       i.interventionCostUsd AS costUsd,
       i.expectedDowntimeAvoidedHrs AS avoidedHrs,
       f.faultId AS targetFault
ORDER BY avoidedHrs DESC