from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _module(relative_path: str) -> ast.Module:
    source = (ROOT / relative_path).read_text(encoding="utf-8")
    return ast.parse(source)


def _import_modules(module: ast.Module) -> set[str]:
    imported: set[str] = set()
    for node in ast.walk(module):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    return imported


def _function(module: ast.Module, name: str) -> ast.FunctionDef | ast.AsyncFunctionDef:
    for node in ast.walk(module):
        if (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == name
        ):
            return node
    raise AssertionError(f"function not found: {name}")


def _class_function(
    module: ast.Module,
    class_name: str,
    function_name: str,
) -> ast.FunctionDef | ast.AsyncFunctionDef:
    for node in module.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for member in node.body:
                if (
                    isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and member.name == function_name
                ):
                    return member
    raise AssertionError(f"{class_name}.{function_name} not found")


def test_policy_engine_is_independent_of_eventbus_and_memfd() -> None:
    imports = _import_modules(_module("src/policy/engine.py"))

    assert not any("event_bus" in module for module in imports)
    assert not any("memfd" in module for module in imports)


def test_priority_queue_is_bus_independent_but_retains_memfd_blocks() -> None:
    module = _module("src/kernel/queue.py")
    imports = _import_modules(module)

    assert not any("event_bus" in imported for imported in imports)
    assert "runtime.memfd_data_block" in imports
    assert _function(module, "get_with_data")


def test_scheduler_keeps_service_requests_distinct_from_queued_dispatch() -> None:
    module = _module("src/kernel/scheduler.py")
    request_cell = ast.unparse(_function(module, "request_cell"))
    emit = ast.unparse(_function(module, "emit"))

    assert "self.policy_engine.decide" in request_cell
    assert "self.event_bus.publish" in request_cell
    assert "self.queue.put" not in request_cell
    assert "self.emit(" not in request_cell

    assert "self.policy_engine.decide" in emit
    assert "self.queue.put" in emit


def test_direct_component_memfd_access_remains_opt_in() -> None:
    module = _module("src/runtime/component_proxy_base.py")
    initializer = ast.unparse(
        _class_function(module, "ComponentProxyBase", "__init__")
    )

    assert "bind_data_blocks_access" in initializer
    assert "if callable(bind_data_blocks)" in initializer
