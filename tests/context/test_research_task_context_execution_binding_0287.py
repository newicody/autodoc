from __future__ import annotations

from types import SimpleNamespace

import pytest

from context.github_research_love_canonical_ready_task_binding_0287 import (
    GitHubResearchLoveCanonicalReadyTaskBindingError,
    _research_context_sources,
)


def _task(*refs: str) -> SimpleNamespace:
    return SimpleNamespace(context_refs=tuple(sorted(refs)))


def test_references_context_scientifique_sont_extraites_du_contrat_tache() -> None:
    task = _task(
        "research-scientist:ada",
        "research-project-snapshot:project-cycle",
        "research-campaign:campaign-a",
        "research-experiment:experiment-a",
        "context-relation:campaign-relation",
        "context-relation:experiment-relation",
        "laboratory:physics",
        "component:laboratory-physics",
        "component-capability:salome-mesh",
        "research-operation:mesh",
        "research-operation:solve",
    )

    sources = _research_context_sources(task)

    assert sources is not None
    assert sources.scientist_ref == "research-scientist:ada"
    assert sources.project_snapshot_ref == "research-project-snapshot:project-cycle"
    assert sources.relation_refs == (
        "context-relation:campaign-relation",
        "context-relation:experiment-relation",
    )
    assert sources.required_operations == ("mesh", "solve")
    assert sources.laboratory_component_ref == "component:laboratory-physics"


def test_references_partielles_refusees_sans_inventer_une_source() -> None:
    with pytest.raises(
        GitHubResearchLoveCanonicalReadyTaskBindingError,
        match="relations hiérarchiques",
    ):
        _research_context_sources(
            _task(
                "research-scientist:ada",
                "research-project-snapshot:project-cycle",
                "research-campaign:campaign-a",
                "research-experiment:experiment-a",
                "context-relation:only-one",
                "laboratory:physics",
                "component:laboratory-physics",
                "component-capability:salome-mesh",
                "research-operation:mesh",
            )
        )


def test_tache_non_scientifique_ne_force_pas_un_manifeste() -> None:
    assert _research_context_sources(
        _task("github-frame:newicody/autodoc/issues/79", "work-package:task")
    ) is None
