"""Airflow DAG: end-to-end orchestration of the aviation ETL pipeline.

Schedule: every day at 06:00 UTC.

    collect_metar  ─┐
                    ├─> load_raw_mongo ─> transform ─> load_postgres ─> analysis
    download_ec  ───┘

Each task simply invokes the corresponding src/ script, so the DAG and
the manual workflow stay in lockstep (single source of truth). Place
this file in $AIRFLOW_HOME/dags/ (or set AIRFLOW__CORE__DAGS_FOLDER to
this project's dags/ directory) and set the APDV_PROJECT_DIR variable.
"""
from datetime import datetime, timedelta
import os

from airflow import DAG
from airflow.operators.bash import BashOperator

PROJECT_DIR = os.environ.get("APDV_PROJECT_DIR", "/opt/apdv")
PY = f"cd {PROJECT_DIR} && python"

default_args = {
    "owner": "aditya",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="aviation_weather_delay_etl",
    description="EUROCONTROL + METAR ETL: API/CSV -> MongoDB -> PostgreSQL "
                "-> figures",
    schedule="0 6 * * *",
    start_date=datetime(2026, 7, 1),
    catchup=False,
    default_args=default_args,
    tags=["apdv", "etl"],
) as dag:

    collect_metar = BashOperator(
        task_id="collect_metar",
        bash_command=f"{PY} src/collect_metar.py --hours 48",
    )

    download_eurocontrol = BashOperator(
        task_id="download_eurocontrol",
        bash_command=f"{PY} src/download_eurocontrol.py",
    )

    load_raw_mongo = BashOperator(
        task_id="load_raw_mongo",
        bash_command=f"{PY} src/load_raw_mongo.py",
    )

    transform = BashOperator(
        task_id="transform",
        bash_command=f"{PY} src/transform.py --source mongo",
    )

    load_postgres = BashOperator(
        task_id="load_postgres",
        bash_command=f"{PY} src/load_postgres.py",
    )

    analysis = BashOperator(
        task_id="analysis",
        bash_command=f"{PY} src/analysis.py --source postgres",
    )

    [collect_metar, download_eurocontrol] >> load_raw_mongo
    load_raw_mongo >> transform >> load_postgres >> analysis
