// All upstream causal paths culminating in unplanned line stoppage FLT-005
g.V().has('FaultEvent', 'faultId', 'FLT-005')
  .repeat(in('DIRECTLY_CAUSES').simplePath())
  .until(__.inE('DIRECTLY_CAUSES').count().is(0))
  .path().by('faultId')