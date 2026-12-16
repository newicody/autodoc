"""Validate a canonical Copilot orientation/plan and submit its proposal to Scheduler.

The artifact is untrusted research direction bound to the server response Issue.
It is never an execution command or an admission decision.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from contracts.event import Event, EventType
from contracts.git_artifact_exchange import (
    validate_git_exchange_artifact,
    validate_git_exchange_artifact_v2,
)


class GitExchangeServerPlanArtifactReceiver:
    """Submit a validated Copilot orientation or legacy plan through Scheduler."""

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
        if artifact.get("schema") == "missipy.github.git_artifact_exchange_envelope.v2":
            validated = validate_git_exchange_artifact_v2(artifact)
            if validated.get("role") != "copilot_orientation":
                raise ValueError("v2 artifact role must be copilot_orientation")
            result_issue_ref = validated.get("result_issue_ref")
            if not isinstance(result_issue_ref, str):
                raise ValueError("canonical orientation must reference its server response Issue")
            server_issue_number = int(result_issue_ref.rsplit("/", 1)[-1])
            role = "copilot_orientation"
            source = "git-exchange.copilot-orientation"
        else:
            validated = validate_git_exchange_artifact(artifact)
            if validated.get("role") != "copilot_server_plan":
                raise ValueError("artifact role must be copilot_server_plan")
            payload_for_identity = validated.get("payload")
            if not isinstance(payload_for_identity, Mapping):
                raise TypeError("server plan payload must be an object")
            server_issue_number = payload_for_identity.get("server_issue_number")
            if isinstance(server_issue_number, bool) or not isinstance(server_issue_number, int) or server_issue_number <= 0:
                raise ValueError("server plan result Issue number must be positive")
            role = "copilot_server_plan"
            source = "git-exchange.copilot-server-plan"
        if validated.get("repository") != self.repository:
            raise ValueError("Copilot artifact repository mismatch")
        created_at = validated.get("created_at")
        if not isinstance(created_at, str):
            raise TypeError("Copilot artifact created_at must be ISO-8601 UTC")
        try:
            parsed = datetime.fromisoformat(
                created_at[:-1] + "+00:00" if created_at.endswith("Z") else created_at
            )
        except ValueError as exc:
            raise ValueError("Copilot artifact created_at must be ISO-8601 UTC") from exc
        if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
            raise ValueError("Copilot artifact created_at must be UTC")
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

        issue_number = (
            int(str(validated["source_issue_ref"]).rsplit("/", 1)[-1])
            if role == "copilot_orientation"
            else int(validated["issue_number"])
        )
        cycle_ordinal = int(validated["cycle_ordinal"])
        artifact_ref = str(validated["artifact_ref"])
        await self.scheduler.emit(Event(
            type=EventType.SCHEDULER_ROUTE_REQUEST,
            source=source,
            dest="scheduler",
            payload=dict(validated),
            correlation_id=artifact_ref,
            metadata={
                "artifact_ref": artifact_ref,
                "payload_digest": validated["payload_digest"],
                "repository": self.repository,
                "issue_number": issue_number,
                "cycle_ordinal": cycle_ordinal,
                "server_issue_number": server_issue_number,
                "role": role,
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
