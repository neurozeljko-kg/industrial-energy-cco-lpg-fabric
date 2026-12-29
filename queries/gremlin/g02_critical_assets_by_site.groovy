// Critical assets ranked by criticalityScore with parent FacilitySite
g.V().has('Asset', 'criticalityBand', 'Critical')
  .order().by('criticalityScore', desc)
  .project('assetId', 'label', 'score', 'siteCode')
    .by('canonicalAssetId')
    .by('label')
    .by('criticalityScore')
    .by(out('LOCATED_AT').values('siteCode'))