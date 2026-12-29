// Directed causal fault-tree edges with weights and mechanisms
g.E().hasLabel('DIRECTLY_CAUSES')
  .project('src', 'dst', 'weight', 'mechanism')
    .by(outV().values('faultId'))
    .by(inV().values('faultId'))
    .by('causalWeight')
    .by('mechanism')