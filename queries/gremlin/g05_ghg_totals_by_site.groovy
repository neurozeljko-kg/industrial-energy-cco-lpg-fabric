// Total GHG CO2e emissions aggregated per facility site
g.V().hasLabel('FacilitySite')
  .group()
    .by('siteCode')
    .by(out('HAS_EMISSION').values('co2eTonnes').sum())