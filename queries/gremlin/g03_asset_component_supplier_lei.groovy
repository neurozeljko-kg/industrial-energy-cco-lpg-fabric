// Multi-hop Asset -> Component -> GLEIF Supplier traversal
g.V().hasLabel('Asset').as('a')
  .out('HAS_PART').as('c')
  .out('SUPPLIED_BY').as('s')
  .select('a', 'c', 's')
    .by('canonicalAssetId')
    .by('label')
    .by(project('name', 'lei').by('label').by('lei'))