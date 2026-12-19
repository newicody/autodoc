import json
import shutil
import subprocess
import sys
from pathlib import Path

from context.sql_context_store import SQLiteSqlContextStore, build_sql_context_record

ROOT = Path(__file__).resolve().parents[2]


def test_0261_tool_dry_run_and_demo_execute(tmp_path: Path) -> None:
    db_path = tmp_path / "context.sqlite3"
    store = SQLiteSqlContextStore(db_path)
    store.initialize_schema()
    record = build_sql_context_record(
        kind="inference_context",
        identity="tool-0261",
        title="Tool title",
        body="Tool body",
    )
    store.upsert_record(record)
    store.close()

    report = tmp_path / "binding.json"
    report.write_text(json.dumps({"usage": {"sql_ref": record.context_ref}}), encoding="utf-8")

    dry = subprocess.run(
        [
            sys.executable,
            "tools/run_scheduler_managed_sql_ref_openvino_embedding_0261.py",
            "--db-path",
            str(db_path),
            "--binding-report",
            str(report),
            "--format",
            "summary",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "scheduler_managed_sql_ref_openvino_embedding_valid=True" in dry.stdout
    assert "execute=False" in dry.stdout

    execute = subprocess.run(
        [
            sys.executable,
            "tools/run_scheduler_managed_sql_ref_openvino_embedding_0261.py",
            "--db-path",
            str(db_path),
            "--binding-report",
            str(report),
            "--execute",
            "--policy-decision-id",
            "policy:0261:test",
            "--demo-embedding",
            "--format",
            "summary",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "execute=True" in execute.stdout
    assert "dimension=384" in execute.stdout



def test_0261_tool_uses_model_and_path_settings_from_application_configuration(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "context.sqlite3"
    store = SQLiteSqlContextStore(db_path)
    store.initialize_schema()
    record = build_sql_context_record(
        kind="inference_context",
        identity="tool-0261-config",
        title="Configured title",
        body="Configured body",
    )
    store.upsert_record(record)
    store.close()

    config_root = tmp_path / "config"
    shutil.copytree(ROOT / "config", config_root)
    configured_model_dir = tmp_path / "configured-openvino-model"
    paths_file = config_root / "paths.ini"
    paths_file.write_text(
        paths_file.read_text(encoding="utf-8").replace(
            "openvino_model_dir = /home/eric/model/openvino/multilingual-e5-small",
            f"openvino_model_dir = {configured_model_dir}",
            1,
        ),
        encoding="utf-8",
    )
    model_file = config_root / "language_models.ini"
    model_file.write_text(
        model_file.read_text(encoding="utf-8").replace(
            "device = CPU", "device = GPU", 1
        ),
        encoding="utf-8",
    )

    completed = subprocess.run(
        [
            sys.executable,
            "tools/run_scheduler_managed_sql_ref_openvino_embedding_0261.py",
            "--config-root",
            str(config_root),
            "--db-path",
            str(db_path),
            "--sql-ref",
            record.context_ref,
            "--execute",
            "--policy-decision-id",
            "policy:0261:configured-model",
            "--demo-embedding",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    payload = json.loads(completed.stdout)
    assert payload["request"]["model_dir"] == str(configured_model_dir)
    assert payload["request"]["device"] == "GPU"
