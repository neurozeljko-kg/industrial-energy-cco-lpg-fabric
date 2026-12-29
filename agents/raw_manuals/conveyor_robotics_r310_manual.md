# Conveyor Robotics Cell R-310 Service Manual v2.4

- DOC_ID: DOC-R310
- ASSET_ID: AST-CN-310
- SITE_CODE: SITE-CN-01
- DATA_CLASSIFICATION: PARTNER

## Scope & Operating Envelope
Conveyor Robotics Cell R-310 (`AST-CN-310`) serves Suzhou Fulfillment Line R1. Lubrication viscosity breakdown above 80 degC reduces servo torque headroom and frequently precedes drive overcurrent interlocks.

## Proposed Ontology Extensions
- CLASS | LubricationDegradationEvent | ind:FaultEvent | Lubrication Degradation Event | Thermal or oxidation-induced viscosity loss inside actuator gearbox lubrication.
- CLASS | ServoTorqueDeratingEvent | ind:FaultEvent | Servo Torque Derating Event | Automatic firmware reduction of maximum permissible servo actuator torque.
- PROP | servoTorqueLimitNm | ind:ConveyorSystem | xsd:decimal | Active maximum torque ceiling for conveyor servo drive expressed in Nm.

## Extracted Fault Modes & Causal Triggers
- FAULT | FLT-AG-R310-01 | LubricationDegradationEvent | 0.78 | MEDIUM | 0.89 | Grease viscosity drops sharply during prolonged bearing housing temperatures over 80 degC.
- FAULT | FLT-AG-R310-02 | ServoTorqueDeratingEvent | 0.74 | HIGH | 0.90 | Controller reduces servo torque limit by 18 percent to prevent winding burnout.
- CAUSAL | FLT-AG-R310-01 | FLT-AG-R310-02 | 0.76 | Increased gearbox friction raises continuous current and invokes thermal torque derating.

## Maintenance & ESG Notes
- RULE | ROB-LUBE-01 | Schedule synthetic grease flush after 40 cumulative hours above 80 degC. | 80.0 | degC