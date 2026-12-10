#!/usr/bin/env python3
"""Realign test path references with the consolidated documentation tree.

The migration changes only path expressions and direct file-reader arguments in
Python tests. It does not rewrite historical paths embedded as manifest data or
assertion tokens.
"""

from __future__ import annotations

import argparse
import ast
from collections import defaultdict
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]

# These names occur more than once in the repository. The test families below
# inspect historical deliverables, so their references must stay in history.
AMBIGUOUS_PATHS = {
    "doc/docs/architecture/00_global.dot":
        "doc/history/docs/architecture/00_global.dot",
    "doc/architecture/GITHUB_RESEARCH_LOVE_END_TO_END_ACCEPTANCE_0287_R16_R50.md":
        "doc/history/architecture/GITHUB_RESEARCH_LOVE_END_TO_END_ACCEPTANCE_0287_R16_R50.md",
    "doc/architecture/PHASE0287_R7_R8_R3_QDRANT_CANONICAL_PROFILE_REPORT.md":
        "doc/history/architecture/PHASE0287_R7_R8_R3_QDRANT_CANONICAL_PROFILE_REPORT.md",
    "doc/architecture/QDRANT_CANONICAL_PROFILE_0287_R7_R8_R3.md":
        "doc/history/architecture/QDRANT_CANONICAL_PROFILE_0287_R7_R8_R3.md",
}


def _documentation_files() -> dict[str, list[str]]:
    candidates: dict[str, list[str]] = defaultdict(list)
    for surface in (ROOT / "doc", ROOT / "patch"):
        if not surface.exists():
            continue
        for path in surface.rglob("*"):
            if path.is_file():
                relative = path.relative_to(ROOT).as_posix()
                candidates[path.name].append(relative)
    return candidates


def _resolve_path(old_path: str, candidates: dict[str, list[str]]) -> str | None:
    normalized = PurePosixPath(old_path).as_posix()
    explicit = AMBIGUOUS_PATHS.get(normalized)
    if explicit is not None and (ROOT / explicit).is_file():
        return explicit

    if (ROOT / normalized).is_file():
        return normalized

    matches = candidates.get(PurePosixPath(normalized).name, [])
    if len(matches) == 1:
        return matches[0]

    # When a historical artifact has one archived copy and one working copy,
    # rule tests should read the archive unless an explicit mapping says
    # otherwise. Never select a patch workspace as a substitute for history.
    historical = [
        item for item in matches
        if item.startswith("doc/history/")
    ]
    if len(historical) == 1 and normalized.startswith("doc/"):
        return historical[0]
    return None


def _flatten_path_expression(node: ast.expr) -> list[ast.expr]:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return _flatten_path_expression(node.left) + _flatten_path_expression(node.right)
    return [node]


def _path_from_string_parts(parts: list[ast.expr]) -> tuple[ast.expr, str] | None:
    if len(parts) < 2:
        return None
    components = [
        part.value
        for part in parts[1:]
        if isinstance(part, ast.Constant) and isinstance(part.value, str)
    ]
    if len(components) != len(parts) - 1:
        return None
    if len(components) == 1 and "/" in components[0]:
        relative = PurePosixPath(components[0]).as_posix()
    else:
        relative = PurePosixPath(*components).as_posix()
    if not relative.startswith("doc/") or not PurePosixPath(relative).suffix:
        return None
    return parts[0], relative


def _line_offsets(source: bytes) -> list[int]:
    offsets = [0]
    for index, value in enumerate(source):
        if value == 10:
            offsets.append(index + 1)
    return offsets


def _span(node: ast.expr, offsets: list[int]) -> tuple[int, int]:
    assert node.lineno is not None and node.col_offset is not None
    assert node.end_lineno is not None and node.end_col_offset is not None
    start = offsets[node.lineno - 1] + node.col_offset
    end = offsets[node.end_lineno - 1] + node.end_col_offset
    return start, end


def _is_repository_root(base: ast.AST) -> bool:
    """Return whether a path expression is explicitly rooted at this checkout."""
    return isinstance(base, ast.Name) and base.id == "ROOT"


def _is_source_only_svg(old_path: str) -> bool:
    """Keep absent SVG paths when their corresponding DOT source is present."""
    path = ROOT / old_path
    return (
        path.suffix.lower() == ".svg"
        and not path.exists()
        and path.with_suffix(".dot").is_file()
    )


