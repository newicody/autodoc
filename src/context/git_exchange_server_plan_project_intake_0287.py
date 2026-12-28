"""Persist verified Copilot proposals against Issue-rooted project lineage.

The root Issue defines project identity. Source and result Issues remain
separate provenance references; ProjectV2 is optional control metadata only.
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
from context.github_issue_project_lineage_0288 import (
    GitHubIssueProjectLineage,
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
    ) -> GitHubIssueProjectLineage: ...


class ParentRevisionResolver(Protocol):
    def __call__(self, lineage: GitHubIssueProjectLineage) -> str: ...


class GitExchangeServerPlanProjectIntake:
    """Persist a proposal against verified Issue lineage, then route it to Scheduler."""

    def __init__(
        self,
        *,
        repository: str,
        authority_store: ResearchProjectAuthorityStore,
        cell_access: Any,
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
        if not callable(getattr(cell_access, "emit_event", None)):
            raise TypeError("cell_access must expose emit_event()")
        self.authority_store = authority_store
        self.lineage_resolver = lineage_resolver
        self.parent_revision_resolver = parent_revision_resolver
        self.receiver = GitExchangeServerPlanArtifactReceiver(
            repository=self.repository,
        )
        self.receiver.bind_cell_access(cell_access)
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
            parent_revision_ref = lineage.parent_revision_ref
            if self.parent_revision_resolver is not None:
                resolved_parent = self.parent_revision_resolver(lineage)
                if resolved_parent != parent_revision_ref:
                    raise GitExchangeServerPlanProjectIntakeError(
                        "parent revision resolver disagrees with verified Issue lineage"
                    )
            self._validate_parent_revision(parent_revision_ref, lineage)

        snapshot = ResearchProjectSnapshot(
            repository=lineage.repository,
            root_issue_ref=lineage.root_issue_ref,
            source_issue_ref=lineage.source_issue_ref,
            result_issue_ref=lineage.result_issue_ref,
            project_id=(
                lineage.control_board.project_id
                if lineage.control_board is not None
                else None
            ),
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
            root_issue_ref=lineage.root_issue_ref,
            source_issue_ref=lineage.source_issue_ref,
            result_issue_ref=lineage.result_issue_ref,
            source_revision=context.source_revision,
        )

    def _validate_parent_revision(
        self,
        revision_ref: str,
        lineage: GitHubIssueProjectLineage,
    ) -> None:
        if (
            not isinstance(revision_ref, str)
            or not revision_ref.startswith("context-revision:")
        ):
            raise GitExchangeServerPlanProjectIntakeError(
                "verified Issue lineage must provide a parent context revision"
            )
        revision = self.authority_store.get_revision(revision_ref)
        if revision is None:
            raise GitExchangeServerPlanProjectIntakeError(
                "parent project revision is not present in the SQL authority"
            )
        if (
            not isinstance(revision.context_ref, str)
            or not revision.context_ref.startswith("research-project:")
        ):
            raise GitExchangeServerPlanProjectIntakeError(
                "parent revision is not a research-project revision"
            )
        if len(revision.memberships) != 1:
            raise GitExchangeServerPlanProjectIntakeError(
                "parent revision must reference exactly one project snapshot"
            )
        parent_object = self.authority_store.get_object(
            revision.memberships[0].object_ref
        )
        if (
            parent_object is None
            or parent_object.object_kind != "research_project_snapshot"
        ):
            raise GitExchangeServerPlanProjectIntakeError(
                "parent project snapshot is absent from the SQL authority"
            )
        if parent_object.content_digest != (
            f"sha256:{hashlib.sha256(parent_object.body.encode('utf-8')).hexdigest()}"
        ):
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
            parent_object.metadata.get("project_ref") != revision.context_ref
            or payload.get("repository") != lineage.repository
            or payload.get("root_issue_ref") != lineage.root_issue_ref
            or payload.get("cycle_ordinal") != lineage.cycle_ordinal - 1
        ):
            raise GitExchangeServerPlanProjectIntakeError(
                "parent snapshot does not match the previous Issue-first cycle"
            )

    @staticmethod
    def _validate_lineage(
        lineage: GitHubIssueProjectLineage,
        artifact: Mapping[str, Any],
    ) -> None:
        if not isinstance(lineage, GitHubIssueProjectLineage):
            raise TypeError("lineage_resolver must return an Issue project lineage")
        payload = artifact["payload"]
        expected_source_issue = (
            f"github-frame:{artifact['repository']}/issues/{artifact['issue_number']}"
        )
        expected_result_issue = (
            f"github-frame:{artifact['repository']}/issues/"
            f"{payload['server_issue_number']}"
        )
        if (
            lineage.repository != artifact["repository"]
            or lineage.cycle_ordinal != artifact["cycle_ordinal"]
            or lineage.source_issue_ref != expected_source_issue
            or lineage.result_issue_ref != expected_result_issue
        ):
            raise GitExchangeServerPlanProjectIntakeError(
                "Issue lineage does not match the exchange source/result Issues and cycle"
            )


__all__ = (
    "GitExchangeServerPlanProjectIntake",
    "GitExchangeServerPlanProjectIntakeError",
    "ParentRevisionResolver",
    "ProjectLineageResolver",
)
