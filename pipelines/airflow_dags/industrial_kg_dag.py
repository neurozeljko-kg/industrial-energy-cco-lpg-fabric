"""Apache Airflow DAG orchestrating the Industrial Digital Twin & ESG Knowledge Fabric.

Uses real apache-airflow DAG/PythonOperator when installed; falls back cleanly to a
lightweight topology shim so AST, DAG structure, and task callables can be verified
in CI or local environments without spinning up a full Airflow webserver.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List

try:
    from airflow import DAG  # type: ignore
    from airflow.operators.python import PythonOperator  # type: ignore

    AIRFLOW_RUNTIME = "apache-airflow"
except ImportError:
    AIRFLOW_RUNTIME = "shim-verification"

    class _ShimDAG:
        def __init__(self, dag_id: str, **kwargs: Any) -> None:
            self.dag_id = dag_id
            self.kwargs = kwargs
            self.tasks: List["_ShimOperator"] = []
            self.edges: List[tuple[str, str]] = []
            self._prev = None

        def __enter__(self) -> "_ShimDAG":
            _CURRENT_DAG.append(self)
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            _CURRENT_DAG.pop()

        def add_edge(self, src_id: str, dst_id: str) -> None:
            edge = (src_id, dst_id)
            if edge not in self.edges:
                self.edges.append(edge)

    class _ShimOperator:
        def __init__(self, task_id: str, python_callable: Callable[..., Any], **kwargs: Any) -> None:
            self.task_id = task_id
            self.python_callable = python_callable
            self.kwargs = kwargs
            self.downstream_task_ids: List[str] = []
            self.upstream_task_ids: List[str] = []
            self.dag = _CURRENT_DAG[-1] if _CURRENT_DAG else None
            if self.dag is not None:
                self.dag.tasks.append(self)

        def _link(self, other: "_ShimOperator") -> None:
            if other.task_id not in self.downstream_task_ids:
                self.downstream_task_ids.append(other.task_id)
            if self.task_id not in other.upstream_task_ids:
                other.upstream_task_ids.append(self.task_id)
            if self.dag is not None:
                self.dag.add_edge(self.task_id, other.task_id)

        def __rshift__(self, other: Any) -> Any:
            targets = other if isinstance(other, list) else [other]
            for tgt in targets:
                self._link(tgt)
            return other

        def __rrshift__(self, other: Any) -> Any:
            sources = other if isinstance(other, list) else [other]
            for src in sources:
                src._link(self)
            return self

    _CURRENT_DAG: List[_ShimDAG] = []
    DAG = _ShimDAG  # type: ignore
    PythonOperator = _ShimOperator  # type: ignore


def _task_ingest_er() -> Dict[str, Any]:
    from ingestion.cross_product_er.asset_er_pipeline import run_asset_er

    return run_asset_er()


def _task_compile_specs() -> Dict[str, Any]:
    from compiler.canonical_synthesizer import synthesize_all

    return synthesize_all()


def _task_build_federated_kg() -> Dict[str, Any]:
    from ingestion.external_federation.build_federated_kg import build_all

    return build_all(validate_shacl=True)


def _task_kafka_replay() -> Dict[str, Any]:
    from pipelines.streaming.kafka_telemetry_consumer import run_consumer

    return run_consumer()


def _task_mongo_ingest() -> Dict[str, Any]:
    from pipelines.nosql.mongo_document_mapper import run_mongo_mapper

    return run_mongo_mapper()


def _task_load_neo4j() -> Dict[str, Any]:
    from stores.neo4j_lpg_loader import load_to_neo4j

    return load_to_neo4j(dry_run=False)


def _task_load_fuseki() -> Dict[str, Any]:
    from stores.fuseki_loader import load_to_fuseki

    return load_to_fuseki(dry_run=False)


def _task_causal_mlops_eval() -> Dict[str, Any]:
    from reasoning.eval_causal_and_mlops import run_benchmark

    return run_benchmark()


def _task_bpmn_work_sync() -> Dict[str, Any]:
    from sync_engine.process_work_sync import run_sync

    return run_sync(dry_run=True)


def _task_partner_export() -> Dict[str, Any]:
    from security.partner_anonymizer import run_anonymizer_exports

    return run_anonymizer_exports()


DEFAULT_ARGS = {
    "owner": "knowledge-engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="industrial_energy_cco_lpg_fabric_daily",
    default_args=DEFAULT_ARGS,
    description="Daily Digital Twin ER, Multi-Spec compile, SHACL-gated KG build, streaming/NoSQL ingest, dual-store sync, C-RME eval & partner export.",
    schedule_interval="0 3 * * *",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    tags=["digital-twin", "bfo", "shacl", "neo4j", "fuseki", "esg"],
) as dag:
    ingest_er_delta = PythonOperator(task_id="ingest_er_delta", python_callable=_task_ingest_er)
    compile_multi_specs = PythonOperator(task_id="compile_multi_specs", python_callable=_task_compile_specs)
    build_federated_kg = PythonOperator(task_id="build_federated_kg_shacl", python_callable=_task_build_federated_kg)
    kafka_replay = PythonOperator(task_id="kafka_telemetry_replay", python_callable=_task_kafka_replay)
    mongo_ingest = PythonOperator(task_id="mongo_document_ingest", python_callable=_task_mongo_ingest)
    load_neo4j = PythonOperator(task_id="load_neo4j_lpg", python_callable=_task_load_neo4j)
    load_fuseki = PythonOperator(task_id="load_fuseki_rdfstar", python_callable=_task_load_fuseki)
    causal_mlops = PythonOperator(task_id="causal_mlops_eval", python_callable=_task_causal_mlops_eval)
    bpmn_sync = PythonOperator(task_id="bpmn_work_sync_dryrun", python_callable=_task_bpmn_work_sync)
    partner_export = PythonOperator(task_id="partner_zero_leak_export", python_callable=_task_partner_export)

    ingest_er_delta >> compile_multi_specs >> build_federated_kg
    build_federated_kg >> [kafka_replay, mongo_ingest]
    [kafka_replay, mongo_ingest] >> load_neo4j
    [kafka_replay, mongo_ingest] >> load_fuseki
    [load_neo4j, load_fuseki] >> causal_mlops >> bpmn_sync >> partner_export