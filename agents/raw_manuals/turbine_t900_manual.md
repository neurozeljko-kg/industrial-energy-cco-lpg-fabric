# Gas Energy Turbine T-900 Safety & Overhaul Guide v4.0

- DOC_ID: DOC-T900
- ASSET_ID: AST-CZ-900
- SITE_CODE: SITE-CZ-01
- DATA_CLASSIFICATION: CLASSIFIED

## Scope & Operating Envelope
Gas Turbine T-900 (`AST-CZ-900`) runs on Brno Energy Generation Line E1 in the Protect lifecycle phase. Blade harmonic monitoring and scheduled non-destructive ultrasonic inspection are mandatory under plant safety rules.

## Proposed Ontology Extensions
- CLASS | BladeFatigueCrackEvent | ind:FaultEvent | Blade Fatigue Crack Event | Micro-crack initiation along high-cycle turbine airfoil root sections.
- CLASS | NonDestructiveInspectionAct | ind:SafetyInspectionProcess | Non-Destructive Inspection Act | Ultrasonic or eddy-current compliance inspection executed without disassembly.
- PROP | bladeHarmonicRatio | ind:TurbineAsset | xsd:decimal | Measured third-harmonic amplitude relative to fundamental shaft frequency.

## Extracted Fault Modes & Causal Triggers
- FAULT | FLT-AG-T900-01 | VibrationSpikeEvent | 0.68 | HIGH | 0.92 | Elevated third-harmonic shaft vibration indicates asymmetric rotor blade stiffness.
- FAULT | FLT-AG-T900-02 | BladeFatigueCrackEvent | 0.71 | CRITICAL | 0.95 | Cyclic resonance stresses initiate root micro-cracks requiring immediate NDT audit.
- CAUSAL | FLT-AG-T900-01 | FLT-AG-T900-02 | 0.79 | Persistent resonant bending accelerates crack propagation along airfoil root fillet.

## Maintenance & ESG Notes
- RULE | TURB-NDT-01 | Halt turbine ramp-up and initiate ultrasonic NDT if harmonic ratio exceeds 0.12. | 0.12 | ratio