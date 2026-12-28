from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/local_process_component_0289.py"
PROXY = ROOT / "src/runtime/component_proxy_base.py"
ARCH = ROOT / "doc/architecture/LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md"
RULE = ROOT / "doc/history/code-rules/0289_local_process_shared_component_callers_rule.md"


def test_local_process_is_a_shared_cell_service_with_explicit_callers() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    proxy = PROXY.read_text(encoding="utf-8")
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    for token in (
        'parent_component_ref: str = "component:poubelle"',
        "allowed_caller_component_refs",
        "event.source not in self.allowed_caller_component_refs",
        'event.metadata.get("caller_component_ref") != event.source',
        "LocalProcessRequest.from_mapping",
    ):
        assert token in source
    assert "placement.parent_component_ref != self.name" not in proxy
    assert 'if destination == "component:local-process":' in proxy
    for token in (
        "Service cellulaire de sous-processus local partagé",
        "Poubelle en est le consommateur principal",
        "GitExchange est un appelant additionnel",
        "allowed_caller_component_refs",
        "opérations restent typées et allowlistées",
    ):
        assert token in architecture
    for token in (
        "plusieurs composants",
        "parent_component_ref",
        "caller_execution_ref",
        "un exécutable",
        "Poubelle",
        "GitExchange est un appelant additionnel",
    ):
        assert token in rule
