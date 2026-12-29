# ADR-05: Tiered Data Classification, Zero-Leak Anonymization, JWT RBAC & Read-Only MCP/A2A

- **Status:** Accepted
- **Date:** 2026-12-29
- **Deciders:** Information Security & Governance

## Context
Industrial knowledge graphs unify public catalog items, partner-shareable robotics assets, internal maintenance economics (`ownerEmail`, `internalCostUsd`), and sensitive dual-use equipment (`CLASSIFIED`, e.g., `AST-CZ-900` turbine control notes). Naive row filtering leaves dangling graph edges, allows unlabeled linked nodes (components, sensors, work orders) to leak indirect facts, or exposes unsafe write queries through NL2Query/MCP agent interfaces.

## Decision
1. Enforce a **4-tier fail-closed classification model** (`PUBLIC < PARTNER < INTERNAL < CLASSIFIED`) in `security/partner_anonymizer.py`:
   - Unlabeled linked nodes inherit the strictest reachable neighbor classification via fixed-point propagation; isolated unlabeled nodes default fail-closed to `INTERNAL`.
   - Dangling edges referencing redacted nodes are pruned.
   - Sensitive fields (`ownerEmail`, `internalCostUsd`, `classifiedNote`) are scrubbed outside `CLASSIFIED` scope.
   - Supplier IDs are deterministically pseudonymized (`SHA-256` salted digest) for external tiers; `PUBLIC` also redacts supplier names and LEIs.
   - Every export runs an automated post-export leak scan checking blocked IDs, sensitive markers, and email regexes.
2. Protect FastAPI (`service/api.py`) with **JWT Bearer RBAC** (`Viewer`, `Engineer`, `Auditor`, `Admin`) using HS256 secret injection via `JWT_SECRET_KEY` (with ephemeral random secret fallback for dev/test only, zero hardcoded production credentials).
3. Restrict `NL2Query` (`retrieval/nl2query_industrial.py`), Cypher (`15`), Gremlin (`10`), SPARQL (`15`), and MCP tools (`service/mcp_server.py`) to **read-only** operations, blocking mutating keywords (`INSERT`, `DELETE`, `DROP`, `MERGE`, `SET`, etc.), stacked queries, `SERVICE <>`, and `CALL apoc.*`, while preserving valid SPARQL `;` triple separators.
4. Instrument observability via structured JSON logs, Prometheus `/metrics` (dedicated `CollectorRegistry`), OpenTelemetry tracing, and OpenLineage 2.0.2 events (`data/exports/openlineage_events.jsonl`), plus A2A discovery (`/.well-known/agent.json`).

## Alternatives Considered
- **Client-side filtering after full graph export:** Unacceptable leak vector for `CLASSIFIED` IDs, PII, and internal commercial pricing.
- **Unrestricted LLM-generated Cypher/SPARQL execution:** Vulnerable to prompt injection and accidental destructive writes.

## Consequences
- **Positive:** Automated post-export audit recorded `0` leaks on both `PARTNER` (`27N/27R` kept, `27N` redacted) and `PUBLIC` (`6N/4R` kept, `48N` redacted) fixture exports. JWT RBAC tests enforce `401` (unauthenticated) and `403` (cross-tier access), PII scrubbing for `Engineer`, and `CLASSIFIED` redaction inside MCP `tool_asset_summary`.
- **Trade-off:** External-tier analytics cannot join across pseudonymized supplier aliases back to internal ERP records without Auditor/Admin authorization; production deployments should replace the dev HS256 secret with OIDC/JWKS from Azure Entra ID or Keycloak and add persistent OpenLineage transport.