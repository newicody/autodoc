"""Validate a Copilot server-plan artifact and submit it to the Scheduler.

The plan is an untrusted research proposal bound to the Project result Issue.
It is never an execution command or an admission decision.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from contracts.event import Event, EventType
from contracts.git_artifact_exchange import validate_git_exchange_artifact


class GitExchangeServerPlanArtifactReceiver:
    """Submit a validated Copilot proposal through the canonical Scheduler."""

    def __init__(self, *, repository: str, scheduler: Any) -> None:
        if not isinstance(repository, str) or not repository.strip():
            raise ValueError("repository must be non-empty")
        if not callable(getattr(scheduler, "emit", None)):
            raise TypeError("scheduler must expose emit(Event)")
        self.repository = repository.strip()
        self.scheduler = scheduler

    async def __call__(
        self,
        artifact: Mapping[str, Any],
        *,
        durable_project_ref: str | None = None,
        durable_snapshot_ref: str | None = None,
        durable_revision_ref: str | None = None,
    ) -> None:
        validated = validate_git_exchange_artifact(artifact)
        if validated.get("repository") != self.repository:
            raise ValueError("server plan repository mismatch")
        if validated.get("role") != "copilot_server_plan":
            raise ValueError("artifact role must be copilot_server_plan")
        created_at = validated.get("created_at")
        if not isinstance(created_at, str):
            raise TypeError("server plan created_at must be ISO-8601 UTC")
        try:
            parsed = datetime.fromisoformat(
                created_at[:-1] + "+00:00" if created_at.endswith("Z") else created_at
            )
        except ValueError as exc:
            raise ValueError("server plan created_at must be ISO-8601 UTC") from exc
        if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
            raise ValueError("server plan created_at must be UTC")
        for name, value, prefix in (
            ("durable_project_ref", durable_project_ref, "research-project:"),
            (
                "durable_snapshot_ref",
                durable_snapshot_ref,
                "research-project-snapshot:",
            ),
            ("durable_revision_ref", durable_revision_ref, "context-revision:"),
        ):
            if value is not None and (
                not isinstance(value, str) or not value.startswith(prefix)
            ):
                raise ValueError(f"{name} must use {prefix}")
        durable_refs = (
            durable_project_ref,
            durable_snapshot_ref,
            durable_revision_ref,
        )
        if any(value is not None for value in durable_refs) and not all(
            value is not None for value in durable_refs
        ):
            raise ValueError("durable project, snapshot and revision refs are atomic")
        payload = validated.get("payload")
        if not isinstance(payload, Mapping):
            raise TypeError("server plan payload must be an object")

        issue_number = int(validated["issue_number"])
        cycle_ordinal = int(validated["cycle_ordinal"])
        artifact_ref = str(validated["artifact_ref"])
        await self.scheduler.emit(Event(
            type=EventType.SCHEDULER_ROUTE_REQUEST,
            source="git-exchange.copilot-server-plan",
            dest="scheduler",
            payload=dict(validated),
            correlation_id=artifact_ref,
            metadata={
                "artifact_ref": artifact_ref,
                "payload_digest": validated["payload_digest"],
                "repository": self.repository,
                "issue_number": issue_number,
                "cycle_ordinal": cycle_ordinal,
                "server_issue_number": payload["server_issue_number"],
                "role": "copilot_server_plan",
                "proposal_only": True,
                "execution_authorized": False,
                **(
                    {
                        "durable_project_ref": durable_project_ref,
                        "durable_snapshot_ref": durable_snapshot_ref,
                        "durable_revision_ref": durable_revision_ref,
                    }
                    if durable_project_ref is not None
                    else {}
                ),
            },
        ))
