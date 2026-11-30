"""Receive and retain a verified Copilot refinement envelope in memory.

This stage intentionally performs no research assessment, Scheduler admission,
persistence, inference, or laboratory dispatch. The Scheduler integration is a
later architectural step.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from contracts.git_artifact_exchange import validate_git_exchange_artifact


class GitExchangeRefinedArtifactReceiver:
    """Keep the latest verified refined envelopes available to the application."""

    def __init__(self, *, repository: str) -> None:
        if not isinstance(repository, str) or not repository.strip():
            raise ValueError("repository must be non-empty")
        self.repository = repository.strip()
        self.received: dict[str, Mapping[str, Any]] = {}

    async def __call__(self, artifact: Mapping[str, Any]) -> None:
        validated = validate_git_exchange_artifact(artifact)
        if validated.get("repository") != self.repository:
            raise ValueError("refined artifact repository mismatch")
        if validated.get("role") != "copilot_refined":
            raise ValueError("artifact role must be copilot_refined")
        created_at = validated.get("created_at")
        if not isinstance(created_at, str) or not created_at.endswith("Z"):
            raise ValueError("refined artifact created_at must be UTC")
        try:
            datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("refined artifact created_at must be ISO-8601 UTC") from exc
        payload = validated.get("payload")
        if not isinstance(payload, Mapping):
            raise ValueError("refined artifact payload must be an object")
        artifact_ref = str(validated["artifact_ref"])
        self.received[artifact_ref] = dict(validated)
