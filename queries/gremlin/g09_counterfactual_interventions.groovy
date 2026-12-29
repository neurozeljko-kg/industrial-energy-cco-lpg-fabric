// Counterfactual preventive interventions linked to fault events
g.V().hasLabel('FaultEvent').as('f')
  .out('MITIGATED_BY').as('i')
  .select('f', 'i')
    .by('faultId')
    .by(valueMap('interventionId', 'label', 'interventionCostUsd', 'expectedDowntimeAvoidedHrs'))