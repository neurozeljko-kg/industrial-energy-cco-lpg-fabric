# Asset ER, ESG Rollup & NetworkX Graph Analytics Report

- **Status:** `PASS`
- **Graph:** `54` nodes, `60` directed edges (density `0.021`, `2` weakly connected component(s))
- **Community Detection:** Louvain `7` communities (modularity `0.6637`) / Greedy `8` (modularity `0.6629`)

## Asset ER & ESG Summary
- **Resolved Assets (ERP + CAD Delta + SCADA):** `6` (`Delta v10`, recall `1.0`)
- **Total GHG Emissions (2026-Q4):** `3697.95 tCO2e` ({'Scope1': 731.2, 'Scope2': 1232.85, 'Scope3': 1733.9})
- **Total Site Energy:** `6260.75 MWh` across `3` geo-hazard-tagged sites

## Blast-Radius Analysis
- **Supplier outage `SUP-DE-01`:** impacts `17` nodes → assets `['AST-CN-310', 'AST-CZ-901', 'AST-DE-401', 'AST-DE-402']`, faults `['FLT-001', 'FLT-002', 'FLT-003', 'FLT-004', 'FLT-005']`
- **Root fault `FLT-001`:** impacts `10` nodes → faults `['FLT-002', 'FLT-003', 'FLT-004', 'FLT-005']`, work orders `['WO-1001', 'WO-1002']`

## Top Betweenness Centrality Nodes
| Node | Label | Betweenness |
| :--- | :--- | :---: |
| `AST-DE-401` | `Asset` | `0.593251` |
| `FLT-002` | `FaultEvent` | `0.500726` |
| `FLT-004` | `FaultEvent` | `0.44521` |
| `SUP-DE-01` | `Supplier` | `0.394291` |
| `AST-CN-310` | `Asset` | `0.393324` |
| `CMP-BRG-901` | `Component` | `0.367925` |
