# ADR-04: Deterministic Causal Fault Reasoning (C-RME) & Idempotent BPMN <-> Work-Item Sync

- **Status:** Accepted
- **Date:** 2026-12-29
- **Deciders:** Reliability Engineering & MLOps

## Context
Unplanned line stoppages require explainable root-cause chains and defensible maintenance ROI comparisons rather than opaque LLM text generation. Similarly, operationalizing maintenance recommendations across BPMN 2.0 safety models and Jira/ADO-style work stores fails in practice when sync scripts duplicate tickets, hard-delete retired records, or leave no tamper-evident audit trail.

## Decision
1. Build a deterministic **Causal Fault Engine** (`reasoning/causal_fault_engine.py`) backed by NetworkX DAG validation, full simple-path root-cause tracing, noisy-OR probability propagation, Pearl-style `do(X=0)` counterfactual intervention simulation, and **PROV-O JSON-LD** explanation records. Reject any cyclic causal graph immediately.
2. Benchmark causal inference and bilingual `@en/@de` SKOS-grounded fault-mode extraction (`reasoning/eval_causal_and_mlops.py`) against a naive English keyword baseline, capturing real local `p50`/`p95` latency and throughput metrics alongside clearly labeled illustrative cost assumptions.
3. Implement an **idempotent bidirectional BPMN 2.0 <-> Work-Item sync engine** (`sync_engine/process_work_sync.py`) with:
   - explicit diff plans (`CREATE`, `UPDATE`, `DEPRECATE`, `BACK_SYNC_STATUS`, `NOOP`),
   - side-effect-free `--dry-run`,
   - non-destructive soft deprecation (`OBSOLETE_IN_BPMN`) for removed steps,
   - reverse status mirroring into BPMN state,
   - append-only **SHA-256 hash-chained** audit log (`sync_engine/audit_history.jsonl`).

## Alternatives Considered
- **LLM-only root-cause guessing without causal DAG:** Hallucination risk, poor reproducibility, higher API cost, and weak auditability for regulated industrial reliability.
- **Destructive ticket sync (delete-and-recreate):** Breaks work-order history, corrupts auditability, and fails idempotency checks.

## Consequences
- **Positive:** Verified on the synthetic fault graph: `FLT-005` baseline probability `0.700206` drops to `0.402814` under `do(FLT-002=0)` (`-42.47%` relative risk) and `0.0` under `do(FLT-002=0, FLT-003=0)`. Bilingual SKOS extraction achieved `F1=1.0` vs naive baseline `0.2222` on the 12-note synthetic `@en/@de` corpus. BPMN sync converged cleanly (`dry=7`, `pass1=7`, `pass2=0`, 2 hash-chained audit entries).
- **Limitations & Assumptions:** Fault probabilities, downtime cost (`$4,200/hr`), and maintenance intervention costs are illustrative synthetic assumptions for reference architecture verification and must be calibrated against plant CMMS/SCADA failure histories before real-world budget decisions.