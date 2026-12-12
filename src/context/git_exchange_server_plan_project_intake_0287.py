"""Persist verified Copilot proposals as durable research-project snapshots.

Project identity is supplied by an independently verified ProjectV2 lineage
resolver. This module never infers root issues, cycles, or parent revisions
from Copilot content or exchange paths.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any, Protocol

from context.git_exchange_artifact_watcher import GitExchangeServerPlanArtifactContext
from context.git_exchange_server_plan_artifact_receiver import (
    GitExchangeServerPlanArtifactReceiver,
)
from context.github_project_v2_cycle_lineage_0282 import (
    GitHubProjectV2CycleLineageResult,
)
from context.research_project_durable_snapshot_0287 import (
    ResearchProjectAuthorityStore,
    ResearchProjectPersistenceReceipt,
    ResearchProjectSnapshot,
    persist_research_project_snapshot,
)
from contracts.git_artifact_exchange import validate_git_exchange_artifact


class GitExchangeServerPlanProjectIntakeError(ValueError):
    """Raised when a proposal cannot be bound to durable project state."""


class ProjectLineageResolver(Protocol):
    def __call__(
        self, context: GitExchangeServerPlanArtifactContext
    ) -> GitHubProjectV2CycleLineageResult: ...


class ParentRevisionResolver(Protocol):
    def __call__(self, lineage: GitHubProjectV2CycleLineageResult) -> str: ...


class GitExchangeServerPlanProjectIntake:
    """Persist a proposal against verified lineage, then route it to Scheduler."""

    def __init__(
        self,
        *,
        repository: str,
        authority_store: ResearchProjectAuthorityStore,
        scheduler: Any,
        lineage_resolver: ProjectLineageResolver,
        parent_revision_resolver: ParentRevisionResolver | None = None,
    ) -> None:
        if not isinstance(repository, str) or not repository.strip():
            raise ValueError("repository must be non-empty")
        if not callable(lineage_resolver):
            raise TypeError("lineage_resolver must be callable")
        for method in ("put_object", "get_object", "put_revision", "get_revision"):
            if not callable(getattr(authority_store, method, None)):
                raise TypeError("authority_store must implement the context SQL authority")
        if parent_revision_resolver is not None and not callable(
            parent_revision_resolver
        ):
            raise TypeError("parent_revision_resolver must be callable")
        self.repository = repository.strip()
        self.authority_store = authority_store
        self.lineage_resolver = lineage_resolver
        self.parent_revision_resolver = parent_revision_resolver
        self.receiver = GitExchangeServerPlanArtifactReceiver(
            repository=self.repository,
            scheduler=scheduler,
        )
        self.last_persistence_receipt: ResearchProjectPersistenceReceipt | None = None

    async def __call__(
        self, context: GitExchangeServerPlanArtifactContext
    ) -> None:
        if not isinstance(context, GitExchangeServerPlanArtifactContext):
            raise TypeError("context must carry verified Git exchange provenance")
        artifact = validate_git_exchange_artifact(context.artifact)
        initial = validate_git_exchange_artifact(context.initial_artifact)
        if artifact["repository"] != self.repository:
            raise GitExchangeServerPlanProjectIntakeError(
                "server plan repository mismatch"
            )
        if initial["role"] != "copilot_initial":
            raise GitExchangeServerPlanProjectIntakeError(
                "initial provenance must reference copilot_initial"
            )
        if artifact["role"] != "copilot_server_plan":
            raise GitExchangeServerPlanProjectIntakeError(
                "artifact role must be copilot_server_plan"
            )
        if (
            artifact["repository"] != initial["repository"]
            or artifact["issue_number"] != initial["issue_number"]
            or artifact["cycle_ordinal"] != initial["cycle_ordinal"]
            or artifact["predecessor_digest"] != initial["payload_digest"]
        ):
            raise GitExchangeServerPlanProjectIntakeError(
                "server plan is not bound to its initial artifact"
            )

        lineage = self.lineage_resolver(context)
        self._validate_lineage(lineage, artifact)
        parent_revision_ref: str | None = None
        if lineage.cycle_ordinal > 1:
            if self.parent_revision_resolver is None:
                raise GitExchangeServerPlanProjectIntakeError(
                    "later cycles require a verified parent project revision"
                )
            parent_revision_ref = self.parent_revision_resolver(lineage)
            self._validate_parent_revision(
                parent_revision_ref,
                lineage,
            )

        snapshot = ResearchProjectSnapshot(
            repository=lineage.repository,
            root_issue_ref=lineage.root_issue_ref,
            project_id=lineage.project_id,
            cycle_ref=lineage.cycle_ref,
            cycle_ordinal=lineage.cycle_ordinal,
            initial_artifact_ref=initial["artifact_ref"],
            initial_artifact_digest=initial["payload_digest"],
            copilot_artifact_ref=artifact["artifact_ref"],
            copilot_response_digest=artifact["payload_digest"],
            source_revision=context.source_revision,
            created_at=artifact["created_at"],
            approval_state="proposed",
            proposal=artifact["payload"]["research_proposal"],
            parent_revision_ref=parent_revision_ref,
        )
        self.last_persistence_receipt = persist_research_project_snapshot(
            snapshot,
            authority_store=self.authority_store,
        )
        # Persist first. A Scheduler publication failure is safe to retry:
        # the SQL object and revision are immutable and idempotent.
        await self.receiver(
            artifact,
            durable_project_ref=self.last_persistence_receipt.project_ref,
            durable_snapshot_ref=self.last_persistence_receipt.snapshot_ref,
            durable_revision_ref=self.last_persistence_receipt.revision_ref,
        )

    def _validate_parent_revision(
        self,
        revision_ref: str,
        lineage: GitHubProjectV2CycleLineageResult,
    ) -> None:
        if (
            not isinstance(revision_ref, str)
            or not revision_ref.startswith("context-revision:")
        ):
            raise GitExchangeServerPlanProjectIntakeError(
                "parent revision resolver must return a context revision"
            )
        revision = self.authority_store.get_revision(revision_ref)
        if revision is None:
            raise GitExchangeServerPlanProjectIntakeError(
                "parent project revision is not present in the SQL authority"
            )
        project_identity = chr(0).join(
            (lineage.repository, lineage.root_issue_ref, lineage.project_id)
        )
        project_digest = hashlib.sha256(
            project_identity.encode("utf-8")
        ).hexdigest()
        expected_project_ref = f"research-project:{project_digest}"
        if revision.context_ref != expected_project_ref:
            raise GitExchangeServerPlanProjectIntakeError(
                "parent revision belongs to another research project"
            )
        if len(revision.memberships) != 1:
            raise GitExchangeServerPlanProjectIntakeError(
                "parent revision must reference exactly one project snapshot"
            )
        parent_object = self.authority_store.get_object(
            revision.memberships[0].object_ref
        )
        if parent_object is None or parent_object.object_kind != "research_project_snapshot":
            raise GitExchangeServerPlanProjectIntakeError(
                "parent project snapshot is absent from the SQL authority"
            )
        if parent_object.content_digest != f"sha256:{hashlib.sha256(parent_object.body.encode('utf-8')).hexdigest()}":
            raise GitExchangeServerPlanProjectIntakeError(
                "parent project snapshot digest mismatch"
            )
        try:
            payload = json.loads(parent_object.body)
        except (TypeError, json.JSONDecodeError) as exc:
            raise GitExchangeServerPlanProjectIntakeError(
                "parent project snapshot is invalid JSON"
            ) from exc
        if (
            payload.get("repository") != lineage.repository
            or payload.get("root_issue_ref") != lineage.root_issue_ref
            or payload.get("project_id") != lineage.project_id
            or payload.get("cycle_ref") != lineage.previous_cycle_ref
            or payload.get("cycle_ordinal") != lineage.cycle_ordinal - 1
        ):
            raise GitExchangeServerPlanProjectIntakeError(
                "parent snapshot does not match the previous ProjectV2 cycle"
            )

    @staticmethod
    def _validate_lineage(
        lineage: GitHubProjectV2CycleLineageResult,
        artifact: Mapping[str, Any],
    ) -> None:
        if not isinstance(lineage, GitHubProjectV2CycleLineageResult):
            raise TypeError("lineage_resolver must return a lineage result")
        payload = artifact["payload"]
        expected_result_issue = (
            f"github-frame:{artifact['repository']}/issues/"
            f"{payload['server_issue_number']}"
        )
        if not lineage.valid or not lineage.cycle_ref or not lineage.lineage_digest:
            raise GitExchangeServerPlanProjectIntakeError(
                "ProjectV2 lineage is invalid: " + "; ".join(lineage.issues)
            )
        if (
            lineage.repository != artifact["repository"]
            or lineage.cycle_ordinal != artifact["cycle_ordinal"]
            or lineage.result_issue_ref != expected_result_issue
        ):
            raise GitExchangeServerPlanProjectIntakeError(
                "ProjectV2 lineage does not match the exchange result Issue/cycle"
            )


__all__ = (
    "GitExchangeServerPlanProjectIntake",
    "GitExchangeServerPlanProjectIntakeError",
    "ParentRevisionResolver",
    "ProjectLineageResolver",
)
