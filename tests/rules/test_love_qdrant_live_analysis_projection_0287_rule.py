from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import cast

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/love_qdrant_live_analysis_projection_0287.py"

import context.love_qdrant_live_analysis_projection_0287 as module


def test_projection_port_delegates_reference_only_readback(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        module,
        "AsyncEmbeddingPipeline",
        object,
    )
    monkeypatch.setattr(
        module,
        "NamedHybridProjectionWriter",
        object,
    )

    observed: list[tuple[str, str]] = []
    writer = SimpleNamespace(
        read_named_reference_point=lambda **kwargs: (
            observed.append(
                (
                    kwargs["collection_name"],
                    kwargs["point_id"],
                )
            )
            or SimpleNamespace(payload={"sql_ref": "context-object:test"})
        ),
        upsert_named_hybrid_point=lambda **kwargs: None,
    )
    port = module.LoveQdrantLiveAnalysisProjection(
        pipeline=cast(module.AsyncEmbeddingPipeline, object()),
        writer=cast(module.NamedHybridProjectionWriter, writer),
    )

    result = port.read_named_reference_point(
        collection_name="autodoc_context_e5_384_hybrid_v1",
        point_id="qdrant-point:test",
    )

    assert observed == [
        (
            "autodoc_context_e5_384_hybrid_v1",
            "qdrant-point:test",
        )
    ]
    assert result is not None
    payload = getattr(result, "payload", None)
    assert isinstance(payload, Mapping)
    assert payload["sql_ref"] == "context-object:test"



def test_live_projection_uses_typed_canonical_ports() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    assert "event_bus: EventBus | None = None" in text
    assert "await event_bus.publish(" in text
    assert "def _default_receipt_factory(" in text
    assert "projection: VectorProjectionMetadata" in text
    assert "qdrant_write_performed: bool" in text
    assert "LoveAnalysisProjectionReceipt(**kwargs)" not in text
