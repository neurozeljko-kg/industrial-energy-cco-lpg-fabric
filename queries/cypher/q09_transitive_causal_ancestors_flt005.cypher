MATCH (anc:FaultEvent)-[:DIRECTLY_CAUSES*1..6]->(target:FaultEvent {faultId: 'FLT-005'})
RETURN DISTINCT anc.faultId AS ancestor,
       anc.label AS label,
       anc.causalProbability AS prob
ORDER BY prob DESC