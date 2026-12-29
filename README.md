<div align="center">

# Industrial Energy & C-RME Knowledge Fabric

### Enterprise Neuro-Symbolic Digital Twin · Causal Reliability Engine · ESG/GHG Semantic Data Fabric

**Grounded in BFO 2020 · CCO · IOF Core · ISO 15926 / ISA-95 · W3C SSN/SOSA · OWL-Time · QUDT · Bilingual SKOS (`@en`/`@de`) · RDF-star**

[![CI Pipeline](https://github.com/neurozeljko-kg/industrial-energy-cco-lpg-fabric/actions/workflows/ci.yml/badge.svg)](https://github.com/neurozeljko-kg/industrial-energy-cco-lpg-fabric/actions/workflows/ci.yml)
![OWL 2 DL](https://img.shields.io/badge/OWL%202%20DL-BFO%202020%20%2B%20CCO%20%2B%20IOF-1f6feb?style=flat-square)
![SHACL](https://img.shields.io/badge/SHACL-12%20Guardrails-2da44e?style=flat-square)
![RDF-star](https://img.shields.io/badge/RDF--star-GraphDB%20%26%20Fuseki-6f42c1?style=flat-square)
![Neo4j AuraDB](https://img.shields.io/badge/Neo4j%20AuraDB-54N%20%2F%2060R%20Live-008cc1?style=flat-square)
![Polyglot Engines](https://img.shields.io/badge/Queries-SPARQL%20%7C%20Cypher%20%7C%20Gremlin-0b7285?style=flat-square)
![FastAPI](https://img.shields.io/badge/API-FastAPI%20v1.1.0%20%7C%20OAS%203.1-009688?style=flat-square)
![MCP & A2A](https://img.shields.io/badge/Agents-MCP%20(5%20Tools)%20%7C%20A2A-e36209?style=flat-square)
![Languages](https://img.shields.io/badge/Stack-Python%20%7C%20TypeScript%20%7C%20Java%20OWL%20API-444?style=flat-square)
![IaC](https://img.shields.io/badge/IaC-Helm%20%7C%20Azure%20Bicep%20%7C%20Terraform-5c2d91?style=flat-square)
![Tests](https://img.shields.io/badge/Tests-54%20pytest%20%7C%205%20TS%20client-2da44e?style=flat-square)

[**Thesis**](#executive-thesis) · [**Architecture**](#architecture-blueprints) · [**Scorecard**](#verified-engineering-scorecard) · [**Ontologies & SHACL**](#ontology-discipline--shacl-guardrails) · [**Causal & RDF-star**](#causal-reliability--rdf-star-provenance) · [**LPG Model**](#canonical-property-graph-neo4j-auradb) · [**Compiler & Pipelines**](#multi-spec-compiler-idempotent-sync--data-stack) · [**4-Engine & GraphRAG**](#4-engine-query-analytics--graphrag) · [**Security & API**](#tiered-security-rbac--api-surface) · [**Visual Evidence**](#visual-evidence) · [**ADRs**](#architecture-decision-records-adrs) · [**Quickstart**](#quickstart--reproducibility) · [**Boundaries**](#verification-boundaries--trade-offs)

</div>

---

## Executive Thesis

Flat vector RAG breaks down in high-consequence industrial reliability, multi-site manufacturing, and auditable ESG reporting because dense embeddings collapse **physical containment, directional causality, measurement units, access boundaries, and document citations** into approximate cosine similarity.

**Industrial Energy & C-RME Knowledge Fabric** replaces ad-hoc prompt assembly with an ontology-governed, polyglot knowledge fabric spanning **Design → Build → Operate → Protect** across three manufacturing sites (`Munich / DE`, `Suzhou / CN`, `Brno / CZ`):

| Failure Mode in Typical AI/Data Stacks | Architectural Control in This Repository | Primary Modules |
| :--- | :--- | :--- |
| Class/instance drift & silent semantic contradictions | **BFO 2020 + CCO + IOF Core** alignment, OWL 2 DL disjointness axioms, bilingual **SKOS (`@en`/`@de`)** & offline catalogs | `ontology/`, `rules/` |
| Unauditable maintenance & root-cause claims | Directed causal fault DAG, **RDF-star** edge provenance, counterfactual `do`-calculus & **PROV-O** traces | `reasoning/`, `stores/` |
| Schema drift across ERP, SCADA & architecture docs | **Multi-Spec Compiler** translating OData v4, OpenAPI 3.1, AsyncAPI 3.0 & ArchiMate/SysML XMI into 5 artifacts | `compiler/` |
| Duplicate or destructive process-to-ticket syncs | Bidirectional **BPMN ↔ Work-Item** sync with `--dry-run`, diff plan & append-only `audit_history.jsonl` | `sync_engine/` |
| Fragmented ingestion, streaming & ESG provenance | Cross-product ER (Delta/SCADA/ERP), Kafka Avro/JSON replay, MongoDB mapper, Ontop OBDA/RML, Airflow DAG & dbt | `ingestion/`, `pipelines/` |
| Vendor lock-in on a single graph query dialect | Unified read-only suite across **SPARQL 1.1 (`15`)**, **Cypher/ISO GQL (`15`)** & **TinkerPop Gremlin (`10`)** | `queries/`, `retrieval/` |
| Leakage of restricted subgraphs to partners or agents | Tiered zero-leak anonymization (`PUBLIC`/`INTERNAL`/`PARTNER`/`CLASSIFIED`), **JWT RBAC** & redacted **MCP** tools | `security/`, `service/` |
| Prototype-only packaging without operational readiness | Async **FastAPI (`OAS 3.1`)**, Prometheus `/metrics`, OTel/OpenLineage hooks, TypeScript client, Java OWL API CLI, Helm/Bicep/Terraform & 6 ADRs | `service/`, `clients/`, `tools/`, `deploy/`, `adrs/` |

### 30-Second Architecture Snapshot

| Dimension | Value |
| :--- | :--- |
| **Canonical Digital Twin** | `54` nodes (`12` labels) · `60` directed relationships (`12` types) · `2` weakly connected components |
| **Ontology Corpus** | `3` Turtle modules (`952` asserted triples) · `4` SKOS schemes / `34` `@en`/`@de` concepts · `5/5` OWL negative conflicts proven |
| **Validation & Security Gates** | `12` SHACL shapes (`IND-01`–`IND-12`) · `12/12` isolated negatives · `0` leaks in `PARTNER` (`27N/27R`) & `PUBLIC` (`6N/4R`) audits |
| **Causal & Retrieval Lift** | `do(FLT-002 = 0)` reduces `P(FLT-005)` from `0.700206` → `0.402814` (`-42.47%`) · Synthetic GraphRAG recall `1.0` vs `0.4167` vector-only |
| **Polyglot Execution** | `15/15` SPARQL 1.1 · `15/15` Cypher/ISO GQL (**live AuraDB**) · `10/10` Gremlin · `4/4` RDF-star (**live GraphDB Desktop**) |
| **Automated Test Suites** | `54` Python `pytest` tests (`4.79s`, `QDRANT_URL=`) · `5` TypeScript client tests (`tsc --noEmit` + build + `node --test`) |

---

## Architecture Blueprints

### 1. End-to-End Polyglot Knowledge Fabric

```mermaid
flowchart LR
    subgraph Sources["Enterprise Inputs, Streams & Specs"]
        S1["3D CAD (Delta/Parquet)<br/>SCADA (CSV) · ERP (JSON)"]
        S2["Kafka Telemetry<br/>(Avro + JSON Schema)"]
        S3["MongoDB / NoSQL<br/>Field Documents"]
        S4["PostgreSQL + pgvector<br/>Ontop OBDA / VKG · RML"]
        S5["OData v4 · OpenAPI 3.1<br/>AsyncAPI 3.0 · ArchiMate/SysML"]
    end

    subgraph Governance["Semantic Compilation & Guardrails"]
        G1["Multi-Spec Compiler<br/>OWL · SHACL · JSON-LD · DDL · Gremlin"]
        G2["OWL 2 DL + 12 SHACL Shapes<br/>(IND-01..IND-12 Quarantine Gate)"]
        G3["Tiered Anonymizer<br/>PUBLIC / INTERNAL / PARTNER / CLASSIFIED"]
        G4["Idempotent BPMN Sync<br/>&amp; Ontology Authoring Agent"]
    end

    subgraph Stores["Polyglot Storage Plane"]
        T1["RDF / RDF-star<br/>GraphDB Desktop · Fuseki"]
        T2["LPG Property Graph<br/>Neo4j AuraDB (54N / 60R)"]
        T3["Vector Index<br/>Qdrant (Hybrid GraphRAG)"]
    end

    subgraph Serve["Reasoning, Analytics & Serving"]
        A1["Causal Fault Engine<br/>do-calculus · PROV-O"]
        A2["NetworkX Analytics<br/>PageRank · Louvain · Blast Radius"]
        A3["FastAPI v1.1.0 · JWT RBAC<br/>Prometheus /metrics · OTel"]
        A4["MCP Server (5 Tools) · A2A<br/>TypeScript Client"]
    end

    S1 --> G2
    S2 --> G2
    S3 --> G2
    S4 --> G2
    S5 --> G1 --> G2
    G2 --> T1
    G2 --> T2
    G2 --> T3
    G2 --> G3
    G4 --> T2
    T1 --> A1
    T2 --> A1
    T2 --> A2
    T3 --> A3
    A1 --> A3
    A2 --> A3
    G3 --> A3
    A3 --> A4
```

### 2. Upper, Middle & Domain Ontology Alignment

```mermaid
flowchart TB
    BFO["BFO 2020 Upper Foundation<br/>continuant (independent / dependent / generically dependent)<br/>vs occurrent (process / temporal region)"]
    CCO["CCO + IOF Core + ISO 15926 / ISA-95<br/>Facility · Site (DE/CN/CZ) · Production Line · Robotics Cell<br/>Asset · Component · Sensor · FaultEvent · WorkOrder"]
    ESG["W3C SSN/SOSA · OWL-Time · QUDT · GHG Protocol<br/>Observations · Units · Scope 1/2/3 · LCA<br/>Copernicus Geo-Hazard Zones · GLEIF Suppliers"]
    SKOS["Bilingual SKOS Taxonomy (@en / @de)<br/>4 Concept Schemes · 34 Concepts<br/>Equipment · Faults · Work Orders · Emissions"]
    RDFSTAR["RDF-star Quoted Causal Layer<br/>&lt;&lt; ?src ind:directlyCauses ?dst &gt;&gt;<br/>esg:confidenceScore · esg:sourceSpan · esg:citesDocument"]

    BFO --> CCO
    CCO --> ESG
    CCO --> SKOS
    CCO --> RDFSTAR
    ESG --> RDFSTAR
```

### 3. Canonical Property Graph Entity-Relationship Topology (`54N / 60R`)

```mermaid
erDiagram
    FacilitySite ||--o{ EmissionRecord : "HAS_EMISSION (6)"
    FacilitySite ||--o{ GeoHazardZone : "IN_HAZARD_ZONE (3)"
    Asset }o--|| FacilitySite : "LOCATED_AT (6)"
    Asset }o--|| ProductionLine : "BELONGS_TO_LINE (6)"
    Asset ||--o{ Component : "HAS_PART (7)"
    Component }o--|| Supplier : "SUPPLIED_BY (7)"
    Asset ||--o{ Sensor : "MONITORED_BY (6)"
    Sensor ||--o{ Observation : "PRODUCED_OBSERVATION (6)"
    FaultEvent }o--|| Asset : "AFFECTS_ASSET (5)"
    FaultEvent ||--o{ FaultEvent : "DIRECTLY_CAUSES (4)"
    FaultEvent ||--o{ CounterfactualIntervention : "MITIGATED_BY (2)"
    FaultEvent ||--o{ WorkOrder : "TRIGGERED_WORK_ORDER (2)"
```

### 4. Causal Fault Propagation DAG & Counterfactual `do`-Calculus

```mermaid
flowchart LR
    classDef fault fill:#d7f3f5,stroke:#0b7285,stroke-width:1.5px,color:#0b2f35
    classDef stop fill:#ffe3e3,stroke:#c92a2a,stroke-width:2px,color:#4a0f0f
    classDef act fill:#e7f5ff,stroke:#1971c2,stroke-dasharray:5 4,color:#0f2e4a

    F1["ex:FLT_001<br/>Pump P-401 Vibration / Bearing Wear"]:::fault
    F2["ex:FLT_002<br/>Bearing SKF-6205 Spalling"]:::fault
    F3["ex:FLT_003<br/>Cell R-310 Thermal Derating"]:::fault
    F4["ex:FLT_004<br/>Conveyor Robotics Overcurrent"]:::fault
    F5["ex:FLT_005<br/>Unplanned Line Stoppage<br/>Baseline P = 0.700206"]:::stop
    DO1["Intervention: do(FLT-002 = 0)<br/>P(FLT-005) = 0.402814 (-42.47%)"]:::act
    DO2["Joint: do(FLT-002 = 0, FLT-003 = 0)<br/>P(FLT-005) = 0.0"]:::act

    F1 -->|"0.86 · ex:DOC_P401<br/>Cyclic radial load"| F2
    F2 -->|"0.78 · ex:DOC_P401<br/>Upstream resistance"| F4
    F3 -->|"0.62 · ex:DOC_R310<br/>Lower trip margin"| F4
    F4 -->|"0.89 · ex:DOC_R310<br/>Emergency interlock"| F5
    DO1 -.-> F2
    DO2 -.-> F4
```

### 5. Runtime Request, Security & Provenance Sequence

```mermaid
sequenceDiagram
    actor Client as Agent / TypeScript Client
    participant API as FastAPI v1.1.0 (JWT RBAC)
    participant Guard as Policy / NL2Query Guard
    participant Store as Neo4j / RDF-star / Qdrant
    participant Anon as Tiered Anonymizer
    participant Obs as Prometheus / JSON Logs

    Client->>API: POST /v1/causal-diagnose or /v1/partner-export (Bearer JWT)
    API->>Obs: Record request start & span metadata
    API->>Guard: Verify role claim & read-only intent
    Guard-->>API: Authorized (or HTTP 400 / 403)
    API->>Store: Fetch causal chains, subgraph & vector context
    Store-->>API: Nodes, relationships & RDF-star provenance
    API->>Anon: Redact restricted fields/subgraphs for caller tier
    Anon-->>API: Sanitized payload (0 leaks in audit suite)
    API->>Obs: Increment counters & duration histogram
    API-->>Client: Grounded JSON response with document citations
```

### 6. Six-Stage OntoOps CI/CD & Multi-Cloud Validation Pipeline

```mermaid
flowchart LR
    S1["Stage 1<br/>riot Syntax +<br/>Java OWL API (Maven)"] --> S2["Stage 2<br/>ROBOT HermiT<br/>5/5 Disjointness Proofs"]
    S2 --> S3["Stage 3<br/>12 SHACL Shapes · dbt<br/>Airflow · Terraform Validate"]
    S3 --> S4["Stage 4<br/>Live Neo4j 5 &amp; Fuseki<br/>15/15 Query Parity"]
    S4 --> S5["Stage 5<br/>Idempotent Sync · pytest<br/>TS Client · Helm Lint"]
    S5 --> S6["Stage 6<br/>Consolidated Reports<br/>&amp; README Mermaid Gate"]
```

---

## Verified Engineering Scorecard

Every figure below comes directly from verified outputs of `scripts/check_phase1.py`, `scripts/verify_phase2.py`–`verify_phase6.py`, `reports/*.json`, `pytest`, `clients/ts-mcp-client`, GraphDB Desktop, Neo4j AuraDB, and live FastAPI inspection.

| Verification Gate | Status | Verified Result | Execution Scope |
| :--- | :---: | :--- | :--- |
| **Phase 1 — Ontologies & OWL 2 DL** | PASS | `18/18` files; offline catalogs (`ontology=3`, `negative=3`); `3` TTL modules (`444`/`236`/`272` triples); SKOS `@en`/`@de` (`4` schemes, `34` concepts); LPG schema `v1.1.0` (`12N/12R/6` indexes); **`5/5` disjointness conflicts proven** | Local Python + Protégé / HermiT |
| **Phase 2 — Multi-Spec Compiler & SHACL** | PASS | `4` specs → canonical IR (`15` entities, `59` props, `14` rels) → `5` artifacts + `2` reports; **`12` SHACL shapes** (`223` triples); `3/3` valid, **`12/12` isolated negatives (`IND-01`–`IND-12`)** | Local Python (`make phase2`) |
| **Phase 3 — ER, RDF-star, VKG & Security** | PASS | `er=6` resolved assets; `485` RDF triples; `4` RDF-star assertions; `54N/60R` live AuraDB sync; `shacl_conforms=True`; VKG/OBDA/RML (`pgvector=True`, `obda=True`, `rml_triples=65`); anonymizer (`PARTNER`: `27N/27R`, `leaks=0`; `PUBLIC`: `6N/4R`, `leaks=0`) | **Live Neo4j AuraDB** + **Live GraphDB Desktop** |
| **Phase 4 — Causal, Sync, Pipelines & Agents** | PASS | `FLT-005` (`2` chains): `0.700206` → `do(FLT-002=0)` `0.402814` (`-42.47%`) → joint `0.0`; SKOS `F1=1.0` vs EN baseline `0.2222`; BPMN sync `dry=7`, `pass1=7`, `pass2=0` (`audit_entries=2`); Kafka `ci_replay` `4/3`; MongoDB fixture `2` docs / `54` triples; Airflow DAG (`10` tasks); Authoring Agent `4/4` approved, negative rejected | Local Python (`make phase4`) |
| **Phase 5 — Analytics, Queries, GraphRAG & API** | PASS | NetworkX `54N/60E`, Louvain `7` comms (`mod=0.6637`), blast(`SUP-DE-01`)=`17N`; Qdrant `in_memory` GraphRAG `recall=1.0` vs `0.4167`; NL2Query `site_emissions` (`3` rows), injection blocked; **SPARQL `15/15`** (`min=2, max=8`); **Cypher `15/15` validated + `15/15` LIVE on Neo4j**; **Gremlin `10/10`**; MCP `5` tools (`redaction=True`) | **Live Neo4j AuraDB** + FastAPI + Screenshots |
| **Phase 6 — Packaging, IaC, ADRs & CI** | PASS\* | Java OWL API (`files=True`, Maven in CI), TS client `5/5`, Helm `static_ok`, Bicep `True`, Terraform `static_ok`, `6/6` ADRs (`H1–H10`), `6/6` CI stages, `LICENSE=True`, `Dockerfile=True`, Avro/JSON schemas + `dbt profiles.yml` | Local Python + GitHub Actions (`mermaid >= 4`) |
| **Automated Test Suites** | PASS | Python `pytest`: **`54 passed, 4 warnings`** (`4.79s`, `QDRANT_URL=`); TypeScript client: **`5/5 passed`** (`tsc --noEmit` + build + `node --test`) | Local CLI |

*\*`scripts/verify_phase6.py` enforces `README.md` containing `>= 4` Mermaid code fences; this `README.md` supplies `6` Mermaid diagrams.*

---

## Ontology Discipline & SHACL Guardrails

| Module | Triples | Classes | ObjProps | DataProps | Individuals / Schemes | Scope |
| :--- | ---: | ---: | ---: | ---: | :--- | :--- |
| `ontology/bfo_cco_iof_digital_twin.ttl` | `444` | `71` | `21` | `17` | `11` individuals | BFO 2020 + CCO + IOF Core + ISO 15926 / ISA-95 multi-site twin (`DE`/`CN`/`CZ`) & causal faults |
| `ontology/ssn_sosa_esg_energy.ttl` | `236` | `26` | `14` | `14` | `11` individuals | W3C SSN/SOSA, OWL-Time, QUDT, GHG Protocol (Scope 1/2/3), LCA, Copernicus hazards & RDF-star predicates |
| `ontology/maintenance_esg_taxonomy.skos.ttl` | `272` | `2` | `3` | `0` | `4` schemes / `34` concepts | Bilingual (`@en`/`@de`) taxonomy covering equipment, robotics/conveyors, faults, work orders & emissions |

`ontology/canonical_lpg_schema.yaml` tracks semver evolution (`1.0.0 → 1.1.0`) with deprecation markers, cross-checked against `12` node labels, `12` relationship types, and `6` indexes.

<details>
<summary><strong>Expand: 5 Proven OWL 2 DL Disjointness Conflicts &amp; 12 Isolated SHACL Fixtures</strong></summary>

**OWL 2 DL Negative Proofs (`tests/owl-negative/`):**
| Fixture | Disjointness Conflict Proven |
| :--- | :--- |
| `neg_01_continuant_as_occurrent.ttl` | `BFO_0000002 DISJOINT BFO_0000003` |
| `neg_02_sensor_as_facility.ttl` | `Facility DISJOINT Artifact` |
| `neg_03_fault_event_as_equipment.ttl` | `BFO_0000002 DISJOINT BFO_0000003` |
| `neg_04_role_as_quality.ttl` | `BFO_0000017 DISJOINT BFO_0000019` |
| `neg_05_scope1_as_scope2.ttl` | `Scope2EmissionRecord DISJOINT Scope1EmissionRecord` |

**SHACL Guardrails (`rules/industrial_guardrails.shacl.ttl` — `223` triples, `12` shapes):**
- **Valid fixtures (`3/3` `conforms=True`):** `val_01_digital_twin_asset_valid.ttl`, `val_02_esg_telemetry_qudt_valid.ttl`, `val_03_causal_fault_citation_valid.ttl`
- **Isolated negative fixtures (`12/12`):**
  1. `inv_01_ind01_bad_asset_id.ttl` → `[IND-01]`
  2. `inv_02_ind02_criticality_out_of_range.ttl` → `[IND-02]`
  3. `inv_03_ind03_mtbf_le_mttr.ttl` → `[IND-03]`
  4. `inv_04_ind04_missing_classification.ttl` → `[IND-04]`
  5. `inv_05_ind05_missing_freshness.ttl` → `[IND-05]`
  6. `inv_06_ind06_missing_component_part.ttl` → `[IND-06]`
  7. `inv_07_ind07_bad_qudt_unit.ttl` → `[IND-07]`
  8. `inv_08_ind08_incomplete_sosa_observation.ttl` → `[IND-08]`
  9. `inv_09_ind09_bad_ghg_emission.ttl` → `[IND-09]`
  10. `inv_10_ind10_bad_supplier_lei.ttl` → `[IND-10]`
  11. `inv_11_ind11_self_causing_fault.ttl` → `[IND-11]`
  12. `inv_12_ind12_incomplete_citation.ttl` → `[IND-12]`

</details>

---

## Causal Reliability & RDF-star Provenance

Causal edges are stored as first-class **RDF-star quoted triples** in named graph `.../graph/rdfstar` rather than brittle reified blank nodes.

**Verified live query executed in GraphDB Desktop (`industrial_kg`, `0.1s`):**

```sparql
PREFIX ind: [https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#](https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#)
PREFIX esg: [https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#](https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#)

SELECT ?src ?dst ?confidence ?mechanism ?doc
WHERE {
  GRAPH [https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/graph/rdfstar](https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/graph/rdfstar) {
    << ?src ind:directlyCauses ?dst >>
      esg:confidenceScore ?confidence ;
      esg:sourceSpan ?mechanism ;
      esg:citesDocument ?doc .
  }
}
ORDER BY DESC(?confidence)
```

| Source Fault | Target Fault | Confidence (`xsd:decimal`) | Physical Mechanism (`esg:sourceSpan`) | Citation (`esg:citesDocument`) |
| :--- | :--- | ---: | :--- | :--- |
| `ex:FLT_004` | `ex:FLT_005` | `0.89` | Repeated overcurrent trips engage emergency line interlock. | `ex:DOC_R310` |
| `ex:FLT_001` | `ex:FLT_002` | `0.86` | Cyclic radial load induces race fatigue and spalling. | `ex:DOC_P401` |
| `ex:FLT_002` | `ex:FLT_004` | `0.78` | Increased upstream resistance raises downstream conveyor drive load. | `ex:DOC_P401` |
| `ex:FLT_003` | `ex:FLT_004` | `0.62` | Thermal derating lowers drive current trip margin. | `ex:DOC_R310` |

**Counterfactual & Bilingual Extraction Benchmark (`reports/causal_mlops_benchmark.json`):**
- **Target `FLT-005` (`2` causal chains):** baseline `P = 0.700206` → `do(FLT-002 = 0)` yields **`0.402814` (`-42.47%` relative reduction)** → joint `do(FLT-002 = 0, FLT-003 = 0)` yields **`0.0`**.
- **Bilingual SKOS extractor vs naive English baseline (`corpus_size=12`):** SKOS achieves `TP=16, FP=0, FN=0` (**`precision=1.0, recall=1.0, F1=1.0`**) vs baseline `TP=2, FP=0` (**`F1=0.2222`**).
- Also records `mlops_latency_throughput` and an explicitly labeled `illustrative_cost_model_per_1k_requests`.

---

## Canonical Property Graph (`Neo4j AuraDB`)

Verified live (`MATCH (n) RETURN count(n)` = **`54`**; `MATCH ()-[r]->() RETURN count(r)` = **`60`**; non-default AuraDB database identifier redacted as `aura_redacted` inside committed reports):

| Node Label | Count | Relationship Type | Count |
| :--- | ---: | :--- | ---: |
| `Component` | `7` | `SUPPLIED_BY` | `7` |
| `Asset` | `6` | `HAS_PART` | `7` |
| `Sensor` | `6` | `BELONGS_TO_LINE` | `6` |
| `Observation` | `6` | `HAS_EMISSION` | `6` |
| `EmissionRecord` | `6` | `LOCATED_AT` | `6` |
| `FaultEvent` | `5` | `MONITORED_BY` | `6` |
| `Supplier` | `4` | `PRODUCED_OBSERVATION` | `6` |
| `FacilitySite` | `3` | `AFFECTS_ASSET` | `5` |
| `ProductionLine` | `3` | `DIRECTLY_CAUSES` | `4` |
| `GeoHazardZone` | `3` | `IN_HAZARD_ZONE` | `3` |
| `WorkOrder` | `3`\* | `MITIGATED_BY` | `2` |
| `CounterfactualIntervention` | `2` | `TRIGGERED_WORK_ORDER` | `2` |
| **Total Nodes** | **`54`** | **Total Relationships** | **`60`** |

*\*Because the graph has `2` weakly connected components (`reports/asset_er_esg_nx.json`), one standalone `WorkOrder` node has no incident relationship; edge-pattern queries (`MATCH (n)-[r]->(m) RETURN n, r, m`) therefore render `53` connected nodes and all `60` relationships.*

**Sample live AuraDB Cypher queries (screenshots 4 & 5 below):**

```cypher
// Causal Fault Tree, Counterfactuals & Maintenance Work Orders (9 nodes, 8 rels)
MATCH (f:FaultEvent)
OPTIONAL MATCH p1=(f)-[:DIRECTLY_CAUSES]->(:FaultEvent)
OPTIONAL MATCH p2=(f)-[:MITIGATED_BY]->(:CounterfactualIntervention)
OPTIONAL MATCH p3=(f)-[:TRIGGERED_WORK_ORDER]->(:WorkOrder)
RETURN f, p1, p2, p3;

// Multi-Site ESG Emissions & Copernicus Geo-Hazard Exposure (9 paths)
MATCH p=(s:FacilitySite)-[:HAS_EMISSION|IN_HAZARD_ZONE]->(x)
RETURN p;
```

---

## Multi-Spec Compiler, Idempotent Sync & Data Stack

<details>
<summary><strong>Expand: Multi-Spec Compiler Breakdown (4 Enterprise Spec Formats → 5 Artifacts)</strong></summary>

| Input Specification | File | Parsed Summary |
| :--- | :--- | :--- |
| **OData v4 `$metadata`** | `compiler/specs/sap_asset_odata_metadata.xml` | `5` entities |
| **OpenAPI 3.1** | `compiler/specs/erp_inventory_openapi.yaml` | `4` endpoints, `4` entities |
| **AsyncAPI 3.0** | `compiler/specs/scada_telemetry_asyncapi.yaml` | `3` channels, `2` entities |
| **ArchiMate / SysML XMI** | `compiler/specs/plant_archimate_sysml.xml` | `9` entities, `8` relationships |

**Canonical IR (`15` entities, `59` properties, `14` relationships) → Generated Outputs (`5` artifacts + `2` reports):**
`15` OWL classes · `9` SHACL NodeShapes · `79` JSON-LD terms · `10` Neo4j DDL lines · `15V / 14E` Gremlin schema map.

</details>

- **Idempotent BPMN ↔ Work-Item Sync (`sync_engine/`):** reconciles `safety_inspection_process.bpmn.xml` against `work_items_state.json` — `--dry-run` plans `7` actions (`creates=1, updates=1, deprecations=1, back_syncs=4, noops=2`); pass 1 executes `7` changes; pass 2 produces **`0` changes (`pass2_idempotent_clean=true`)** with `audit_history.jsonl` chain tracking (`2` entries).
- **Cross-Product ER & External Federation (`ingestion/`):** resolves `6` canonical asset entities across 3D CAD (`forte_3d_cad_source.json` → Delta Lake/Parquet), SCADA CSV, and ERP JSON; joins GLEIF supplier identifiers, Scope 1/2/3 LCA emissions, and Copernicus geo-hazard zones.
- **Streaming, NoSQL, OBDA & Orchestration (`pipelines/`, `ingestion/vkg_obda/`):**
  - **Kafka telemetry consumer:** validates Avro (`telemetry_event.avsc`) + JSON Schema (`telemetry_event.schema.json`) with SHACL quarantine (`ci_replay`: `4` accepted, `3` quarantined).
  - **MongoDB/NoSQL mapper:** maps `2` fixture documents → `54` RDF triples (`shacl_conforms=True`).
  - **VKG / OBDA / RML:** PostgreSQL `pgvector` schema (`postgres_schema.sql`), Ontop mappings (`industrial_vkg.obda`), and RML mappings (`rml_mapping.ttl`, `65` triples).
  - **Airflow & dbt:** DAG `industrial_energy_cco_lpg_fabric_daily` (`10` tasks) + dbt SQL models (`stg_assets_sensors.sql`, `mart_facility_esg_risk.sql`, `profiles.yml`).
- **Ontology Authoring Agent (`agents/`):** parses `4` technical manuals (`conveyor_robotics_r310_manual.md`, `pump_p401_manual.md`, `safety_esg_compliance_guide.md`, `turbine_t900_manual.md`), approves `4/4` valid PR diffs (`+8` classes, `+4` properties, `7` faults, `3` causal edges, `88` TBox / `102` ABox triples), and rejects a corrupted negative control.

---

## 4-Engine Query, Analytics & GraphRAG

| Capability | Verified Result | Notes |
| :--- | :--- | :--- |
| **SPARQL 1.1 (`queries/sparql/`)** | `15/15` passed | `q01`–`q15` (non-empty rows: `min=2`, `max=8`) |
| **Cypher / ISO GQL (`queries/cypher/`)** | `15/15` validated + **`15/15` LIVE** | Executed read-only against live Neo4j AuraDB |
| **TinkerPop Gremlin (`queries/gremlin/`)** | `10/10` validated | `g01`–`g10` read-only Neptune-compatible traversals |
| **NetworkX (`retrieval/graph_analytics_nx.py`)** | `54N / 60E`, `density=0.021` | `networkx-scipy` PageRank: `Supplier:SUP-DE-01` (`0.048519`), `Supplier:SUP-CN-01` (`0.040441`); Louvain: **`7` communities (`mod=0.6637`)**; blast radius(`SUP-DE-01`) = **`17` nodes** |
| **Hybrid Qdrant GraphRAG (`retrieval/maintenance_graphrag.py`)** | **`1.0` vs `0.4167` recall** | `qdrant_in_memory` over `3` curated synthetic multi-hop manuals (`12` required facts) + LPG graph |
| **Safe NL2Query (`retrieval/nl2query_industrial.py`)** | Injection blocked | Valid intent `site_emissions` → `3` rows; `DELETE WHERE { ?s ?p ?o }` rejected (`HTTP 400`) |

<details>
<summary><strong>Expand: Confirmed Gremlin Suite (`g01`–`g10`) &amp; Sample SPARQL/Cypher Coverage</strong></summary>

- **All `10` Gremlin Traversals (`queries/gremlin/`):** `g01_all_sites_and_energy.groovy`, `g02_critical_assets_by_site.groovy`, `g03_asset_component_supplier_lei.groovy`, `g04_sensors_latest_observations.groovy`, `g05_ghg_totals_by_site.groovy`, `g06_copernicus_geo_hazard_sites.groovy`, `g07_direct_causal_edges.groovy`, `g08_causal_chains_to_line_stoppage.groovy`, `g09_counterfactual_interventions.groovy`, `g10_supplier_blast_radius.groovy`
- **Aligned SPARQL 1.1 & Cypher/ISO GQL Competency Coverage (`q01`–`q15`):** sites & energy, critical assets, asset-component-supplier LEI chains, sensors & QUDT readings, GHG totals by site & scope, Copernicus geo-hazard exposure, direct causal edges, transitive causal ancestors to `FLT-005`, counterfactual interventions, work-order/fault links, high-confidence citations/emissions, and additional domain parity checks (`15/15` each).

</details>

---

## Tiered Security, RBAC & API Surface

### Zero-Leak Anonymization Audit (`security/partner_anonymizer.py`, `reports/partner_security_audit.json`)

| Export Tier | Exposed Nodes | Exposed Rels | Redacted Nodes | Redacted Rels | Audit Leaks |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **`INTERNAL`** | `54` | `60` | `0` | `0` | — |
| **`PARTNER`** | `27` | `27` | `27` | `33` | **`0`** |
| **`PUBLIC`** | `6` | `4` | `48` | `56` | **`0`** |

### FastAPI Service (`v1.1.0` / `OAS 3.1`), JWT RBAC & MCP

| Group | Method & Path | Access | Responsibility |
| :--- | :--- | :--- | :--- |
| **Platform** | `GET /health` | Public | Liveness probe & canonical graph counts |
| **Platform** | `GET /metrics` | Public | Prometheus exposition (`http_requests_total`, latency histograms, `kg_nodes`, `kg_relationships`) |
| **A2A** | `GET /.well-known/agent.json` | Public | Agent-to-Agent discovery metadata |
| **Digital Twin** | `GET /v1/asset-lineage` | JWT RBAC | Facility / line / asset / component / supplier lineage |
| **C-RME Reasoning** | `POST /v1/causal-diagnose` | JWT RBAC | Root-cause chain tracing & counterfactual scoring |
| **C-RME Reasoning** | `POST /v1/maintenance-plan` | JWT RBAC | Prioritized maintenance intervention plan |
| **Compiler** | `POST /v1/schema-compile` | JWT RBAC | Multi-spec schema compilation trigger |
| **Security & Governance** | `POST /v1/partner-export` | JWT RBAC | Zero-leak `PARTNER` / `PUBLIC` export |
| **Retrieval** | `POST /v1/nl2query` | JWT RBAC | Schema-grounded read-only query translation |
| **Retrieval** | `POST /v1/graphrag` | JWT RBAC | Hybrid vector + graph retrieval over Qdrant & KG |

JWT RBAC enforces `Viewer`, `Engineer`, `Auditor`, and `Admin` roles. The MCP server (`service/mcp_server.py`) exposes `5` redacted tools (`redaction=True`), paired with the typed TypeScript client (`clients/ts-mcp-client/` — `industrial-kg-ts-mcp-client@1.1.0`, `5/5` tests passing via `node --test`).

---

## Visual Evidence

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>1. Protégé + HermiT Inferred Hierarchy</strong><br/>
      <code>Inferred</code> / <code>Reasoner active</code> / <code>Show Inferences</code> with zero unsatisfiable <code>owl:Nothing</code> classes; shows <code>Industrial Facility Site (DE/CN/CZ)</code> and <code>Disjoint With: 'SCADA / IIoT Sensor Device'</code>.<br/><br/>
      <img src="docs/images/01_protege_ontology_hierarchy.png" alt="Protégé Ontology Hierarchy" width="100%"/>
    </td>
    <td width="50%" valign="top">
      <strong>2. GraphDB Desktop — RDF-star Provenance</strong><br/>
      Repository <code>industrial_kg</code> (<code>0.1s</code>), returning all <code>4/4</code> quoted causal triples with <code>confidenceScore</code>, <code>sourceSpan</code>, and <code>citesDocument</code>.<br/><br/>
      <img src="docs/images/02_graphdb_sparql_rdfstar.png" alt="GraphDB RDF-star SPARQL Query" width="100%"/>
    </td>
  </tr>
  <tr>
    <td colspan="2" valign="top">
      <strong>3. Neo4j AuraDB — Full Digital Twin Property Graph</strong><br/>
      Live AuraDB Studio rendering of <code>MATCH (n)-[r]-&gt;(m) RETURN n, r, m</code> showing all <code>12</code> node labels and all <code>60</code> directed relationships (<code>53</code> connected nodes rendered; <code>54</code> total nodes in the store).<br/><br/>
      <img src="docs/images/03_neo4j_aura_digital_twin.png" alt="Neo4j AuraDB Full Digital Twin" width="100%"/>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>4. Neo4j AuraDB — Causal Fault Tree</strong><br/>
      <code>9</code> nodes (<code>5</code> <code>FaultEvent</code>, <code>2</code> <code>CounterfactualIntervention</code>, <code>2</code> <code>WorkOrder</code>) &amp; <code>8</code> relationships tracing <code>P-401</code> and <code>R-310</code> into unplanned stoppage.<br/><br/>
      <img src="docs/images/04_neo4j_aura_causal_fault_tree.png" alt="Neo4j AuraDB Causal Fault Tree" width="100%"/>
    </td>
    <td width="50%" valign="top">
      <strong>5. Neo4j AuraDB — ESG &amp; Geo-Hazard Zones</strong><br/>
      <code>Munich</code>, <code>Suzhou</code> &amp; <code>Brno</code> sites linked to <code>LOW</code>/<code>MEDIUM</code>/<code>HIGH</code> hazard zones and emissions; inspector shows <code>EM-CN-S2-2026Q4</code> (<code>Scope2</code>, <code>890.75 tCO2e</code>, confidence <code>0.92</code>).<br/><br/>
      <img src="docs/images/05_neo4j_aura_esg_hazards.png" alt="Neo4j AuraDB ESG and Hazard Zones" width="100%"/>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>6a. Prometheus <code>/metrics</code> — HTTP Counters &amp; Latency</strong><br/>
      Captures <code>industrial_fabric_http_requests_total</code> (<code>/health</code>, <code>/.well-known/agent.json</code>) and histogram buckets.<br/><br/>
      <img src="docs/images/06_prometheus_metrics_1.png" alt="Prometheus Metrics Frame 1" width="100%"/>
    </td>
    <td width="50%" valign="top">
      <strong>6b. Prometheus <code>/metrics</code> — Domain Gauges</strong><br/>
      Captures <code>industrial_fabric_causal_diagnoses_total</code>, <code>partner_exports_total</code>, <code>kg_nodes 54.0</code> &amp; <code>kg_relationships 60.0</code>.<br/><br/>
      <img src="docs/images/06_prometheus_metrics_2.jpg.png" alt="Prometheus Metrics Frame 2" width="100%"/>
    </td>
  </tr>
  <tr>
    <td colspan="2" valign="top">
      <strong>7. FastAPI Interactive OpenAPI (<code>v1.1.0</code> / <code>OAS 3.1</code>)</strong><br/>
      Swagger UI confirming JWT <code>Authorize</code>, observability routes, A2A discovery, and protected <code>/v1/*</code> routes including expanded <code>Compiler</code> → <code>POST /v1/schema-compile</code>.<br/><br/>
      <img src="docs/images/07_fastapi_swagger_docs.png" alt="FastAPI Swagger Docs" width="100%"/>
    </td>
  </tr>
</table>

---

## Architecture Decision Records (ADRs)

| ADR | Decision Summary |
| :--- | :--- |
| [`ADR-01`](adrs/ADR-01-upper-ontology-bfo-cco-iof-owl2dl.md) | Upper Ontology Alignment: BFO 2020 + CCO + IOF Core + OWL 2 DL |
| [`ADR-02`](adrs/ADR-02-dual-store-rdfstar-lpg-and-neptune-gremlin.md) | Dual-Store RDF-star / LPG Architecture & Neptune Gremlin Compatibility |
| [`ADR-03`](adrs/ADR-03-multi-spec-compiler-and-shacl-guardrails.md) | Multi-Spec Compiler & 12-Rule SHACL Guardrails |
| [`ADR-04`](adrs/ADR-04-causal-fault-reasoning-and-idempotent-bpmn-sync.md) | Causal Fault Reasoning (`do`-Calculus) & Idempotent BPMN Sync |
| [`ADR-05`](adrs/ADR-05-tiered-security-anonymization-jwt-rbac-and-mcp.md) | Tiered Anonymization, JWT RBAC & Redacted MCP Surface |
| [`ADR-06`](adrs/ADR-06-hypothesis-driven-gonogo-kpis-and-multi-cloud-ops.md) | Hypothesis-Driven Go/No-Go KPI Gate (`H1–H10`) & Multi-Cloud Operations |

---

## Repository Structure

```text
industrial-energy-cco-lpg-fabric/
├── ontology/            # BFO 2020 + CCO + IOF Core, SSN/SOSA/QUDT/ESG, SKOS (@en/@de), LPG schema v1.1.0, catalogs
├── reasoning/           # Causal fault engine (do-calculus + PROV-O) & MLOps benchmark
├── compiler/            # OData v4, OpenAPI 3.1, AsyncAPI 3.0 & ArchiMate/SysML XMI -> 5 artifacts + 2 reports
├── sync_engine/         # Idempotent BPMN/ARIS <-> work-item sync + append-only audit_history.jsonl
├── pipelines/           # Airflow DAG (10 tasks), Kafka Avro/JSON consumer, MongoDB mapper, dbt SQL models
├── agents/              # 4 raw technical manuals + ontology authoring agent & evaluator
├── ingestion/           # Cross-product ER (Delta/SCADA/ERP), GLEIF/LCA/Copernicus federation, VKG/OBDA/RML
├── security/            # PUBLIC / INTERNAL / PARTNER / CLASSIFIED tiered anonymizer
├── rules/               # 12 SHACL guardrails (IND-01..IND-12)
├── stores/              # Neo4j AuraDB / LPG + n10s loader & Apache Jena Fuseki RDF-star loader
├── retrieval/           # Hybrid Qdrant GraphRAG, NetworkX analytics (Louvain/blast), safe NL2Query
├── service/             # FastAPI v1.1.0, JWT RBAC, Prometheus/OTel/OpenLineage, A2A card, MCP server (5 tools)
├── clients/             # Typed TypeScript MCP & Graph client (tsc --noEmit + build + node --test)
├── tools/               # Java Maven OWL API CLI validator
├── deploy/              # Kubernetes Helm chart, Azure Bicep & Terraform (main/variables/outputs)
├── queries/             # 15 SPARQL 1.1 · 15 Cypher/ISO GQL · 10 Apache TinkerPop Gremlin
├── docs/images/         # 8 verified screenshots (Protégé, GraphDB, AuraDB, Prometheus, Swagger)
├── tests/               # 54 pytest tests (OWL neg, SHACL neg, compiler, causal, sync, pipelines, API/MCP)
├── reports/             # Automated phase reports & reasoning_summary.{json,md}
├── adrs/                # ADR-01..ADR-06 (incl. H1–H10 Go/No-Go KPI gate)
└── .github/workflows/   # 6-stage OntoOps CI pipeline (ci.yml)
```

---

## Quickstart & Reproducibility

### 1. Clone & Configure Local Mode (No Docker / Cloud Account Required)

```bash
git clone [https://github.com/neurozeljko-kg/industrial-energy-cco-lpg-fabric.git](https://github.com/neurozeljko-kg/industrial-energy-cco-lpg-fabric.git)
cd industrial-energy-cco-lpg-fabric

cp .env.example .env
# IMPORTANT for local runs without Docker Compose:
# Leave FUSEKI_URL= and QDRANT_URL= EMPTY so Fuseki uses offline_dry_run and Qdrant uses :memory:.
# Populate NEO4J_URI / NEO4J_USERNAME / NEO4J_PASSWORD / NEO4J_DATABASE only when connecting to live Neo4j/AuraDB.
# Never commit .env.
```

### 2. Run All Verification Gates

```bash
make phase1   # OWL 2 DL, SKOS & 5/5 negative disjointness proofs
make phase2   # Multi-Spec Compiler & 12/12 SHACL guardrails
make phase3   # ER, RDF-star, VKG/RML, zero-leak audit & Neo4j loader
make phase4   # Causal do-calculus, BPMN sync, Kafka, MongoDB, Airflow/dbt & Authoring Agent
make phase5   # NetworkX, GraphRAG, NL2Query, SPARQL/Cypher/Gremlin, FastAPI & MCP
make phase6   # Java/TS/IaC/ADR/CI/README Mermaid gate & reasoning_summary.{json,md}
make test     # 54 pytest tests (requires QDRANT_URL= empty unless Qdrant container is running)
(cd clients/ts-mcp-client && npm ci && npm run typecheck && npm test)
```

### 3. Live API Service & Optional Full Container Stack

```bash
make serve                # Local FastAPI: /docs, /metrics, /health, /.well-known/agent.json
docker compose up --build # Starts api, fuseki, neo4j, postgres (OBDA/pgvector) & qdrant
```

---

## Verification Boundaries & Trade-Offs

- **RDF-star stores (local vs CI):** Interactive RDF-star queries were executed in **GraphDB Desktop** locally (no Docker Desktop footprint); **Apache Jena Fuseki** runs in `offline_dry_run` locally and is wired as `secoresearch/fuseki:latest` inside `.github/workflows/ci.yml` (`stage5-live-neo4j-fuseki`) and `docker-compose.yml`.
- **In-memory / shim / fixture modes locally:** Local verification uses `qdrant_in_memory` (`QDRANT_URL=`), Kafka `ci_replay`, MongoDB `offline_json_fixture`, and Airflow `shim-verification`. If `.env.example` defines `QDRANT_URL=http://localhost:6333`, clear it locally unless the Qdrant container is running.
- **Synthetic GraphRAG & cost estimates:** GraphRAG recall (`1.0` vs `0.4167`) is measured over `3` curated synthetic multi-hop manuals (`12` facts) + the LPG graph; `illustrative_cost_model_per_1k_requests` represents modeled estimates rather than billed production spend.
- **CI-delegated toolchains:** `terraform`, `helm`, `riot`, `robot`, and `mvn` (`setup-java` for `tools/owlapi-validator/`) are validated inside GitHub Actions rather than on the local workstation.
- **Report snapshot & minor notes:** `reports/reasoning_summary.json` records `phase6: PASS` only when `README.md` (`>= 4` Mermaid blocks) is present during `make phase6` (as in GitHub clones and CI). Minor local notes: `deltalake` emits a `DeprecationWarning` for `to_pyarrow_table()` without `engine="datafusion"`; `data/delta/` generated snapshots are excluded via `.gitignore`; `industrial_fabric_causal_diagnoses_total` displays `0.0` in Prometheus because `/v1/causal-diagnose` was not invoked from the browser prior to capture; one standalone `WorkOrder` node accounts for `53` connected nodes vs `54` total nodes.

---

## License

Licensed under the terms of the repository [`LICENSE`](LICENSE) file.
