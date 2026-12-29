# ADR-06: Hypothesis-Driven Go/No-Go KPI Gate & Multi-Cloud Operations Strategy

- **Status:** Accepted
- **Date:** 2026-12-29
- **Deciders:** Principal Architecture Board

## Context
Enterprise neuro-symbolic platforms risk turning into "demo-ware" if architectural claims are not paired with explicit falsifiable hypotheses, measurable Go/No-Go thresholds, honest labeling of synthetic assumptions, and reproducible multi-cloud deployment manifests.

## Decision
Adopt the following **Hypothesis-Driven Go/No-Go KPI Table** evaluated continuously across `make phase1`–`phase6`, Python `pytest`, TypeScript `node --test`, and the 6-stage GitHub Actions pipeline (`.github/workflows/ci.yml`), backed by multi-cloud IaC (`Helm`, `Azure Bicep`, `AWS Terraform`).

| ID | Architectural Hypothesis | Metric & Threshold (Go Gate) | Measured Result (Local Verified) | Scope / Assumption Note | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **H1** | Upper-ontology disjointness prevents semantic modeling errors offline | `5/5` OWL negative proofs fail; `0` DL property hygiene violations | `5/5` conflicts proven; `0` hygiene issues | Offline MIREOT BFO/CCO/IOF/ESG; HermiT full check via Java OWL API / CI | **GO** |
| **H2** | Multi-Spec Compiler eliminates manual schema drift across 4 standards | `4` specs -> `5` valid artifacts + `2` reports with `0` manual edits | `15` classes, `79` JSON-LD terms, `9` SHACL shapes, `10` DDL, `15V/14E` Gremlin | Synthesized from representative OData/OpenAPI/AsyncAPI/ArchiMate fixtures | **GO** |
| **H3** | Isolated SHACL guardrails catch domain & stream faults precisely | `3/3` valid conform; `12/12` invalid isolated to exact `[IND-XX]` | `3/3` valid, `12/12` exact isolation; Kafka quarantined `3/7` (`IND-07/08/11`) | Enforced identically in batch, Kafka replay, MongoDB, and Agent PRs | **GO** |
| **H4** | Bilingual SKOS taxonomy improves fault-mode extraction over naive keywords | Ontology-grounded F1 > baseline F1 + `>= 0.25` delta | SKOS `F1=1.0000` vs naive baseline `0.2222` (`+0.7778`) | Measured on 12-note synthetic `@en/@de` corpus (re-measure on real CMMS logs) | **GO** |
| **H5** | Hybrid Qdrant + LPG GraphRAG improves multi-hop recall vs vector-only | Hybrid recall > vector-only recall + `>= 0.25` delta | `1.0000` vs `0.4167` (`+0.5833`, `qdrant_in_memory`, `vector(384)`) | Measured on 3 curated multi-hop questions; test with neural embeddings in prod | **GO** |
| **H6** | Causal `do(X=0)` intervention measurably lowers stoppage probability | `P(FLT-005 \| do(FLT-002=0))` reduced `>= 25%` relative | `0.700206 -> 0.402814` (`-42.47%` relative risk) | Synthetic noisy-OR edge weights & `$4,200/hr` downtime cost assumption | **GO** |
| **H7** | Bidirectional BPMN <-> Work-Item sync is idempotent and auditable | Second consecutive `--apply` produces `0` changes; hash chain intact | `dry=7`, `pass1=7`, `pass2=0`; `2` hash-chained JSONL entries | Tested against temp copy of fixture store to keep repo fixtures clean | **GO** |
| **H8** | Tiered anonymizer prevents `CLASSIFIED` & PII leaks in external exports | `0` leak findings in `PARTNER` and `PUBLIC` post-export audits | `PARTNER`: `27N` redacted, `0` leaks; `PUBLIC`: `48N` redacted, `0` leaks | Automated regex/ID/marker audit over JSON exports + MCP `redacted=True` | **GO** |
| **H9** | Ontology Authoring Agent approves valid PRs and blocks broken proposals | `100%` valid approved; corrupted negative control `REJECT_PR` | `4/4` manuals approved (`+8` classes, `+4` props); negative PR rejected | Deterministic section parser for reproducible CI; swap with LLM extractor in prod | **GO** |
| **H10** | Polyglot queries, API RBAC & TS client pass contract and safety checks | `15` SPARQL >= 1 row; `15` Cypher & `10` Gremlin read-only; TS `5/5` | `15/15` SPARQL (2–8 rows), `15/15` Cypher, `10/10` Gremlin, `53` Python + `5` TS tests | Live Neo4j 5 & Fuseki upload/execution verified in CI and via `.env` | **GO** |

## Multi-Cloud Deployment Strategy
- **Local Dev:** `docker-compose.yml` (`neo4j:5`, `secoresearch/fuseki`, `pgvector/pgvector:pg16`, `qdrant`, `api`).
- **Kubernetes:** Standalone Helm chart `deploy/helm/industrial-kg` (`v1.1.0`, non-root security context, Prometheus scrape annotations, liveness/readiness probes, CPU HPA `2–6`).
- **Azure:** `deploy/azure/main.bicep` (Container Apps with SystemAssigned Managed Identity, Log Analytics, RBAC Key Vault with public access disabled, external secrets via `@secure()` params).
- **AWS:** `deploy/terraform/` (private VPC across 2 AZs, AES-256 versioned non-public S3 for Delta/Parquet/RDF-star, IAM-authenticated encrypted Amazon Neptune for Gremlin).

## No-Go / Re-Evaluation Triggers Before Production Rollout
1. Any live HermiT unsatisfiability or SHACL failure across real plant SCADA/SAP extracts.
2. Extraction F1 drop below `0.85` when moving from synthetic `@en/@de` notes to uncurated technician free-text logs.
3. Any finding from `partner_security_audit.json` (`leak_count > 0`) or unauthenticated write exposure.
4. Replacing deterministic hash embeddings with managed/local neural embeddings requires re-benchmarking `p95` latency and `pgvector` HNSW recall.

## Consequences
- **Positive:** Clear separation between verified local/CI facts and illustrative assumptions, allowing reviewers and engineering leads to audit every claim directly against `reports/*.json` and `reports/*.md`.
- **Trade-off:** Maintaining 6 ADR documents and multi-cloud manifests adds documentation overhead, which is justified by auditability and cloud portability.