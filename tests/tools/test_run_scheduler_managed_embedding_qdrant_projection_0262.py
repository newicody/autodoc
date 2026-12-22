import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


EMBEDDING_REPORT = {
    "embedding": {
        "embedding_ref": "embedding:passage:tool",
        "source_ref": "ctx-fragment:sql:inference_context:tool",
        "sql_ref": "sql:inference_context:tool",
        "backend_ref": "openvino:model:multilingual-e5-small",
        "role": "passage",
        "dimension": 3,
        "normalized": True,
        "l2_norm": 1.0,
        "metadata": {"context_ref": "sql:inference_context:tool", "model_path": "/tmp/model"},
        "vector": [1.0, 0.0, 0.0],
    }
}


def test_0262_tool_dry_run_and_demo_execute(tmp_path: Path) -> None:
    report = tmp_path / "embedding.json"
    output = tmp_path / "projection.json"
    report.write_text(json.dumps(EMBEDDING_REPORT), encoding="utf-8")

    dry = subprocess.run(
        [
            sys.executable,
            "tools/run_scheduler_managed_embedding_qdrant_projection_0262.py",
            "--embedding-report",
            str(report),
            "--output",
            str(output),
            "--dimension",
            "3",
            "--format",
            "summary",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "scheduler_managed_embedding_qdrant_projection_valid=True" in dry.stdout
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["batch"]["points"][0]["payload"]["sql_ref"] == "sql:inference_context:tool"

    execute = subprocess.run(
        [
            sys.executable,
            "tools/run_scheduler_managed_embedding_qdrant_projection_0262.py",
            "--embedding-report",
            str(report),
            "--execute",
            "--policy-decision-id",
            "policy:0262:test",
            "--demo-qdrant",
            "--dimension",
            "3",
            "--format",
            "summary",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "execute=True" in execute.stdout
    assert "acknowledged=True" in execute.stdout



def test_0262_tool_uses_configured_qdrant_collection_alias(tmp_path: Path) -> None:
    report = tmp_path / "embedding.json"
    output = tmp_path / "projection.json"
    report.write_text(json.dumps(EMBEDDING_REPORT), encoding="utf-8")

    config_root = tmp_path / "config"
    shutil.copytree(ROOT / "config", config_root)
    components_file = config_root / "components.ini"
    components_file.write_text(
        components_file.read_text(encoding="utf-8").replace(
            "collection_alias = autodoc_context_hybrid_current",
            "collection_alias = autodoc_test_hybrid_alias",
            1,
        ),
        encoding="utf-8",
    )

    subprocess.run(
        [
            sys.executable,
            "tools/run_scheduler_managed_embedding_qdrant_projection_0262.py",
            "--config-root",
            str(config_root),
            "--embedding-report",
            str(report),
            "--output",
            str(output),
            "--dimension",
            "3",
            "--format",
            "summary",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )

    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["batch"]["target"]["collection_name"] == (
        "autodoc_test_hybrid_alias"
    )



def test_0262_live_runner_rejects_the_configured_named_vector_collection(
    tmp_path: Path,
) -> None:
    report = tmp_path / "embedding.json"
    report.write_text(json.dumps(EMBEDDING_REPORT), encoding="utf-8")

    completed = subprocess.run(
        [
            sys.executable,
            "tools/run_scheduler_managed_embedding_qdrant_projection_0262.py",
            "--embedding-report",
            str(report),
            "--live-qdrant",
            "--execute",
            "--qdrant-prefer-grpc",
            "--strict-data-grpc",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert completed.returncode == 2
    payload = json.loads(completed.stdout)
    assert payload["valid"] is False
    assert "configured Qdrant target uses named vectors" in payload["issues"][0]
    assert payload["qdrant_projection_live"] is False
