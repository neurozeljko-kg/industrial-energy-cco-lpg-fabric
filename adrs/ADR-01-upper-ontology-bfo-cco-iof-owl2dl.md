# ADR-01: Upper Ontology Spine (BFO 2020 + CCO + IOF Core) & OWL 2 DL Discipline

- **Status:** Accepted
- **Date:** 2026-12-29
- **Deciders:** Knowledge Engineering & Enterprise Architecture

## Context
Multi-site manufacturing operations combine physical assets (pumps, turbines, conveyors, robotics cells, DIN-rail PSUs), time-indexed fault events, sensor telemetry, reliability metrics, BOMs, GHG Scope 1/2/3 records, and Copernicus geo-hazard zones. Ad-hoc schemas typically conflate physical objects with events (e.g., classifying a fault event as equipment or a sensor as a facility), collapse distinct source records via premature `owl:sameAs`, or silently break OWL 2 DL decidability by combining transitive and simple-only property axioms.

## Decision
1. Anchor all domain classes to an offline MIREOT spine combining **BFO 2020** (ISO/IEC 21838-2), **Common Core Ontologies (CCO)**, **IOF Core**, **DnS (Description and Situation)**, **W3C SSN/SOSA**, **OWL-Time**, **QUDT**, and **PROV-O**.
2. Maintain strict **OWL 2 DL** property hygiene: `ind:causes` is `owl:TransitiveProperty`, while `ind:directlyCauses` is a separate non-transitive sub-property carrying `owl:IrreflexiveProperty` and `owl:AsymmetricProperty`.
3. Provide explicit `owl:AnnotationProperty` declarations (`dcterms:*`, `skos:*`) and local OASIS XML catalogs (`ontology/catalog-v001.xml` and `tests/owl-negative/catalog-v001.xml`) so Protégé, ROBOT, and Java OWL API resolve all imports offline.
4. Keep **bilingual SKOS** labels (`@en`/`@de`) in `ontology/maintenance_esg_taxonomy.skos.ttl` (4 concept schemes, 34 concepts) for cross-border European fault-mode extraction and search normalization.
5. Resolve cross-product asset identities (ERP, Forte 3D CAD, Sequence SCADA) using deterministic + token-Jaccard matching with explicit survivorship (`ERP > CAD > SCADA`) into canonical IDs (`AST-XX-NNN`), avoiding global `owl:sameAs` collapse.

## Alternatives Considered
- **Flat custom JSON schema without upper ontology:** Faster initial setup, but lacks formal disjointness axioms, cross-domain interoperability, and automated unsatisfiability checking.
- **Unrestricted OWL 2 Full:** Permits mixing transitive and functional/irreflexive axioms on the same property, but breaks decidability for HermiT and standard OWL 2 DL tooling.
- **Blind `owl:sameAs` linking across ERP/CAD/SCADA:** Risks propagating mismatched properties and corrupting lineage audits when source timestamps or lifecycles diverge.

## Consequences
- **Positive:** Verified offline parse and OWL 2 DL static property hygiene across `bfo_cco_iof_digital_twin.ttl` (444 triples, 71 classes, 21 object properties, 17 data properties), `ssn_sosa_esg_energy.ttl` (236 triples, 26 classes), and `maintenance_esg_taxonomy.skos.ttl` (272 triples). All 5/5 negative disjointness proofs (`neg_01`–`neg_05`) trigger expected conflicts (`BFO_0000002/003`, `FacilitySite/SensorDevice`, `BFO_0000017/019`, `Scope1/Scope2`).
- **Trade-off:** Higher upfront modeling discipline and explicit vocabulary declarations compared to schemaless ingestion.