def _is_negative_existence_check(
    node: ast.AST,
    parents: dict[ast.AST, ast.AST],
) -> bool:
    """Ignore paths whose absence is the behavior asserted by the test."""
    access = parents.get(node)
    if not (
        isinstance(access, ast.Attribute)
        and access.value is node
        and access.attr in {"exists", "is_file"}
    ):
        return False
    call = parents.get(access)
    assertion = parents.get(call) if call is not None else None
    if isinstance(assertion, ast.UnaryOp) and isinstance(assertion.op, ast.Not):
        return True
    if (
        isinstance(assertion, ast.Compare)
        and len(assertion.ops) == 1
        and isinstance(assertion.ops[0], (ast.Eq, ast.Is))
        and len(assertion.comparators) == 1
        and isinstance(assertion.comparators[0], ast.Constant)
        and assertion.comparators[0].value is False
    ):
        return True
    return False


def _collect_replacements(
    source_text: str,
    candidates: dict[str, list[str]],
) -> tuple[list[tuple[int, int, bytes]], int]:
    tree = ast.parse(source_text)
    source = source_text.encode("utf-8")
    offsets = _line_offsets(source)
    parents = {
        child: parent
        for parent in ast.walk(tree)
        for child in ast.iter_child_nodes(parent)
    }
    replacements: dict[tuple[int, int], bytes] = {}
    unresolved = 0

    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            parsed = _path_from_string_parts(_flatten_path_expression(node))
            if parsed is None:
                continue
            base, old_path = parsed
            # Fixture paths (tmp_path, repo, etc.) are not paths in this
            # checkout. Negative existence assertions intentionally describe
            # artifacts that must remain absent, such as source-only SVGs.
            if (
                not _is_repository_root(base)
                or _is_negative_existence_check(node, parents)
                or _is_source_only_svg(old_path)
            ):
                continue
            if (ROOT / old_path).is_file():
                continue
            new_path = _resolve_path(old_path, candidates)
            if new_path is None:
                unresolved += 1
                continue
            base_source = ast.get_source_segment(source_text, base)
            if base_source is None:
                continue
            expression = base_source + "".join(
                f" / {part!r}" for part in PurePosixPath(new_path).parts
            )
            replacements[_span(node, offsets)] = expression.encode("utf-8")

        elif isinstance(node, ast.Call) and node.args:
            function_name = (
                node.func.id if isinstance(node.func, ast.Name) else ""
            )
            if function_name not in {"_read", "open", "Path"}:
                continue
            # A bare Path(...) is often a fixture value or a path-classifier
            # input, not a read from the repository. Only migrate it when it
            # is immediately used to read/open a file.
            if function_name == "Path":
                parent = parents.get(node)
                if not (
                    isinstance(parent, ast.Attribute)
                    and parent.value is node
                    and parent.attr in {"read_text", "open"}
                ):
                    continue
            if _is_negative_existence_check(node, parents):
                continue
            argument = node.args[0]
            if not isinstance(argument, ast.Constant) or not isinstance(argument.value, str):
                continue
            old_path = PurePosixPath(argument.value).as_posix()
            if not old_path.startswith("doc/") or not PurePosixPath(old_path).suffix or (ROOT / old_path).is_file():
                continue
            new_path = _resolve_path(old_path, candidates)
            if new_path is None:
                unresolved += 1
                continue
            replacements[_span(argument, offsets)] = repr(new_path).encode("utf-8")

    ordered = [
        (start, end, value)
        for (start, end), value in sorted(
            replacements.items(), key=lambda item: item[0][0], reverse=True
        )
    ]
    return ordered, unresolved


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report the migration without writing files",
    )
    args = parser.parse_args()

    candidates = _documentation_files()
    changed_files = 0
    replacement_count = 0
    unresolved_count = 0

    for test_file in sorted((ROOT / "tests").rglob("*.py")):
        original = test_file.read_text(encoding="utf-8")
        try:
            replacements, unresolved = _collect_replacements(original, candidates)
        except SyntaxError:
            continue
        unresolved_count += unresolved
        if not replacements:
            continue

        updated = original.encode("utf-8")
        for start, end, value in replacements:
            updated = updated[:start] + value + updated[end:]

        if updated == original.encode("utf-8"):
            continue
        changed_files += 1
        replacement_count += len(replacements)
        if not args.dry_run:
            test_file.write_bytes(updated)

    mode = "would update" if args.dry_run else "updated"
    print(
        f"{mode} {changed_files} test files; "
        f"{replacement_count} path references; "
        f"{unresolved_count} unresolved references"
    )
    return 0 if unresolved_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
