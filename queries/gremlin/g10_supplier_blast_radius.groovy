// Outage blast radius from Supplier SUP-DE-01 across components, assets, and active faults
g.V().has('Supplier', 'supplierId', 'SUP-DE-01')
  .in('SUPPLIED_BY')
  .in('HAS_PART').dedup().as('asset')
  .optional(in('AFFECTS_ASSET'))
  .path().by(coalesce(values('supplierId'), values('componentId'), values('canonicalAssetId'), values('faultId')))