# Multi-Spec Compiler Synthesis Report

- **Status:** `PASS`
- **Canonical entities:** `15` (59 properties, 14 relationships)
- **Cross-spec merged entities:** `CausalFaultEvent, ComponentPart, EquipmentAsset, MaintenanceOrder`

## Parsed Input Specifications
| Spec Type | File | Summary |
| :--- | :--- | :--- |
| OData v4 | `sap_asset_odata_metadata.xml` | 5 entities |
| OpenAPI 3.1 | `erp_inventory_openapi.yaml` | 4 endpoints, 4 schemas |
| AsyncAPI 3.0 | `scada_telemetry_asyncapi.yaml` | 3 channels, 2 schemas |
| ArchiMate/SysML | `plant_archimate_sysml.xml` | 9 elements, 8 relationships |

## Synthesized Outputs
| Artifact | Count |
| :--- | :---: |
| `compiler/generated/synthesized_ontology.ttl` | 304 triples |
| `compiler/generated/synthesized_context.jsonld` | 79 terms |
| `compiler/generated/synthesized_shapes.shacl.ttl` | 9 NodeShapes |
| `compiler/generated/neo4j_lpg_n10s_ddl.cypher` | 10 DDL statements |
| `compiler/generated/gremlin_schema_map.json` | 29 vertices + edges |
