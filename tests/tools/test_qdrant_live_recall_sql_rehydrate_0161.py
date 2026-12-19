from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "run_qdrant_live_recall_sql_rehydrate_smoke.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("run_qdrant_live_recall_sql_rehydrate_smoke", TOOL)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_0161_reads_values_vector_and_builds_qdrant_search_payload(tmp_path: Path) -> None:
    module = _load_module()
    vector_json = tmp_path / "query.json"
    vector_json.write_text(json.dumps({"dimension": 3, "values": [0.1, 0.2, 0.3]}), encoding="utf-8")

    vector = module.read_query_vector(vector_json)
    assert vector == [0.1, 0.2, 0.3]

    payload = module.qdrant_search_payload(vector, limit=7, score_threshold=0.4)
    assert payload["vector"] == [0.1, 0.2, 0.3]
    assert payload["limit"] == 7
    assert payload["with_payload"] is True
    assert payload["with_vector"] is False
    assert payload["score_threshold"] == 0.4


def test_0161_normalizes_qdrant_response_for_0159() -> None:
    module = _load_module()
    normalized = module.normalize_qdrant_recall_payload(
        {
            "status": "ok",
            "time": 0.1,
            "result": [
                {"id": "abc", "score": 0.99, "payload": {"sql_ref": "sql:artifact/vector-indexing/0158"}},
                {"id": "ignored", "score": 0.2, "payload": None},
            ],
        }
    )

    assert normalized["status"] == "ok"
    assert normalized["result"][0]["payload"]["sql_ref"] == "sql:artifact/vector-indexing/0158"
    assert normalized["result"][1]["payload"] == {}


def test_0161_plan_reuses_existing_surfaces_without_new_backend(tmp_path: Path) -> None:
    module = _load_module()
    vector_json = tmp_path / "query.json"
    vector_json.write_text(json.dumps({"dimension": 3, "values": [0.1, 0.2, 0.3]}), encoding="utf-8")

    plan = module.build_qdrant_live_recall_sql_rehydrate_plan(
        ROOT,
        output_dir=tmp_path / "out",
        query_vector_json=vector_json,
        db_path=tmp_path / "sql.sqlite3",
        qdrant_url="http://127.0.0.1:6333",
        collection="autodoc_smoke_e5_384",
        limit=5,
        score_threshold=None,
        query_text="P1 closed loop",
        execute=False,
    )

    assert plan.ready
    payload = plan.to_mapping()
    assert payload["ready_for_qdrant_live_recall_sql_rehydrate"] is True
    assert payload["query_text"] == "query: P1 closed loop"
    assert "/points/search" in " ".join(payload["commands"]["qdrant_rest_search"])
    assert "does not create VectorQdrantProjectionAdapter" in payload["boundary"]
    assert "does not create QdrantRecallOrchestrator" in payload["boundary"]


def test_0161_cli_json_dry_run_is_machine_readable(tmp_path: Path) -> None:
    vector_json = tmp_path / "query.json"
    vector_json.write_text(json.dumps({"dimension": 3, "values": [0.1, 0.2, 0.3]}), encoding="utf-8")

    completed = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            str(ROOT),
            "--query-vector-json",
            str(vector_json),
            "--output-dir",
            str(tmp_path / "out"),
            "--db-path",
            str(tmp_path / "sql.sqlite3"),
            "--query-text",
            "P1 closed loop",
            "--format",
            "json",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )

    payload = json.loads(completed.stdout)
    assert payload["ready_for_qdrant_live_recall_sql_rehydrate"] is True
    assert payload["query_text"] == "query: P1 closed loop"



def test_0161_cli_uses_qdrant_runtime_settings(tmp_path: Path) -> None:
    vector_json = tmp_path / "query.json"
    vector_json.write_text(
        json.dumps({"dimension": 3, "values": [0.1, 0.2, 0.3]}),
        encoding="utf-8",
    )
    config_root = tmp_path / "config"
    shutil.copytree(ROOT / "config", config_root)
    components_file = config_root / "components.ini"
    components_file.write_text(
        components_file.read_text(encoding="utf-8").replace(
            """        url = http://127.0.0.1:6333
        grpc_port = 6334
        api_key_env =
""",
            """        url = http://127.0.0.1:6338
        grpc_port = 6334
        api_key_env = TEST_QDRANT_TOKEN
""",
            1,
        ).replace(
            "[[qdrant]]\n        backend_ref = qdrant:local\n"
            "        url = http://127.0.0.1:6338\n"
            "        grpc_port = 6334\n"
            "        api_key_env = TEST_QDRANT_TOKEN\n",
            "[[qdrant]]\n        backend_ref = qdrant:local\n"
            "        url = http://127.0.0.1:6338\n"
            "        grpc_port = 6334\n"
            "        api_key_env = TEST_QDRANT_TOKEN\n"
            "        collection = autodoc_context_current\n",
            1,
        ).replace(
            "        timeout_seconds = 5\n        named_vectors_enabled = true",
            "        timeout_seconds = 7\n        named_vectors_enabled = true",
            1,
        ),
        encoding="utf-8",
    )

    completed = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            str(ROOT),
            "--config-root",
            str(config_root),
            "--query-vector-json",
            str(vector_json),
            "--output-dir",
            str(tmp_path / "out"),
            "--db-path",
            str(tmp_path / "sql.sqlite3"),
            "--format",
            "json",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )

    payload = json.loads(completed.stdout)
    assert payload["qdrant_url"] == "http://127.0.0.1:6338"
    assert payload["qdrant_timeout_seconds"] == 7.0
    assert payload["qdrant_api_key_env"] == "TEST_QDRANT_TOKEN"
    assert payload["collection"] == "autodoc_smoke_e5_384"


def test_0161_qdrant_search_uses_secret_header_and_configured_timeout(
    monkeypatch,
) -> None:
    module = _load_module()
    calls = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return b'{"status":"ok","result":[]}'

    def fake_urlopen(req, timeout):
        calls.append((req, timeout))
        return Response()

    monkeypatch.setattr(module.request, "urlopen", fake_urlopen)
    result = module.qdrant_search(
        qdrant_url="http://127.0.0.1:6333",
        collection="autodoc_smoke_e5_384",
        payload={"vector": [1.0], "limit": 1},
        timeout_seconds=7.0,
        api_key="external-secret",
    )

    assert result["status"] == "ok"
    assert calls[0][1] == 7.0
    assert calls[0][0].get_header("Api-key") == "external-secret"
