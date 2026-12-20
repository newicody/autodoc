from __future__ import annotations

import re
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
ACTIVE_DOCUMENTS = (
    REPOSITORY_ROOT / "doc/ROADMAP.md",
    REPOSITORY_ROOT / "doc/architecture/WORKSPACE_SERIALIZATION_AND_CONTEXT_FLOW.md",
    REPOSITORY_ROOT
    / "doc/architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md",
)


def test_active_workspace_sources_do_not_reuse_legacy_029x_step_labels() -> None:
    for path in ACTIVE_DOCUMENTS:
        content = path.read_text(encoding="utf-8")
        assert re.search(r"(?m)^#{1,6}\s+.*\b029\d(?:-[A-Z])?\b", content) is None
        assert re.search(r"\b029\d-[A-Z]\b", content) is None



def test_minimum_service_plan_precedes_functional_expansion() -> None:
    plan_path = (
        REPOSITORY_ROOT
        / "doc/architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md"
    )
    plan = plan_path.read_text(encoding="utf-8")
    roadmap = (REPOSITORY_ROOT / "doc/ROADMAP.md").read_text(encoding="utf-8")

    assert "## Phase 1 — Finalisation fonctionnelle" in plan
    assert "## Phase 2 — Extension fonctionnelle" in plan
    assert "### 1.6 Porte d'acceptation de la phase 1" in plan
    assert (
        "### 2.2 Intégrer l'arbre hiérarchique et la pondération des composants"
        in plan
    )
    assert "### 2.3 Ajouter les statistiques par composant" in plan
    assert "### 2.4 Étendre les composants et les laboratoires" in plan
    assert (
        "### 2.5 Étendre la mémoire sémantique et l'évolution LLM/E5" in plan
    )
    assert "FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md" in roadmap
    assert "une requête complète basique" in roadmap
