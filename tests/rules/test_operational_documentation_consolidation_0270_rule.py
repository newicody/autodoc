from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
DOC_README = ROOT / "doc/README.md"
CONTRACT = ROOT / "doc/DEVELOPMENT_CONTRACT.md"
LAYERS = ROOT / "doc/history/legacy-root/ARCHITECTURE_LAYERS.md"
CURRENT = ROOT / "doc/history/architecture/CURRENT_ARCHITECTURE_STATE_0154.md"
DECISION = ROOT / "doc/history/architecture/OPERATIONAL_DOCUMENTATION_CONSOLIDATION_0270.md"
GLOBAL = ROOT / "doc/architecture/current/00_global.dot"
PHASE_GRAPH = ROOT / "doc/history/docs/architecture/runtime/270_operational_documentation_consolidation.dot"
RULE = ROOT / "doc/history/code-rules/0270_operational_documentation_consolidation_rule.md"
MANIFEST = ROOT / "doc/history/manifests/MANIFEST_0270_OPERATIONAL_DOCUMENTATION_CONSOLIDATION_CHANGED_FILES.md"

CHAIN = "0260 -> 0261 -> 0262 -> 0263 -> 0264 -> 0265 -> 0266 -> 0267 -> 0268 -> 0269"


def test_current_entrypoints_expose_the_0260_0269_baseline() -> None:
    readme = README.read_text(encoding="utf-8")
    doc_readme = DOC_README.read_text(encoding="utf-8")
    layers = LAYERS.read_text(encoding="utf-8")
    current = CURRENT.read_text(encoding="utf-8")
    decision = DECISION.read_text(encoding="utf-8")
    contract = CONTRACT.read_text(encoding="utf-8")

    assert "## Documentation" in readme
    assert "Parcours et documents de référence" in doc_readme
    assert "Current operational baseline — 0270" in layers
    assert "canonical index refreshed by 0270" in current
    assert CHAIN in decision
    assert "EventBus est le transport cellulaire canonique" in contract


def test_authority_boundaries_are_locked_in_current_docs() -> None:
    combined = "\n".join(
        path.read_text(encoding="utf-8")
        for path in (README, DOC_README, CONTRACT)
    )

    assert "Scheduler = sole task orchestration/admission authority" in combined
    assert "PostgreSQL = durable business-state authority" in combined
    assert "Qdrant = reconstructible vector projection and recall" in combined
    assert "EventBus = cellular message transport + passive observation" in combined
    assert "publication distante n'est pas activée par cette composition." in combined
    assert "OpenRC démarre le service principal" in combined


def test_master_graph_contains_the_current_architecture() -> None:
    text = GLOBAL.read_text(encoding="utf-8")

    for token in (
        "Scheduler [label=",
        "PostgreSQL [label=",
        "OpenVINO_E5 [label=",
        "Qdrant [label=",
        "EventBus [label=",
        "CellLensBridge [label=",
        "Dispatcher -> EventBus",
    ):
        assert token in text


def test_phase_graph_and_manifest_are_documentation_only() -> None:
    graph = PHASE_GRAPH.read_text(encoding="utf-8")
    manifest = MANIFEST.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    assert "0260..0269" in graph
    assert "No source, tool, Scheduler, handler, adapter or runtime file is changed" in manifest
    assert "new runtime module" in rule
    assert "new RuntimeManager or Orchestrator" in rule
    assert "no non-stdlib dependency" in rule


def test_0270_preserves_stable_readme_and_0154_compatibility_contracts() -> None:
    readme = README.read_text(encoding="utf-8")
    doc_readme = DOC_README.read_text(encoding="utf-8")
    current = CURRENT.read_text(encoding="utf-8")

    for section in ("## Documentation", "## Architectural invariants"):
        assert section in readme

    for section in (
        "## Parcours et documents de référence",
        "## Architecture impliquée dans le parcours",
        "## Autorité et statut des informations",
    ):
        assert section in doc_readme

    for phrase in (
        "SQL owns durable context",
        "Qdrant owns recall projections",
        "OpenVINO/E5 owns vector generation",
        "RouteProxy owns fast frames",
        "DbApiSqlContextStore.upsert_record",
        "AUTODOC_SQL_CONTEXT_DB",
    ):
        assert phrase in current

    assert "Scheduler.run(" not in current
