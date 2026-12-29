# Hydraulic Feed Pump P-401 Reliability Manual v3.2

- DOC_ID: DOC-P401
- ASSET_ID: AST-DE-401
- SITE_CODE: SITE-DE-01
- DATA_CLASSIFICATION: INTERNAL

## Scope & Operating Envelope
Pump P-401 operates on Munich Precision Hydraulic Line A (`AST-DE-401`) with nominal suction pressure above 1.8 bar and ISO 10816 tri-axial vibration RMS ceiling of 7.1 mm/s. Sustained operation below minimum net positive suction head induces cavitation bubbles that erode the impeller and accelerate SKF-6205 bearing race wear.

## Proposed Ontology Extensions
- CLASS | CavitationEvent | ind:FaultEvent | Pump Cavitation Event | Imploding vapor bubbles causing impeller pitting and pressure shockwaves.
- CLASS | CavitationRiskIndex | cco:MeasurementInformationContentEntity | Cavitation Risk Index | Normalized dimensionless margin indicator for suction-side cavitation risk.
- PROP | cavitationMarginBar | ind:PumpAsset | xsd:decimal | Suction pressure margin above vapor pressure expressed in bar.

## Extracted Fault Modes & Causal Triggers
- FAULT | FLT-AG-P401-01 | CavitationEvent | 0.82 | HIGH | 0.94 | Suction pressure drop below 1.2 bar triggers hydraulic cavitation near impeller inlet.
- FAULT | FLT-AG-P401-02 | BearingWearEvent | 0.86 | HIGH | 0.91 | Sustained cavitation shockwaves accelerate radial fatigue on SKF-6205 bearing race.
- CAUSAL | FLT-AG-P401-01 | FLT-AG-P401-02 | 0.81 | Impeller vapor-collapse shockwaves propagate cyclic axial loads into rolling bearing.

## Maintenance & ESG Notes
- RULE | PUMP-NPSH-01 | Trigger preventive suction strainer inspection when margin drops below 0.5 bar. | 0.5 | bar