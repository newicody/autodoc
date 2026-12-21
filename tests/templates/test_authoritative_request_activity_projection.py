from __future__ import annotations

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
