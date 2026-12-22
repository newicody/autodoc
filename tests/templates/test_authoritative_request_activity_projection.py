from __future__ import annotations

import hashlib
import json
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "templates/github/scripts/build_autodoc_authoritative_request.py"


def _load():
    spec = spec_from_file_location("authoritative_request_builder", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_authoritative_request_body_excludes_only_managed_project_activity() -> None:
    module = _load()
    human_body = (
        "### Question ou objectif\nÉtudier le système.\n\n"
        "### Résultat attendu\nRapport argumenté."
    )
    projected_body = (
        human_body
        + "\n\n<!-- missipy:project-activity:v1 -->\n"
        + "## Activité du serveur\n\nStatus ProjectV2.\n"
        + "<!-- /missipy:project-activity -->"
    )

    assert module.normalize_authoritative_issue_body(human_body) == human_body
    assert module.normalize_authoritative_issue_body(projected_body) == human_body


def test_authoritative_request_body_rejects_ambiguous_or_trailing_projection() -> None:
    module = _load()
    start = "<!-- missipy:project-activity:v1 -->"
    end = "<!-- /missipy:project-activity -->"
    invalid = (
        start + "\nprojection",
        end + "\n" + start,
        start + "\nprojection\n" + end + "\nHuman edit after projection.",
        start + "\nprojection\n" + end + "\n\n" + end,
    )

    for body in invalid:
        try:
            module.normalize_authoritative_issue_body(body)
        except ValueError:
            pass
        else:
            raise AssertionError("ambiguous ProjectV2 projection was accepted")


def test_authoritative_request_builder_carries_stable_revision_and_normalized_body(
    tmp_path: Path,
    monkeypatch,
) -> None:
    module = _load()
    human_body = (
        "### Question ou objectif\nÉtudier le système.\n\n"
        "### Résultat attendu\nRapport argumenté."
    )
    issue = {
        "number": 42,
        "title": "Étude de recherche",
        "body": (
            human_body
            + "\n\n<!-- missipy:project-activity:v1 -->\n"
            + "Projection ProjectV2\n"
            + "<!-- /missipy:project-activity -->"
        ),
        "html_url": "https://github.com/newicody/projects/issues/42",
        "created_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-01T10:03:00Z",
    }
    event_path = tmp_path / "event.json"
    output_path = tmp_path / "authoritative_request.json"
    event_path.write_text(
        json.dumps({
            "issue": issue,
            "repository": {"full_name": "newicody/projects"},
            "sender": {"login": "operator"},
        }),
        encoding="utf-8",
    )
    monkeypatch.setenv("AUTODOC_EVENT_PATH", str(event_path))
    monkeypatch.setenv("AUTODOC_OUTPUT", str(output_path))
    monkeypatch.setenv("GITHUB_REPOSITORY", "newicody/projects")
    monkeypatch.setenv("GITHUB_RUN_ID", "12345")

    assert module.main() == 0
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(
        (
            "newicody/projects"
            + "42"
            + issue["updated_at"]
            + issue["title"]
            + human_body
        ).encode("utf-8")
    ).hexdigest()[:16]
    assert payload["body"] == human_body
    assert payload["request_revision_timestamp"] == issue["updated_at"]
    assert payload["artifact_ref"] == (
        f"github-request:newicody/projects:42:{digest}"
    )

