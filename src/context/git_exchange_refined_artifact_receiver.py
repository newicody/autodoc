"""Validate a Copilot refinement envelope and submit it to the Scheduler.

This intake performs no research assessment, persistence, inference, or
laboratory dispatch. The Scheduler owns all subsequent decisions.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from contracts.event import Event, EventType
from contracts.git_artifact_exchange import validate_git_exchange_artifact


class GitExchangeRefinedArtifactReceiver:
    """Submit verified refined envelopes through the Scheduler route event."""

    def __init__(self, *, repository: str) -> None:
        if not isinstance(repository, str) or not repository.strip():
            raise ValueError("repository must be non-empty")
        self.repository = repository.strip()
        self.cell_access: Any | None = None

    def bind_cell_access(self, cell_access: Any) -> None:
        if not callable(getattr(cell_access, "emit_event", None)):
            raise TypeError("cell_access must expose emit_event()")
        if self.cell_access is not None:
            raise RuntimeError("refined receiver cell access is already bound")
        self.cell_access = cell_access

    async def __call__(self, artifact: Mapping[str, Any]) -> None:
        validated = validate_git_exchange_artifact(artifact)
        if validated.get("repository") != self.repository:
            raise ValueError("refined artifact repository mismatch")
        if validated.get("role") != "copilot_refined":
            raise ValueError("artifact role must be copilot_refined")
        created_at = validated.get("created_at")
        if not isinstance(created_at, str):
            raise TypeError("refined artifact created_at must be ISO-8601 UTC")
        try:
            parsed_created_at = datetime.fromisoformat(
                created_at[:-1] + "+00:00" if created_at.endswith("Z") else created_at
            )
        except ValueError as exc:
            raise ValueError("refined artifact created_at must be ISO-8601 UTC") from exc
        if (
            parsed_created_at.tzinfo is None
            or parsed_created_at.utcoffset() != timedelta(0)
        ):
            raise ValueError("refined artifact created_at must be UTC")
        payload = validated.get("payload")
        if not isinstance(payload, Mapping):
            raise TypeError("refined artifact payload must be an object")
        artifact_ref = str(validated["artifact_ref"])
        issue_number = int(validated["issue_number"])
        cycle_ordinal = int(validated["cycle_ordinal"])
        if self.cell_access is None:
            raise RuntimeError("refined receiver cell access is not bound")
        await self.cell_access.emit_event(Event(
            type=EventType.SCHEDULER_ROUTE_REQUEST,
            source="git-exchange.copilot-refined",
            dest="scheduler",
            payload=dict(validated),
            correlation_id=artifact_ref,
            metadata={
                "artifact_ref": artifact_ref,
                "repository": self.repository,
                "issue_number": issue_number,
                "cycle_ordinal": cycle_ordinal,
                "role": "copilot_refined",
            },
        ))
