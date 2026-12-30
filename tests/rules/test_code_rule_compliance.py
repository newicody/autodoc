from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
INTERNAL_ROOTS = {
    "visualization",
    "context",
    "contracts",
    "experts",
    "inference",
    "kernel",
    "observability",
    "policy",
    "runtime",
    "tools",
}
STD_LIB = set(sys.stdlib_module_names) | {"__future__"}
OPTIONAL_EXTERNAL_IMPORT_SITES: dict[str, set[str]] = {
    # OpenVINO integration is allowed only in the explicit runtime module.
    # The contract/backend layers must keep working without importing openvino.
    "openvino": {"src/inference/openvino_runtime.py"},
    # NumPy is only used as an optional adapter at the OpenVINO boundary.
    "numpy": {"src/inference/openvino_runtime.py"},
    # Transformers is loaded lazily by the explicit tokenizer and GenAI adapters.
    "transformers": {
        "src/inference/transformers_tokenizer.py",
        "src/inference/openvino_genai_runtime.py",
    },
    # OpenVINO GenAI is confined to its explicit optional runtime adapter.
    "openvino_genai": {"src/inference/openvino_genai_runtime.py"},
    # ConfigObj is loaded lazily by the configuration readers that require INI parsing.
    "configobj": {
        "src/context/configured_laboratory_component_0289.py",
        "src/context/application_configuration_0293.py",
        "src/context/prod_server_ini_validation_0241.py",
        "src/context/scheduler_runtime_configuration_0287.py",
    },
}


def python_sources() -> list[Path]:
    return sorted(
        p
        for p in SRC.rglob("*.py")
        if "__pycache__" not in p.parts
    )


def parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def imported_roots(tree: ast.Module) -> list[str]:
    roots: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.extend(alias.name.split(".", 1)[0] for alias in node.names)
        elif (
            isinstance(node, ast.ImportFrom)
            and node.module
            and node.level == 0
        ):
            roots.append(node.module.split(".", 1)[0])
    return roots


def test_stdlib_first_no_unapproved_external_imports() -> None:
    errors: list[str] = []

    for path in python_sources():
        rel = relative(path)
        for root in imported_roots(parse(path)):
            if root in STD_LIB or root in INTERNAL_ROOTS:
                continue
            allowed_sites = OPTIONAL_EXTERNAL_IMPORT_SITES.get(root, set())
            if rel not in allowed_sites:
                errors.append(f"{rel}: unapproved external import {root!r}")

    assert errors == []


def test_contract_dataclasses_are_frozen() -> None:
    errors: list[str] = []

    for path in sorted((SRC / "contracts").rglob("*.py")):
        tree = parse(path)
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            for decorator in node.decorator_list:
                is_dataclass = False
                frozen = False
                if isinstance(decorator, ast.Call) and getattr(decorator.func, "id", None) == "dataclass":
                    is_dataclass = True
                    for keyword in decorator.keywords:
                        if keyword.arg == "frozen" and isinstance(keyword.value, ast.Constant):
                            frozen = keyword.value.value is True
                elif getattr(decorator, "id", None) == "dataclass":
                    is_dataclass = True

                if is_dataclass and not frozen:
                    errors.append(f"{relative(path)}:{node.name} dataclass must be frozen")

    assert errors == []


def test_scheduler_has_no_domain_backend_imports() -> None:
    scheduler = SRC / "kernel" / "scheduler.py"
    imported = set(imported_roots(parse(scheduler)))
    forbidden = {
        "experts",
        "inference",
        "observability",
        "qdrant",
        "sqlite",
        "storage",
    }
    assert sorted(imported & forbidden) == []


def test_openvino_runtime_is_not_imported_before_runtime_phase() -> None:
    errors: list[str] = []

    for path in python_sources():
        rel = relative(path)
        for root in imported_roots(parse(path)):
            if root != "openvino":
                continue
            if rel not in OPTIONAL_EXTERNAL_IMPORT_SITES["openvino"]:
                errors.append(f"{rel}: openvino import must stay isolated in explicit runtime module")

    assert errors == []

def test_eventbus_is_canonical_cellular_transport_and_observation_surface() -> None:
    rule = (ROOT / "doc/history/code-rules/code_rule.md").read_text(encoding="utf-8")
    event_bus = (SRC / "kernel" / "event_bus.py").read_text(encoding="utf-8")
    scheduler = (SRC / "kernel" / "scheduler.py").read_text(encoding="utf-8")

    assert "Addendum — EventBus canonique et autorité d'orchestration du Scheduler" in rule
    assert "bus cellulaire local canonique" in rule
    assert "supersédées par cet addendum" in rule
    assert "def subscribe_component(" in event_bus
    assert "async def publish(" in event_bus
    assert "def subscribe(" in event_bus
    assert "self.policy_engine.decide(event" in scheduler
    assert "await self.queue.put(" in scheduler
    assert "event.priority" in scheduler
    assert "event" in scheduler


def test_historical_eventbus_statements_do_not_reintroduce_observation_only_contract() -> None:
    rule = (ROOT / "doc" / "history" / "code-rules" / "code_rule.md").read_text(
        encoding="utf-8"
    )

    assert "L'EventBus est le chemin d'observation et ne commande pas les composants." not in rule
    assert "Il reste le canal d'observation pour la télémétrie, le recorder et le replay." not in rule
    assert "L'EventBus assure le transport cellulaire local canonique et l'observation" in rule
    assert "Il assure la livraison des messages cellulaires ainsi que leur observation" in rule


def test_component_contract_matches_scheduler_and_cellular_runtime() -> None:
    rule = (ROOT / "doc/history/code-rules/code_rule.md").read_text(encoding="utf-8")
    component = (SRC / "contracts" / "component.py").read_text(encoding="utf-8")
    proxy = (SRC / "runtime" / "component.py").read_text(encoding="utf-8")
    proxy_base = (SRC / "runtime" / "component_proxy_base.py").read_text(encoding="utf-8")
    _event_bus = (SRC / "kernel" / "event_bus.py").read_text(encoding="utf-8")
    scheduler = (SRC / "kernel" / "scheduler.py").read_text(encoding="utf-8")

    assert "Les demandes d'exécution transitent par des événements soumis au Scheduler central" in rule
    assert "messages cellulaires entre composants transitent par l'EventBus canonique" in rule
    assert "async def initialize(" in component
    assert "def tick(" in component
    assert "async def context(" in component
    assert "subscribe_component(" in proxy_base
    assert "await self.scheduler.emit(event, data_blocks=supplied)" in proxy_base
    assert "on_cell_message" in proxy
    assert "await self.scheduler.event_bus.reply(" in proxy_base
    assert "self.policy_engine.decide(event" in scheduler
    assert "await self.queue.put(" in scheduler

def test_report_writes_use_shared_atomic_contract_layer() -> None:
    rule = (ROOT / "doc/history/code-rules/code_rule.md").read_text(encoding="utf-8")
    writer = (SRC / "contracts" / "report_io.py").read_text(encoding="utf-8")
    compatibility = (SRC / "inference" / "report_io.py").read_text(encoding="utf-8")

    assert "contracts.report_io" in rule
    assert "tempfile.NamedTemporaryFile" in writer or "NamedTemporaryFile" in writer
    assert "temp_path.replace(target)" in writer
    assert "temp_path.unlink(missing_ok=True)" in writer
    assert "from contracts.report_io import" in compatibility
