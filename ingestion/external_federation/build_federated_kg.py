"""Builds canonical OWL 2 DL instance graph, true RDF-star (.ttls) export for Fuseki,
and Neo4j AuraDB / Neo4j 5 LPG payload, then validates against SHACL guardrails.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from pyshacl import validate
from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef, XSD

from ingestion.cross_product_er.asset_er_pipeline import run_asset_er

ROOT = Path(__file__).resolve().parent.parent.parent
FED_PATH = Path(__file__).resolve().parent / "federation_sources.json"
SHAPES_PATH = ROOT / "rules" / "industrial_guardrails.shacl.ttl"
GRAPHS_DIR = ROOT / "data" / "graphs"

IND = Namespace("https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#")
ESG = Namespace("https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#")
IOF = Namespace("https://spec.industrialontologies.org/ontology/core/Core/")
SOSA = Namespace("http://www.w3.org/ns/sosa/")
QUDT = Namespace("http://qudt.org/schema/qudt/")
UNIT = Namespace("http://qudt.org/vocab/unit/")
PROV = Namespace("http://www.w3.org/ns/prov#")
EX = Namespace("https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/data#")

CLASS_IND_MAP = {
    "PUBLIC": IND.PublicClass,
    "INTERNAL": IND.InternalClass,
    "PARTNER": IND.PartnerClass,
    "CLASSIFIED": IND.ClassifiedClass,
}
PHASE_MAP = {
    "Design": IND.DesignPhase,
    "Build": IND.BuildPhase,
    "Operate": IND.OperatePhase,
    "Protect": IND.ProtectPhase,
}
CRIT_MAP = {
    "Critical": IND.CriticalBand,
    "High": IND.HighBand,
    "Standard": IND.StandardBand,
}
UNIT_MAP = {
    "mm/s": UNIT["MilliM-PER-SEC"],
    "degC": UNIT["DEG_C"],
    "A": UNIT["A"],
    "kWh": UNIT["KiloW-HR"],
    "kgCO2e": UNIT["KiloGM-CO2E"],
    "tCO2e": UNIT["TONNE-CO2E"],
}


def _uri_id(raw: str) -> str:
    return raw.replace("-", "_")


def _dec(val: float | str) -> Literal:
    return Literal(Decimal(str(val)), datatype=XSD.decimal)


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_all(validate_shacl: bool = True) -> Dict[str, Any]:
    er = run_asset_er()
    fed = json.loads(FED_PATH.read_text(encoding="utf-8"))
    fresh_ts = _now_iso()

    g = Graph()
    g.bind("ind", IND)
    g.bind("esg", ESG)
    g.bind("iof", IOF)
    g.bind("sosa", SOSA)
    g.bind("qudt", QUDT)
    g.bind("unit", UNIT)
    g.bind("prov", PROV)
    g.bind("ex", EX)
    g.bind("rdfs", RDFS)

    lpg_nodes: List[Dict[str, Any]] = []
    lpg_rels: List[Dict[str, Any]] = []

    # 1. Source Documents
    for doc in fed["source_documents"]:
        duri = EX[_uri_id(doc["doc_id"])]
        g.add((duri, RDF.type, ESG.SourceDocument))
        g.add((duri, RDFS.label, Literal(doc["label"], lang="en")))

    # 2. Sites, Lines, Geo-Hazard Zones & Energy Records
    for site in fed["sites"]:
        suri = EX[_uri_id(site["site_code"])]
        luri = EX[_uri_id(site["line_id"])]
        hz = site["hazard_zone"]
        hzuri = EX[_uri_id(hz["zone_id"])]
        enuri = EX[f"EN_{_uri_id(site['site_code'])}_2026Q4"]

        g.add((suri, RDF.type, IND.FacilitySite))
        g.add((suri, RDFS.label, Literal(site["label"], lang="en")))
        g.add((suri, IND.siteCode, Literal(site["site_code"])))
        g.add((suri, IND.countryIso, Literal(site["country_iso"])))
        g.add((suri, IND.hasDataClassification, CLASS_IND_MAP[site["data_classification"]]))
        g.add((suri, IND.freshnessTimestamp, Literal(fresh_ts, datatype=XSD.dateTime)))
        g.add((suri, ESG.inGeoHazardZone, hzuri))
        g.add((suri, ESG.hasEnergyRecord, enuri))

        g.add((luri, RDF.type, IND.ProductionLine))
        g.add((luri, RDFS.label, Literal(site["line_label"], lang="en")))
        g.add((luri, IND.hasDataClassification, CLASS_IND_MAP[site["data_classification"]]))

        g.add((hzuri, RDF.type, ESG[hz["hazard_class"]]))
        g.add((hzuri, RDF.type, ESG.GeoHazardZone))
        g.add((hzuri, ESG.hazardRiskLevel, Literal(hz["hazard_risk_level"])))
        g.add((hzuri, RDFS.comment, Literal(hz["source_system"], lang="en")))

        g.add((enuri, RDF.type, ESG.EnergyConsumptionRecord))
        g.add((enuri, ESG.energyMwh, _dec(site["energy_mwh"])))

        lpg_nodes.append(
            {
                "label": "FacilitySite",
                "pk_key": "siteCode",
                "pk_val": site["site_code"],
                "props": {
                    "siteCode": site["site_code"],
                    "label": site["label"],
                    "countryIso": site["country_iso"],
                    "dataClassification": site["data_classification"],
                    "freshnessTimestamp": fresh_ts,
                    "energyMwh": float(site["energy_mwh"]),
                },
            }
        )
        lpg_nodes.append(
            {
                "label": "ProductionLine",
                "pk_key": "lineId",
                "pk_val": site["line_id"],
                "props": {
                    "lineId": site["line_id"],
                    "label": site["line_label"],
                    "siteCode": site["site_code"],
                    "dataClassification": site["data_classification"],
                },
            }
        )
        lpg_nodes.append(
            {
                "label": "GeoHazardZone",
                "pk_key": "zoneId",
                "pk_val": hz["zone_id"],
                "props": {
                    "zoneId": hz["zone_id"],
                    "hazardType": hz["hazard_class"],
                    "hazardRiskLevel": hz["hazard_risk_level"],
                    "sourceSystem": hz["source_system"],
                },
            }
        )
        lpg_rels.append(
            {
                "type": "IN_HAZARD_ZONE",
                "from_label": "FacilitySite",
                "from_key": "siteCode",
                "from_val": site["site_code"],
                "to_label": "GeoHazardZone",
                "to_key": "zoneId",
                "to_val": hz["zone_id"],
                "props": {},
            }
        )

    # 3. Suppliers (GLEIF)
    for sup in fed["suppliers"]:
        spuri = EX[_uri_id(sup["supplier_id"])]
        g.add((spuri, RDF.type, ESG.SupplierEntity))
        g.add((spuri, RDFS.label, Literal(sup["label"], lang="en")))
        g.add((spuri, ESG.hasLEI, Literal(sup["lei"])))
        g.add((spuri, IND.hasDataClassification, CLASS_IND_MAP[sup["data_classification"]]))
        lpg_nodes.append(
            {
                "label": "Supplier",
                "pk_key": "supplierId",
                "pk_val": sup["supplier_id"],
                "props": {
                    "supplierId": sup["supplier_id"],
                    "label": sup["label"],
                    "lei": sup["lei"],
                    "countryIso": sup["country_iso"],
                    "dataClassification": sup["data_classification"],
                },
            }
        )

    # 4. Canonical Assets, Sensors & SOSA Observations
    for ast in er["assets"]:
        cid = ast["canonical_asset_id"]
        auri = EX[_uri_id(cid)]
        suri = EX[_uri_id(ast["site_code"])]
        luri = EX[_uri_id(ast["line_id"])]
        senuri = EX[_uri_id(ast["sensor_id"])]
        obs_id = f"OBS-{cid.replace('AST-', '')}-01"
        obsuri = EX[_uri_id(obs_id)]
        resuri = EX[f"RES_{_uri_id(obs_id)}"]

        g.add((auri, RDF.type, IND.IndustrialEquipment))
        g.add((auri, RDF.type, IND[ast["asset_class"]]))
        g.add((auri, RDFS.label, Literal(ast["label"], lang="en")))
        g.add((auri, IND.canonicalAssetId, Literal(cid)))
        g.add((auri, IND.erpBomCode, Literal(ast["erp_bom_code"])))
        g.add((auri, IND.scadaTagId, Literal(ast["scada_tag_id"])))
        g.add((auri, IND.cadModelId, Literal(ast["cad_model_id"])))
        g.add((auri, IND.hasLifecyclePhase, PHASE_MAP[ast["lifecycle_phase"]]))
        g.add((auri, IND.hasCriticalityBand, CRIT_MAP[ast["criticality_band"]]))
        g.add((auri, IND.criticalityScore, _dec(ast["criticality_score"])))
        g.add((auri, IND.mtbfHours, _dec(ast["mtbf_hours"])))
        g.add((auri, IND.mttrHours, _dec(ast["mttr_hours"])))
        g.add((auri, IND.installationYear, Literal(ast["installation_year"], datatype=XSD.integer)))
        g.add((auri, IND.hasDataClassification, CLASS_IND_MAP[ast["data_classification"]]))
        g.add((auri, IND.freshnessTimestamp, Literal(fresh_ts, datatype=XSD.dateTime)))
        g.add((auri, IND.schemaVersion, Literal("1.1.0")))
        g.add((auri, IND.locatedAtFacility, suri))
        g.add((auri, IND.belongsToLine, luri))
        g.add((auri, IND.hasSensor, senuri))

        g.add((senuri, RDF.type, SOSA.Sensor))
        g.add((senuri, RDF.type, IND.SensorDevice))
        g.add((senuri, RDFS.label, Literal(f"{ast['sensor_id']} ({ast['observable_property']})", lang="en")))

        g.add((resuri, RDF.type, SOSA.Result))
        g.add((resuri, RDF.type, QUDT.QuantityValue))
        g.add((resuri, QUDT.numericValue, _dec(ast["latest_reading"])))
        g.add((resuri, QUDT.unit, UNIT_MAP[ast["reading_unit"]]))

        g.add((obsuri, RDF.type, SOSA.Observation))
        g.add((obsuri, SOSA.madeBySensor, senuri))
        g.add((obsuri, SOSA.observedProperty, ESG[ast["observable_property"]]))
        g.add((obsuri, SOSA.hasFeatureOfInterest, auri))
        g.add((obsuri, SOSA.resultTime, Literal(ast["sample_time"], datatype=XSD.dateTime)))
        g.add((obsuri, SOSA.hasResult, resuri))

        lpg_nodes.append(
            {
                "label": "Asset",
                "pk_key": "canonicalAssetId",
                "pk_val": cid,
                "props": {
                    "canonicalAssetId": cid,
                    "assetClass": ast["asset_class"],
                    "label": ast["label"],
                    "erpBomCode": ast["erp_bom_code"],
                    "scadaTagId": ast["scada_tag_id"],
                    "cadModelId": ast["cad_model_id"],
                    "lifecyclePhase": ast["lifecycle_phase"],
                    "criticalityBand": ast["criticality_band"],
                    "criticalityScore": ast["criticality_score"],
                    "mtbfHours": ast["mtbf_hours"],
                    "mttrHours": ast["mttr_hours"],
                    "installationYear": ast["installation_year"],
                    "dataClassification": ast["data_classification"],
                    "ownerEmail": ast["owner_email"],
                    "internalCostUsd": ast["internal_replacement_cost_usd"],
                    "classifiedNote": ast["classified_security_note"],
                    "freshnessTimestamp": fresh_ts,
                    "schemaVersion": "1.1.0",
                },
            }
        )
        lpg_nodes.append(
            {
                "label": "Sensor",
                "pk_key": "sensorId",
                "pk_val": ast["sensor_id"],
                "props": {
                    "sensorId": ast["sensor_id"],
                    "label": f"{ast['sensor_id']} ({ast['observable_property']})",
                    "observableProperty": ast["observable_property"],
                    "unit": ast["reading_unit"],
                    "scadaTagId": ast["scada_tag_id"],
                    "freshnessTimestamp": fresh_ts,
                },
            }
        )
        lpg_nodes.append(
            {
                "label": "Observation",
                "pk_key": "obsId",
                "pk_val": obs_id,
                "props": {
                    "obsId": obs_id,
                    "observableProperty": ast["observable_property"],
                    "numericValue": ast["latest_reading"],
                    "unit": ast["reading_unit"],
                    "resultTime": ast["sample_time"],
                    "sourceChannel": "scada_csv",
                },
            }
        )
        lpg_rels.extend(
            [
                {
                    "type": "LOCATED_AT",
                    "from_label": "Asset",
                    "from_key": "canonicalAssetId",
                    "from_val": cid,
                    "to_label": "FacilitySite",
                    "to_key": "siteCode",
                    "to_val": ast["site_code"],
                    "props": {},
                },
                {
                    "type": "BELONGS_TO_LINE",
                    "from_label": "Asset",
                    "from_key": "canonicalAssetId",
                    "from_val": cid,
                    "to_label": "ProductionLine",
                    "to_key": "lineId",
                    "to_val": ast["line_id"],
                    "props": {},
                },
                {
                    "type": "MONITORED_BY",
                    "from_label": "Asset",
                    "from_key": "canonicalAssetId",
                    "from_val": cid,
                    "to_label": "Sensor",
                    "to_key": "sensorId",
                    "to_val": ast["sensor_id"],
                    "props": {},
                },
                {
                    "type": "PRODUCED_OBSERVATION",
                    "from_label": "Sensor",
                    "from_key": "sensorId",
                    "from_val": ast["sensor_id"],
                    "to_label": "Observation",
                    "to_key": "obsId",
                    "to_val": obs_id,
                    "props": {},
                },
            ]
        )

    # 5. Components & Supplier links
    for cmp in fed["components"]:
        curi = EX[_uri_id(cmp["component_id"])]
        auri = EX[_uri_id(cmp["parent_asset_id"])]
        spuri = EX[_uri_id(cmp["supplier_id"])]
        g.add((curi, RDF.type, IOF.MaterialArtifact))
        if cmp["component_type"] != "MaterialArtifact":
            g.add((curi, RDF.type, IND[cmp["component_type"]]))
        g.add((curi, RDFS.label, Literal(cmp["label"], lang="en")))
        g.add((curi, IND.erpBomCode, Literal(cmp["erp_bom_code"])))
        g.add((curi, IND.hasDataClassification, CLASS_IND_MAP[cmp["data_classification"]]))
        g.add((curi, IND.suppliedBy, spuri))
        g.add((auri, IND.hasPart, curi))

        lpg_nodes.append(
            {
                "label": "Component",
                "pk_key": "componentId",
                "pk_val": cmp["component_id"],
                "props": {
                    "componentId": cmp["component_id"],
                    "label": cmp["label"],
                    "componentType": cmp["component_type"],
                    "erpBomCode": cmp["erp_bom_code"],
                    "dataClassification": cmp["data_classification"],
                },
            }
        )
        lpg_rels.extend(
            [
                {
                    "type": "HAS_PART",
                    "from_label": "Asset",
                    "from_key": "canonicalAssetId",
                    "from_val": cmp["parent_asset_id"],
                    "to_label": "Component",
                    "to_key": "componentId",
                    "to_val": cmp["component_id"],
                    "props": {},
                },
                {
                    "type": "SUPPLIED_BY",
                    "from_label": "Component",
                    "from_key": "componentId",
                    "from_val": cmp["component_id"],
                    "to_label": "Supplier",
                    "to_key": "supplierId",
                    "to_val": cmp["supplier_id"],
                    "props": {},
                },
            ]
        )

    # 6. GHG Protocol Emissions & LCA
    for em in fed["emissions"]:
        emuri = EX[_uri_id(em["emission_id"])]
        suri = EX[_uri_id(em["site_code"])]
        cituri = EX[f"CIT_{_uri_id(em['emission_id'])}"]
        g.add((emuri, RDF.type, ESG.EmissionRecord))
        g.add((emuri, RDF.type, ESG[em["scope_class"]]))
        g.add((emuri, ESG.co2eTonnes, _dec(em["co2e_tonnes"])))
        g.add((emuri, ESG.reportingPeriod, Literal(em["reporting_period"])))
        g.add((emuri, ESG.hasCitation, cituri))
        g.add((suri, ESG.hasEmissionRecord, emuri))

        g.add((cituri, RDF.type, ESG.ClaimCitation))
        g.add((cituri, ESG.confidenceScore, _dec(em["confidence"])))
        g.add((cituri, ESG.sourceSpan, Literal(f"Verified {em['scope']} total {em['co2e_tonnes']} tCO2e for {em['site_code']}.")))
        g.add((cituri, ESG.citesDocument, EX[_uri_id(em["source_doc"])]))
        g.add((cituri, ESG.extractionModel, Literal("ghg-ledger-v1")))
        g.add((cituri, ESG.evidenceTimestamp, Literal(fresh_ts, datatype=XSD.dateTime)))

        lpg_nodes.append(
            {
                "label": "EmissionRecord",
                "pk_key": "emissionId",
                "pk_val": em["emission_id"],
                "props": {
                    "emissionId": em["emission_id"],
                    "scope": em["scope"],
                    "co2eTonnes": float(em["co2e_tonnes"]),
                    "reportingPeriod": em["reporting_period"],
                    "citationConfidence": float(em["confidence"]),
                },
            }
        )
        lpg_rels.append(
            {
                "type": "HAS_EMISSION",
                "from_label": "FacilitySite",
                "from_key": "siteCode",
                "from_val": em["site_code"],
                "to_label": "EmissionRecord",
                "to_key": "emissionId",
                "to_val": em["emission_id"],
                "props": {},
            }
        )

    for lca in fed["lca_assessments"]:
        lca_uri = EX[_uri_id(lca["lca_id"])]
        g.add((lca_uri, RDF.type, ESG.LCAImpactAssessment))
        g.add((lca_uri, RDFS.label, Literal(lca["label"], lang="en")))
        g.add((lca_uri, ESG.lcaGwp100KgCo2e, _dec(lca["gwp100_kg_co2e"])))

    # 7. Causal Fault Events, Citations, Edges, Interventions & Work Orders
    rdfstar_lines = [
        "@prefix ind:  <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/bfo_cco_iof_digital_twin#> .",
        "@prefix esg:  <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/ssn_sosa_esg_energy#> .",
        "@prefix ex:   <https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/data#> .",
        "@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .",
        "",
        "# Native RDF-star (Turtle-star) claim citations for Apache Jena Fuseki",
        "",
    ]

    fault_by_id = {f["fault_id"]: f for f in fed["fault_events"]}
    for flt in fed["fault_events"]:
        furi = EX[_uri_id(flt["fault_id"])]
        cituri = EX[f"CIT_{_uri_id(flt['fault_id'])}"]
        g.add((furi, RDF.type, IND.FaultEvent))
        g.add((furi, RDF.type, IND[flt["fault_type"]]))
        g.add((furi, RDFS.label, Literal(flt["label"], lang="en")))
        g.add((furi, IND.causalProbability, _dec(flt["causal_probability"])))
        g.add((furi, IND.affectsAsset, EX[_uri_id(flt["asset_id"])]))
        g.add((furi, IND.hasDataClassification, CLASS_IND_MAP[flt["data_classification"]]))
        g.add((furi, ESG.hasCitation, cituri))

        g.add((cituri, RDF.type, ESG.ClaimCitation))
        g.add((cituri, ESG.confidenceScore, _dec(flt["confidence"])))
        g.add((cituri, ESG.sourceSpan, Literal(flt["source_span"])))
        g.add((cituri, ESG.citesDocument, EX[_uri_id(flt["source_doc"])]))
        g.add((cituri, ESG.extractionModel, Literal("causal-rule-extractor-v1")))
        g.add((cituri, ESG.evidenceTimestamp, Literal(flt["occurred_at"], datatype=XSD.dateTime)))

        lpg_nodes.append(
            {
                "label": "FaultEvent",
                "pk_key": "faultId",
                "pk_val": flt["fault_id"],
                "props": {
                    "faultId": flt["fault_id"],
                    "faultType": flt["fault_type"],
                    "label": flt["label"],
                    "causalProbability": float(flt["causal_probability"]),
                    "severity": flt["severity"],
                    "occurredAt": flt["occurred_at"],
                    "dataClassification": flt["data_classification"],
                },
            }
        )
        lpg_rels.append(
            {
                "type": "AFFECTS_ASSET",
                "from_label": "FaultEvent",
                "from_key": "faultId",
                "from_val": flt["fault_id"],
                "to_label": "Asset",
                "to_key": "canonicalAssetId",
                "to_val": flt["asset_id"],
                "props": {},
            }
        )

    for edge in fed["causal_edges"]:
        suri = EX[_uri_id(edge["source"])]
        turi = EX[_uri_id(edge["target"])]
        src_meta = fault_by_id[edge["source"]]
        g.add((suri, IND.directlyCauses, turi))
        rdfstar_lines.append(
            f"<< ex:{_uri_id(edge['source'])} ind:directlyCauses ex:{_uri_id(edge['target'])} >> "
            f"esg:confidenceScore \"{edge['weight']}\"^^xsd:decimal ; "
            f"esg:sourceSpan \"{edge['mechanism']}\" ; "
            f"esg:citesDocument ex:{_uri_id(src_meta['source_doc'])} ; "
            f"esg:extractionModel \"causal-fault-engine-v1\" ; "
            f"esg:evidenceTimestamp \"{fresh_ts}\"^^xsd:dateTime ."
        )
        lpg_rels.append(
            {
                "type": "DIRECTLY_CAUSES",
                "from_label": "FaultEvent",
                "from_key": "faultId",
                "from_val": edge["source"],
                "to_label": "FaultEvent",
                "to_key": "faultId",
                "to_val": edge["target"],
                "props": {"causalWeight": float(edge["weight"]), "mechanism": edge["mechanism"]},
            }
        )

    for inv in fed["interventions"]:
        iuri = EX[_uri_id(inv["intervention_id"])]
        furi = EX[_uri_id(inv["target_fault"])]
        g.add((iuri, RDF.type, IND.CounterfactualIntervention))
        g.add((iuri, RDFS.label, Literal(inv["label"], lang="en")))
        g.add((iuri, IND.interventionCostUsd, _dec(inv["cost_usd"])))
        g.add((iuri, IND.expectedDowntimeAvoidedHrs, _dec(inv["downtime_avoided_hrs"])))
        g.add((iuri, IND.mitigatesFault, furi))
        g.add((furi, IND.hasCounterfactualAction, iuri))

        lpg_nodes.append(
            {
                "label": "CounterfactualIntervention",
                "pk_key": "interventionId",
                "pk_val": inv["intervention_id"],
                "props": {
                    "interventionId": inv["intervention_id"],
                    "label": inv["label"],
                    "interventionCostUsd": float(inv["cost_usd"]),
                    "expectedDowntimeAvoidedHrs": float(inv["downtime_avoided_hrs"]),
                    "targetComponent": inv["target_component"],
                },
            }
        )
        lpg_rels.append(
            {
                "type": "MITIGATED_BY",
                "from_label": "FaultEvent",
                "from_key": "faultId",
                "from_val": inv["target_fault"],
                "to_label": "CounterfactualIntervention",
                "to_key": "interventionId",
                "to_val": inv["intervention_id"],
                "props": {},
            }
        )

    for wo in fed["work_orders"]:
        wuri = EX[_uri_id(wo["work_order_id"])]
        g.add((wuri, RDF.type, IND.MaintenanceWorkOrder))
        g.add((wuri, RDFS.label, Literal(wo["label"], lang="en")))
        g.add((wuri, IND.workOrderId, Literal(wo["work_order_id"])))
        g.add((wuri, IND.targetsAsset, EX[_uri_id(wo["asset_id"])]))
        if wo["fault_id"]:
            g.add((wuri, IND.triggeredByFault, EX[_uri_id(wo["fault_id"])]))

        lpg_nodes.append(
            {
                "label": "WorkOrder",
                "pk_key": "workOrderId",
                "pk_val": wo["work_order_id"],
                "props": {
                    "workOrderId": wo["work_order_id"],
                    "label": wo["label"],
                    "status": wo["status"],
                    "priority": wo["priority"],
                    "bpmnStepId": wo["bpmn_step_id"],
                    "scheduledFor": wo["scheduled_for"],
                },
            }
        )
        if wo["fault_id"]:
            lpg_rels.append(
                {
                    "type": "TRIGGERED_WORK_ORDER",
                    "from_label": "FaultEvent",
                    "from_key": "faultId",
                    "from_val": wo["fault_id"],
                    "to_label": "WorkOrder",
                    "to_key": "workOrderId",
                    "to_val": wo["work_order_id"],
                    "props": {},
                }
            )

    # 8. Optional SHACL validation gate before writing gold artifacts
    shacl_conforms = True
    shacl_report = ""
    if validate_shacl:
        shapes_g = Graph().parse(SHAPES_PATH, format="turtle")
        shacl_conforms, _, shacl_report = validate(
            g, shacl_graph=shapes_g, inference="none", abort_on_first=False
        )
        if not shacl_conforms:
            raise ValueError(f"Federated KG failed SHACL guardrails:\n{shacl_report}")

    GRAPHS_DIR.mkdir(parents=True, exist_ok=True)
    kg_path = GRAPHS_DIR / "industrial_kg.ttl"
    rdfstar_path = GRAPHS_DIR / "industrial_kg_rdfstar.ttls"
    lpg_path = GRAPHS_DIR / "lpg_payload.json"

    g.serialize(destination=kg_path, format="turtle")
    rdfstar_path.write_text("\n".join(rdfstar_lines) + "\n", encoding="utf-8")
    lpg_payload = {
        "schema_version": "1.1.0",
        "generated_at": fresh_ts,
        "node_count": len(lpg_nodes),
        "relationship_count": len(lpg_rels),
        "nodes": lpg_nodes,
        "relationships": lpg_rels,
    }
    lpg_path.write_text(json.dumps(lpg_payload, indent=2), encoding="utf-8")

    return {
        "status": "PASS",
        "freshness_timestamp": fresh_ts,
        "rdf_triples": len(g),
        "rdfstar_statements": len(fed["causal_edges"]),
        "lpg_nodes": len(lpg_nodes),
        "lpg_relationships": len(lpg_rels),
        "er_resolved": er["resolved_count"],
        "delta_version": er["delta_version"],
        "shacl_conforms": shacl_conforms,
    }


if __name__ == "__main__":
    summary = build_all(validate_shacl=True)
    print(json.dumps(summary, indent=2))