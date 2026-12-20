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


def test_specialist_memory_spaces_keep_ownership_and_projection_boundaries() -> None:
    contract = (
        REPOSITORY_ROOT / "src/contracts/specialist_memory_space.py"
    ).read_text(encoding="utf-8")
    qdrant_component = (
        REPOSITORY_ROOT / "src/context/specialist_memory_qdrant_component.py"
    ).read_text(encoding="utf-8")
    qdrant_client = (
        REPOSITORY_ROOT / "src/context/specialist_memory_qdrant_cell_client.py"
    ).read_text(encoding="utf-8")
    semantic = (
        REPOSITORY_ROOT / "doc/architecture/SPECIALIST_SEMANTIC_MEMORY.md"
    ).read_text(encoding="utf-8")
    workspace = (
        REPOSITORY_ROOT
        / "doc/architecture/WORKSPACE_SERIALIZATION_AND_CONTEXT_FLOW.md"
    ).read_text(encoding="utf-8")
    plan = (
        REPOSITORY_ROOT
        / "doc/architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md"
    ).read_text(encoding="utf-8")

    for token in (
        "class SpecialistMemorySpace",
        'MemorySpaceScope = Literal["personal", "project", "shared"]',
        "owner_specialist_ref",
        "member_specialist_refs",
        "def point_metadata_for",
        "def recall_filter_items_for",
        "def recall_filter_any_items_for",
        "def authorization_context_for",
        "profile_refs",
        "embedding_space_ref",
    ):
        assert token in contract

    for token in (
        "class SpecialistMemoryQdrantComponent",
        "SpecialistMemoryScopeAuthorizer",
        "memory_access_context",
        "payload_any_filters",
        "CELL_MESSAGE",
        "DataHandle",
    ):
        assert token in qdrant_component

    for token in (
        "class SpecialistMemoryQdrantCellClient",
        "request_cell(",
        "SPECIALIST_MEMORY_QDRANT_COMPONENT_REF",
        "memory_space_access",
        "data_blocks.release",
    ):
        assert token in qdrant_client

    for token in (
        "`SpecialistMemorySpace`",
        "`owner_specialist_ref`",
        "`memory_space_ref`",
        "`access_policy_refs`",
        "Ces filtres ne constituent pas une frontière d'autorisation",
        "`match.any`",
        "`SpecialistMemoryScopeAuthorizer`",
        "`DataHandle`/memfd",
    ):
        assert token in semantic

    for token in (
        "arbre de possession",
        "`SpecialistMemorySpace`",
        "CELL_MESSAGE",
        "DataHandle",
        "Qdrant",
        "PostgreSQL",
        "`match.any`",
        "réinjectés après reprise",
    ):
        assert token in workspace

    assert "un `SpecialistMemorySpace` de portée" in plan
    assert "aux portées `project` et `shared`" in plan


def test_specialist_inference_layers_and_context_ownership_remain_distinct() -> None:
    plan = (
        REPOSITORY_ROOT
        / "doc/architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md"
    ).read_text(encoding="utf-8")
    inference = (
        REPOSITORY_ROOT / "doc/architecture/SPECIALIST_SEMANTIC_MEMORY.md"
    ).read_text(encoding="utf-8")
    workspace = (
        REPOSITORY_ROOT
        / "doc/architecture/WORKSPACE_SERIALIZATION_AND_CONTEXT_FLOW.md"
    ).read_text(encoding="utf-8")
    component_model = (
        REPOSITORY_ROOT
        / "doc/architecture/COMPONENT_LABORATORY_SPECIALIST_MODEL.md"
    ).read_text(encoding="utf-8")

    for token in (
        "OpenVINO Runtime exécute les modèles E5 compatibles",
        "OpenVINO GenAI fournit",
        "multilingual-e5-small reste un modèle",
        "`RealOpenVINORuntime`",
        "`BackendRegistry`",
        "`ComponentProxy`",
        "CELL_MESSAGE",
        "DataHandle/memfd",
        "sans boucle asyncio imbriquée",
    ):
        assert token in plan

    for token in (
        "### Séparation des couches d'inférence",
        "**OpenVINO Runtime**",
        "**OpenVINO GenAI**",
        "**multilingual-e5-small**",
        "`SpecialistE5Profile`",
        "`RealOpenVINORuntime`",
        "ne sont pas comparés comme s'ils étaient calibrés",
        "ne déclenche une admission Scheduler",
    ):
        assert token in inference

    for token in (
        "### Articulation des cinq contextes",
        "**contexte projet**",
        "**contexte de travail**",
        "**mémoire scientifique**",
        "**contexte de communication**",
        "**contexte d'exécution**",
        "`work_package_ref`",
        "`PortableSpecialistDescriptor.specialist_ref`",
        "`ResearchScientist.scientist_ref`",
        "leur association doit être fournie et vérifiée explicitement",
    ):
        assert token in workspace

    for token in (
        "### Capacités d'inférence et responsabilité des spécialistes",
        "ne deviennent ni des spécialistes, ni des laboratoires",
        "opérations distinctes d'embedding et de génération",
        "Le spécialiste conserve la responsabilité métier",
    ):
        assert token in component_model
