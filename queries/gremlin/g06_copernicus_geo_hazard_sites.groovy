// Facility sites mapped to Copernicus geo-hazard risk zones
g.V().hasLabel('FacilitySite').as('s')
  .out('IN_HAZARD_ZONE').as('hz')
  .select('s', 'hz')
    .by('siteCode')
    .by(valueMap('zoneId', 'hazardType', 'hazardRiskLevel', 'sourceSystem'))