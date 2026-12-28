"""Validate a Copilot artifact and notify Scheduler with durable references only.

The artifact remains untrusted research direction. PostgreSQL already owns its
full immutable snapshot; the Scheduler notification therefore carries compact
references, not the proposal body or an executable command.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from contracts.event import Event, EventType
from contracts.git_artifact_exchange import (
    validate_git_exchange_artifact,
    validate_git_exchange_artifact_v2,
)


class GitExchangeServerPlanArtifactReceiver:
    """Submit a durable, non-authoritative proposal to the canonical Scheduler."""

    def __init__(self, *, repository: str) -> None:
        if not isinstance(repository, str) or not repository.strip():
            raise ValueError("repository must be non-empty")
        self.repository = repository.strip()
        self.cell_access: Any | None = None

    def bind_cell_access(self, cell_access: Any) -> None:
        if not callable(getattr(cell_access, "emit_event", None)):
            raise TypeError("cell_access must expose emit_event()")
        if self.cell_access is not None:
            raise RuntimeError("server-plan receiver cell access is already bound")
        self.cell_access = cell_access

    async def __call__(
        self,
        artifact: Mapping[str, Any],
        *,
        durable_project_ref: str | None = None,
        durable_snapshot_ref: str | None = None,
        durable_revision_ref: str | None = None,
        root_issue_ref: str | None = None,
        source_issue_ref: str | None = None,
        result_issue_ref: str | None = None,
        source_revision: str | None = None,
        durable_love_intake_ref: str | None = None,
        durable_love_intake_revision_ref: str | None = None,
        love_study_ref: str | None = None,
        specialist_task_ref: str | None = None,
        laboratory_visit_ref: str | None = None,
        source_proposal_ref: str | None = None,
    ) -> None:
        if artifact.get("schema") == "missipy.github.git_artifact_exchange_envelope.v2":
            validated = validate_git_exchange_artifact_v2(artifact)
            if validated.get("role") != "copilot_orientation":
                raise ValueError("v2 artifact role must be copilot_orientation")
            role = "copilot_orientation"
            source = "git-exchange.copilot-orientation"
            artifact_lineage = (
                validated.get("root_issue_ref"),
                validated.get("source_issue_ref"),
                validated.get("result_issue_ref"),
            )
            if any(value is None for value in artifact_lineage):
                raise ValueError("canonical orientation must carry complete Issue lineage")
            server_issue_number = int(str(artifact_lineage[2]).rsplit("/", 1)[-1])
        else:
            validated = validate_git_exchange_artifact(artifact)
            if validated.get("role") != "copilot_server_plan":
                raise ValueError("artifact role must be copilot_server_plan")
            payload_for_identity = validated.get("payload")
            if not isinstance(payload_for_identity, Mapping):
                raise TypeError("server plan payload must be an object")
            server_issue_number = payload_for_identity.get("server_issue_number")
            if (
                isinstance(server_issue_number, bool)
                or not isinstance(server_issue_number, int)
                or server_issue_number <= 0
            ):
                raise ValueError("server plan result Issue number must be positive")
            role = "copilot_server_plan"
            source = "git-exchange.copilot-server-plan"
            artifact_lineage = (None, None, None)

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

        durable_refs = (
            ("durable_project_ref", durable_project_ref, "research-project:"),
            ("durable_snapshot_ref", durable_snapshot_ref, "research-project-snapshot:"),
            ("durable_revision_ref", durable_revision_ref, "context-revision:"),
        )
        for name, value, prefix in durable_refs:
            if not isinstance(value, str) or not value.startswith(prefix):
                raise ValueError(
                    f"{name} must use {prefix}; SQL persistence is required before notification"
                )

        payload = validated.get("payload")
        if not isinstance(payload, Mapping):
            raise TypeError("Copilot artifact payload must be an object")
        if (
            payload.get("proposal_only") is not True
            or payload.get("execution_authorized") is not False
            or payload.get("trusted") is not False
            or payload.get("usable_as_authority") is not False
        ):
            raise ValueError("Copilot artifact must remain a non-authoritative proposal")

        issue_number = (
            int(str(validated["source_issue_ref"]).rsplit("/", 1)[-1])
            if role == "copilot_orientation"
            else int(validated["issue_number"])
        )
        cycle_ordinal = validated.get("cycle_ordinal")
        if (
            isinstance(cycle_ordinal, bool)
            or not isinstance(cycle_ordinal, int)
            or cycle_ordinal <= 0
        ):
            raise ValueError("Copilot artifact cycle_ordinal must be positive")

        artifact_ref = validated.get("artifact_ref")
        payload_digest = validated.get("payload_digest")
        if not isinstance(artifact_ref, str) or not artifact_ref.startswith(
            f"git-artifact:{self.repository}:"
        ):
            raise ValueError("Copilot artifact_ref is invalid")
        if (
            not isinstance(payload_digest, str)
            or re.fullmatch(r"[0-9a-f]{64}", payload_digest) is None
        ):
            raise ValueError("Copilot payload_digest must be a lowercase SHA-256")

        if not all(
            isinstance(value, str)
            for value in (root_issue_ref, source_issue_ref, result_issue_ref)
        ):
            raise ValueError("verified root/source/result Issue lineage is required")
        assert isinstance(root_issue_ref, str)
        assert isinstance(source_issue_ref, str)
        assert isinstance(result_issue_ref, str)
        issue_pattern = rf"github-frame:{re.escape(self.repository)}/issues/[1-9][0-9]*"
        for name, value in zip(
            ("root_issue_ref", "source_issue_ref", "result_issue_ref"),
            (root_issue_ref, source_issue_ref, result_issue_ref),
            strict=True,
        ):
            if re.fullmatch(issue_pattern, value) is None:
                raise ValueError(
                    f"{name} must identify an Issue in the configured repository"
                )
        if role == "copilot_orientation" and (
            root_issue_ref,
            source_issue_ref,
            result_issue_ref,
        ) != artifact_lineage:
            raise ValueError("provided Issue lineage differs from canonical orientation")

        love_refs = (
            ("durable_love_intake_ref", durable_love_intake_ref, "github-research-intake:"),
            (
                "durable_love_intake_revision_ref",
                durable_love_intake_revision_ref,
                "context-revision:",
            ),
            ("love_study_ref", love_study_ref, "love-study:"),
            ("specialist_task_ref", specialist_task_ref, "specialist-task:"),
            ("laboratory_visit_ref", laboratory_visit_ref, "laboratory-visit:"),
        )
        if role == "copilot_orientation":
            for name, value, prefix in love_refs:
                if not isinstance(value, str) or not value.startswith(prefix):
                    raise ValueError(
                        f"{name} must use {prefix}; durable Love intake is required"
                    )
            if (
                not isinstance(source_proposal_ref, str)
                or not source_proposal_ref.startswith("copilot-proposal:")
            ):
                raise ValueError(
                    "copilot_orientation requires its verified source_proposal_ref"
                )
        if (
            int(source_issue_ref.rsplit("/", 1)[-1]) != issue_number
            or int(result_issue_ref.rsplit("/", 1)[-1]) != server_issue_number
        ):
            raise ValueError("Issue lineage does not match the Copilot artifact")

        if (
            not isinstance(source_revision, str)
            or re.fullmatch(r"git-commit:[0-9a-f]{40}", source_revision) is None
        ):
            raise ValueError("source_revision must be a full Git commit reference")

        proposal = {
            "schema": "missipy.scheduler.research_proposal.v1",
            "artifact_ref": artifact_ref,
            "payload_digest": payload_digest,
            "repository": self.repository,
            "role": role,
            "root_issue_ref": root_issue_ref,
            "source_issue_ref": source_issue_ref,
            "result_issue_ref": result_issue_ref,
            "cycle_ordinal": cycle_ordinal,
            "source_revision": source_revision,
            "created_at": created_at,
            "durable_project_ref": durable_project_ref,
            "durable_snapshot_ref": durable_snapshot_ref,
            "durable_revision_ref": durable_revision_ref,
            "durable_love_intake_ref": durable_love_intake_ref,
            "durable_love_intake_revision_ref": durable_love_intake_revision_ref,
            "love_study_ref": love_study_ref,
            "specialist_task_ref": specialist_task_ref,
            "laboratory_visit_ref": laboratory_visit_ref,
            "source_proposal_ref": source_proposal_ref,
            "proposal_only": True,
            "execution_authorized": False,
            "approval_state": "proposed",
        }
        if self.cell_access is None:
            raise RuntimeError("server-plan receiver cell access is not bound")
        await self.cell_access.emit_event(Event(
            type=EventType.SCHEDULER_RESEARCH_PROPOSAL,
            source=source,
            dest="scheduler",
            payload=proposal,
            correlation_id=artifact_ref,
            metadata={
                "schema": proposal["schema"],
                "artifact_ref": artifact_ref,
                "payload_digest": payload_digest,
                "repository": self.repository,
                "role": role,
                "proposal_only": True,
                "execution_authorized": False,
                "durable_project_ref": durable_project_ref,
                "durable_snapshot_ref": durable_snapshot_ref,
                "durable_revision_ref": durable_revision_ref,
                "durable_love_intake_ref": durable_love_intake_ref,
                "durable_love_intake_revision_ref": durable_love_intake_revision_ref,
                "love_study_ref": love_study_ref,
                "specialist_task_ref": specialist_task_ref,
                "laboratory_visit_ref": laboratory_visit_ref,
                "source_proposal_ref": source_proposal_ref,
                "issue_number": issue_number,
                "server_issue_number": server_issue_number,
                "cycle_ordinal": cycle_ordinal,
            },
        ))
