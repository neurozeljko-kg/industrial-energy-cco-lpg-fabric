// Asset telemetry observations through SCADA/IIoT sensors
g.V().hasLabel('Asset').as('a')
  .out('MONITORED_BY')
  .out('PRODUCED_OBSERVATION').as('o')
  .select('a', 'o')
    .by('canonicalAssetId')
    .by(valueMap('observableProperty', 'numericValue', 'unit', 'resultTime'))