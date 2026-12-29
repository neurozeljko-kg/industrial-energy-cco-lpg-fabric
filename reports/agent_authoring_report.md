# Ontology Authoring Agent Evaluation Report

- **Status:** `PASS`
- **Valid manuals approved:** `4/4`
- **Corrupted negative PR rejected:** `True`
- **Total diff synthesized:** `8` classes, `4` properties, `7` fault events, `3` causal edges (`88` TBox + `102` ABox triples)

| Manual | Asset | Decision | Classes | Props | Faults | Causal Edges | SHACL | Disjoint | CQs |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `conveyor_robotics_r310_manual.md` | `AST-CN-310` | `APPROVE_PR` | 2 | 1 | 2 | 1 | True | True | True |
| `pump_p401_manual.md` | `AST-DE-401` | `APPROVE_PR` | 2 | 1 | 2 | 1 | True | True | True |
| `safety_esg_compliance_guide.md` | `AST-CN-311` | `APPROVE_PR` | 2 | 1 | 1 | 0 | True | True | True |
| `turbine_t900_manual.md` | `AST-CZ-900` | `APPROVE_PR` | 2 | 1 | 2 | 1 | True | True | True |
| *Negative control (`corrupted_negative_manual.md`)* | `AST-DE-401` | `REJECT_PR` | 3 | 1 | 3 | 2 | False | False | False |
