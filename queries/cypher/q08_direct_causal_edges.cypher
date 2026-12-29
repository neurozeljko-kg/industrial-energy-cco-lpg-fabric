MATCH (src:FaultEvent)-[r:DIRECTLY_CAUSES]->(dst:FaultEvent)
RETURN src.faultId AS src,
       src.label AS srcLabel,
       dst.faultId AS dst,
       dst.label AS dstLabel,
       r.causalWeight AS weight
ORDER BY src, dst