from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_code_rule_preserves_kernel_identity_and_adds_only_e5_addendum() -> None:
    text = _read("doc/history/code-rules/code_rule.md")

    assert "# Header de recherche / Philosophie du projet" in text
    assert "## Micro-Kernel Coopératif IA" in text
    assert "Aucun composant n'appelle directement un autre composant" in text
    assert "Les demandes d'exécution transitent par des événements soumis au Scheduler central" in text
    assert "Les messages cellulaires entre composants transitent par l'EventBus canonique" in text
    assert "Le Scheduler constitue le cœur du système" in text
    assert "Contrat d'un composant" in text

    assert "Addendum Phase 4.12-r2" in text
    assert "ne remplace pas les règles précédentes" in text
    assert "ne sont pas une exception au style kernel" in text
    assert "futur composant pilotable par événement" in text
    assert "code_rule_review" in text
    assert "Bibliothèques hors bibliothèque standard" in text
    assert "Toute phase qui ajoute une bibliothèque externe doit l'annoncer explicitement" in text

    assert "Outillage CLI hors kernel" not in text


def test_phase_4_12_report_uses_the_stable_code_rule_review_fields() -> None:
    report = _read("doc/history/reports/phase4/PHASE4_12_TEST_REPORT.md")

    assert "code_rule_review: done" in report
    assert "code_rule_update_required: true" in report
    assert "code_rule_reason:" in report


def test_e5_cli_use_cases_do_not_accept_argparse_namespace() -> None:
    corpus_cli = _read("src/inference/e5_corpus_cli.py")
    rebuild_cli = _read("src/inference/e5_rebuild_cli.py")

    assert "async def _build_and_write_corpus(\n    args" not in corpus_cli
    assert "async def _rebuild_candidate(\n    args" not in rebuild_cli
    assert "def _pipeline_config(args" not in corpus_cli
    assert "def _pipeline_config(args" not in rebuild_cli


def test_e5_report_writes_are_centralized() -> None:
    for relative in ("src/inference/e5_corpus_cli.py", "src/inference/e5_rebuild_cli.py"):
        text = _read(relative)
        assert "_write_report_file" not in text
        assert "write_json_report_atomic" in text


def test_e5_contract_module_contains_command_and_policy_dataclasses() -> None:
    text = _read("src/inference/e5_cli_contracts.py")

    for name in (
        "class E5BuildCommand",
        "class E5SearchCommand",
        "class E5RebuildCommand",
        "class E5InspectCommand",
        "class E5SearchPolicy",
        "class E5DiagnosticGatePolicy",
        "class E5SearchValidationPolicy",
    ):
        assert name in text


def test_e5_unified_cli_surface_exists_without_replacing_compatibility_wrappers() -> None:
    tool = _read("tools/e5.py")
    dispatch = _read("src/inference/e5_tool_cli.py")

    assert "e5_tool_main" in tool
    assert "class E5ToolCommand" in dispatch
    assert "class E5ToolDispatchPolicy" in dispatch
    assert "default_e5_tool_dispatch_policy" in dispatch

    for wrapper in (
        "tools/embed_e5.py",
        "tools/rank_e5.py",
        "tools/build_e5_corpus.py",
        "tools/search_e5_corpus.py",
        "tools/rebuild_e5_corpus.py",
        "tools/inspect_e5_corpus.py",
    ):
        assert (ROOT / wrapper).exists()


def test_e5_rank_cli_uses_typed_command_and_policy() -> None:
    rank_cli = _read("src/inference/e5_rank_cli.py")

    assert "class E5RankCommand" in rank_cli
    assert "class E5RankPolicy" in rank_cli
    assert "async def _run_rank_command(" in rank_cli
    assert "limit=command.policy.limit" in rank_cli


def test_e5_embed_cli_uses_typed_command_and_policy() -> None:
    embed_cli = _read("src/inference/e5_cli.py")

    assert "class E5EmbedCommand" in embed_cli
    assert "class E5EmbedPolicy" in embed_cli
    assert "async def _run_embed_command(" in embed_cli
    assert "args: argparse.Namespace" not in embed_cli


def test_e5_context_bundle_extends_search_without_new_cli_script() -> None:
    corpus_cli = _read("src/inference/e5_corpus_cli.py")
    context = _read("src/inference/e5_context_bundle.py")

    assert "--context-file" in corpus_cli
    assert "class E5ContextBundle" in context
    assert "class E5ContextBundleItem" in context
    assert not (ROOT / "tools/context_e5.py").exists()

def test_e5_tool_dispatch_uses_text_stream_and_sequence_contracts() -> None:
    tool = _read("src/inference/e5_tool_cli.py")
    inspect_cli = _read("src/inference/e5_corpus_inspect_cli.py")

    for relative in ("src/inference/e5_cli.py", "src/inference/e5_rank_cli.py"):
        text = _read(relative)
        module = ast.parse(text)
        typing_imports = {
            alias.name
            for node in module.body
            if isinstance(node, ast.ImportFrom) and node.module == "typing"
            for alias in node.names
        }
        assert {"Protocol", "TextIO"} <= typing_imports
        assert "TextIOBase" not in text
        assert "stdout: TextIO" in text
        assert "stderr: TextIO" in text

    assert "stdout: TextIO" in tool
    assert "stderr: TextIO" in tool
    assert "argv: Sequence[str] | None = None" in inspect_cli
    assert "argv: list[str] | tuple[str, ...] | None" not in inspect_cli

def test_e5_pipeline_builder_protocols_are_abstract_contracts() -> None:
    for relative, protocol in (
        ("src/inference/e5_cli.py", "E5PipelineBuilder"),
        ("src/inference/e5_rank_cli.py", "E5RankPipelineBuilder"),
    ):
        module = ast.parse(_read(relative))
        declaration = next(
            node for node in module.body
            if isinstance(node, ast.ClassDef) and node.name == protocol
        )
        call = next(
            node for node in declaration.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "__call__"
        )
        assert call.returns is not None
        assert ast.unparse(call.returns) == "MultilingualE5SmallPipelineBundle"
        assert any(
            isinstance(statement, ast.Expr)
            and isinstance(statement.value, ast.Constant)
            and statement.value.value is Ellipsis
            for statement in call.body
        )
