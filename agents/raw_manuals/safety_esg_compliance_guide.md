# 2026 Q4 GHG Protocol, Lockout-Tagout & ESG Compliance Guide

- DOC_ID: DOC-ESG-2026
- ASSET_ID: AST-CN-311
- SITE_CODE: SITE-CN-01
- DATA_CLASSIFICATION: PUBLIC

## Scope & Operating Envelope
Defines mandatory Lockout-Tagout (LOTO) execution acts prior to electrical maintenance, safety interlock stops, and site-level carbon intensity thresholds aligned with GHG Protocol Scope 1/2/3 verification.

## Proposed Ontology Extensions
- CLASS | LockoutTagoutAct | ind:SafetyInspectionProcess | Lockout-Tagout Safety Act | Formal energy-isolation procedure performed before servicing energized assets.
- CLASS | CarbonIntensityThreshold | cco:DirectiveInformationContentEntity | Carbon Intensity Threshold | Policy ceiling specifying maximum permitted tCO2e per MWh of energy used.
- PROP | maxCo2ePerMwh | esg:CarbonIntensityThreshold | xsd:decimal | Maximum allowed emissions intensity in tonnes CO2e per MWh.

## Extracted Fault Modes & Causal Triggers
- FAULT | FLT-AG-ESG-01 | LineStoppageEvent | 0.64 | MEDIUM | 0.88 | Automated ESG safety gate pauses shift restart if energy-isolation interlock remains open.

## Maintenance & ESG Notes
- RULE | ESG-INTENSITY-01 | Escalate site energy review when carbon intensity exceeds 0.75 tCO2e/MWh. | 0.75 | tCO2e/MWh