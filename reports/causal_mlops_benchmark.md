# Causal Reasoning & MLOps Benchmark Report

- **Status:** `PASS`
- **DAG target:** `FLT-005` (2 causal chains)
- **Baseline P(FLT-005):** `0.700206`
- **After `do(FLT-002=0)`:** `0.402814` (`-42.47%` relative risk)
- **After `do(FLT-002=0, FLT-003=0)`:** `0.0`

## Fault-Mode Extraction Quality (12 synthetic @en/@de notes)
| Strategy | Precision | Recall | F1 |
| :--- | :---: | :---: | :---: |
| Bilingual SKOS/Ontology Extractor | 1.0 | 1.0 | 1.0 |
| Naive English Keyword Baseline | 1.0 | 0.125 | 0.2222 |

## Local MLOps Latency & Throughput
| Workload | Iterations | p50 (ms) | p95 (ms) | Throughput |
| :--- | :---: | :---: | :---: | :---: |
| Causal Root-Cause + Counterfactual | 200 | 0.0813 | 0.0898 | 11991.4 req/s |
| Batch SKOS Extraction (12 notes) | 100 | 0.1219 | 0.127 | 7748.2 batch/s |

## Illustrative Cost Model (per 1,000 requests)
- Deterministic KG + SKOS pipeline: `~$0.02` (`0` LLM tokens)
- LLM-only fallback reference: `~$3.60` (`~1.2M` tokens, illustrative estimate)
