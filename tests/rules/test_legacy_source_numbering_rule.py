from __future__ import annotations

import re
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
ACTIVE_DOCUMENTS = (
    REPOSITORY_ROOT / "doc/ROADMAP.md",
    REPOSITORY_ROOT / "doc/architecture/WORKSPACE_SERIALIZATION_AND_CONTEXT_FLOW.md",
)


def test_active_workspace_sources_do_not_reuse_legacy_029x_step_labels() -> None:
    for path in ACTIVE_DOCUMENTS:
        content = path.read_text(encoding="utf-8")
        assert re.search(r"(?m)^#{1,6}\s+.*\b029\d(?:-[A-Z])?\b", content) is None
        assert re.search(r"\b029\d-[A-Z]\b", content) is None
