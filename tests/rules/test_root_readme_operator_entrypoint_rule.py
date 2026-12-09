from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_root_readme_is_operator_entrypoint() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    for section in (
        "# Autodoc / MissiPy",
        "## Documentation",
        "## Architectural invariants",
    ):
        assert section in readme


def test_root_readme_documents_local_first_boundary() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "local-first research and context system" in readme
    assert "canonical Scheduler remains the only authority for task admission and orchestration" in readme
    assert "GitHub Actions / Projects = external workflow and projection surfaces" in readme


def test_root_readme_documents_embedding_boundary() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "OpenVINO / multilingual-e5-small = canonical 384-D E5 embeddings" in readme
    assert "Qdrant = reconstructible vector projection and recall" in readme


def test_root_readme_is_not_a_phase_changelog_dump() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "Patch reports, phase documents, manifests and superseded architecture diagrams have been preserved under [doc/history/]" in readme
    assert "# Changelog" not in readme
    assert "Phase 6.1-r1" not in readme
