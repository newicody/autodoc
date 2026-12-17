"""Issue-first Copilot proposal intake through the PostgreSQL cell authority."""
from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Protocol

from context.git_exchange_artifact_watcher import (
    GitExchangeArtifactRejectedError,
    GitExchangeCopilotOrientationArtifactContext,
    GitExchangeServerPlanArtifactContext,
)
from context.git_exchange_server_plan_artifact_receiver import (
    GitExchangeServerPlanArtifactReceiver,
)
from context.github_issue_project_lineage_0288 import (
    GitHubIssueProjectLineage,
    issue_ref,
    project_ref,
)
from context.context_revision_sql_authority_0287 import (
    CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
    ContextArtifactDescriptor,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from context.research_project_durable_snapshot_0287 import (
    ResearchProjectSnapshot,
    load_research_project_snapshot_cellular,
    persist_research_project_snapshot_cellular,
)
from contracts.copilot_orientation_candidate import validate_orientation
from contracts.git_artifact_exchange import (
    validate_git_exchange_artifact,
    validate_git_exchange_artifact_v2,
)

SOURCE_ISSUE_SNAPSHOT_SCHEMA = "missipy.github.issue.source_snapshot.v1"


class IssueRootResolver(Protocol):
    def resolve_issue_root(self, issue_number: int) -> tuple[int, tuple[int, ...]]: ...


class GitExchangeServerPlanCellularIntakeError(GitExchangeArtifactRejectedError):
    """Raised when a Copilot proposal cannot be bound to durable Issue lineage."""


class GitExchangeServerPlanProjectCellularIntake:
    """Persist Issue-first project snapshots and publish proposals to Scheduler B."""

    def __init__(
        self,
        *,
        repository: str,
        scheduler: Any,
        lineage_resolver: IssueRootResolver,
        project_id: str | None = None,
        issue_reader: Callable[[str], Mapping[str, Any]] | None = None,
        receiver: Callable[..., Awaitable[None]] | None = None,
    ) -> None:
        if not repository.strip():
            raise ValueError("repository must be non-empty")
        if not callable(getattr(lineage_resolver, "resolve_issue_root", None)):
            raise TypeError("lineage_resolver must resolve verified Issue roots")
        if project_id is not None and not project_id.startswith("PVT_"):
            raise ValueError("project_id must be a ProjectV2 node ID or None")
        self.repository = repository
        self.project_id = project_id
        self.scheduler = scheduler
        self.lineage_resolver = lineage_resolver
        self.issue_reader = issue_reader
        self.cell_access: Any | None = None
        self.receiver = receiver or GitExchangeServerPlanArtifactReceiver(
            repository=repository,
            scheduler=scheduler,
        )
        self.last_persistence_receipt: object | None = None

    def bind_cell_access(self, cell_access: Any) -> None:
        """Reuse the owning GitExchange proxy for the existing CELL_MESSAGE/memfd path."""
        if not callable(getattr(cell_access, "request_cell", None)):
            raise TypeError("cell_access must expose request_cell()")
        if not callable(getattr(getattr(cell_access, "data_blocks", None), "create", None)):
            raise TypeError("cell_access must expose its existing data-block access")
        if self.cell_access is not None:
            raise RuntimeError("GitExchange intake cellular access is already bound")
        self.cell_access = cell_access

    async def __call__(
        self,
        context: GitExchangeServerPlanArtifactContext,
    ) -> None:
        if not isinstance(context, GitExchangeServerPlanArtifactContext):
            raise TypeError("context must carry verified Git exchange provenance")
        artifact = validate_git_exchange_artifact(context.artifact)
        initial = validate_git_exchange_artifact(context.initial_artifact)
        if (
            artifact["repository"] != self.repository
            or initial["repository"] != self.repository
            or artifact["role"] != "copilot_server_plan"
            or initial["role"] != "copilot_initial"
            or artifact["issue_number"] != initial["issue_number"]
            or artifact["cycle_ordinal"] != initial["cycle_ordinal"]
            or artifact["predecessor_digest"] != initial["payload_digest"]
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "server plan and initial artifact provenance do not match"
            )
        payload = artifact["payload"]
        result_number = payload.get("server_issue_number")
        source_number = artifact["issue_number"]
        if (
            isinstance(source_number, bool)
            or not isinstance(source_number, int)
            or isinstance(result_number, bool)
            or not isinstance(result_number, int)
            or source_number <= 0
            or result_number <= 0
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "source and result Issue numbers must be positive integers"
            )
        source_root, source_chain = await self._resolve_root(source_number)
        result_root, result_chain = await self._resolve_root(result_number)
        if (
            source_root != result_root
            or len(result_chain) != 2
            or result_chain[-1] != result_root
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "result Issue must be a direct child of the shared verified root"
            )
        root_ref = issue_ref(self.repository, source_root)
        verified_refs = tuple(
            issue_ref(self.repository, number)
            for number in dict.fromkeys((*source_chain, *result_chain))
        )
        ordinal = int(artifact["cycle_ordinal"])
        client = PostgreSqlCellClient(self.scheduler)
        parent_revision_ref = ""
        project_identity = project_ref(self.repository, root_ref)
        if ordinal > 1:
            parent_revision_ref = await self._find_parent_revision(
                client,
                project_ref=project_identity,
                root_issue_ref=root_ref,
                previous_ordinal=ordinal - 1,
            )
        lineage = GitHubIssueProjectLineage(
            repository=self.repository,
            root_issue_ref=root_ref,
            cycle_ordinal=ordinal,
            source_issue_ref=issue_ref(self.repository, source_number),
            result_issue_ref=issue_ref(self.repository, result_number),
            verified_issue_refs=verified_refs,
            parent_revision_ref=parent_revision_ref,
            metadata=(("lineage_source", "github_graphql_issue_parent"),),
        )
        snapshot = ResearchProjectSnapshot(
            repository=self.repository,
            root_issue_ref=root_ref,
            source_issue_ref=lineage.source_issue_ref,
            result_issue_ref=lineage.result_issue_ref,
            project_id=self.project_id,
            cycle_ref=lineage.cycle_ref,
            cycle_ordinal=ordinal,
            initial_artifact_ref=initial["artifact_ref"],
            initial_artifact_digest=initial["payload_digest"],
            copilot_artifact_ref=artifact["artifact_ref"],
            copilot_response_digest=artifact["payload_digest"],
            source_revision=context.source_revision,
            created_at=artifact["created_at"],
            approval_state="proposed",
            proposal=payload["research_proposal"],
            parent_revision_ref=parent_revision_ref or None,
        )
        receipt = await persist_research_project_snapshot_cellular(
            snapshot,
            postgresql_client=client,
        )
        self.last_persistence_receipt = receipt
        await self.receiver(
            artifact,
            durable_project_ref=receipt.project_ref,
            durable_snapshot_ref=receipt.snapshot_ref,
            durable_revision_ref=receipt.revision_ref,
            root_issue_ref=lineage.root_issue_ref,
            source_issue_ref=lineage.source_issue_ref,
            result_issue_ref=lineage.result_issue_ref,
            source_revision=context.source_revision,
        )

    async def accept_orientation(
        self,
        context: GitExchangeCopilotOrientationArtifactContext,
    ) -> None:
        """Retrieve, validate and persist the canonical orientation before research intake."""
        if not isinstance(context, GitExchangeCopilotOrientationArtifactContext):
            raise TypeError("context must carry a canonical Copilot orientation and predecessor")
        artifact = validate_git_exchange_artifact_v2(context.artifact)
        server_context = validate_git_exchange_artifact_v2(context.server_context)
        if (
            artifact["role"] != "copilot_orientation"
            or server_context["role"] != "server_context"
            or artifact["repository"] != self.repository
            or server_context["repository"] != self.repository
            or artifact["predecessor_ref"] != server_context["artifact_ref"]
            or artifact["predecessor_digest"] != server_context["payload_digest"]
            or artifact["root_issue_ref"] != server_context["root_issue_ref"]
            or artifact["source_issue_ref"] != server_context["source_issue_ref"]
            or artifact["result_issue_ref"] != server_context["result_issue_ref"]
            or artifact["cycle_ordinal"] != server_context["cycle_ordinal"]
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "canonical orientation does not bind the exact server_context"
            )
        result_issue_ref = artifact.get("result_issue_ref")
        if not isinstance(result_issue_ref, str) or not result_issue_ref.strip():
            raise GitExchangeServerPlanCellularIntakeError(
                "canonical Copilot orientation has no server response Issue: "
                f"path={artifact.get('artifact_path')!r}, "
                f"root_issue_ref={artifact.get('root_issue_ref')!r}, "
                f"source_issue_ref={artifact.get('source_issue_ref')!r}, "
                f"result_issue_ref={result_issue_ref!r} "
                f"(type={type(result_issue_ref).__name__}), "
                f"server_context_result_issue_ref="
                f"{server_context.get('result_issue_ref')!r}"
            )
        source_number = int(str(artifact["source_issue_ref"]).rsplit("/", 1)[-1])
        result_number = int(result_issue_ref.rsplit("/", 1)[-1])
        source_root, source_chain = await self._resolve_root(source_number)
        result_root, result_chain = await self._resolve_root(result_number)
        if (
            source_root != result_root
            or result_root != int(str(artifact["root_issue_ref"]).rsplit("/", 1)[-1])
            or len(result_chain) != 2
            or result_chain[-1] != result_root
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "server response Issue must be a direct child of the source Issue root"
            )
        payload = artifact["payload"]
        context_payload = server_context["payload"]
        if (
            payload.get("schema") != "missipy.github.copilot_orientation.v1"
            or context_payload.get("schema") != "missipy.github.server_context.v1"
            or payload.get("producer_kind") != "github_copilot_cli"
            or payload.get("server_context_artifact_ref") != server_context["artifact_ref"]
            or payload.get("server_context_digest") != server_context["payload_digest"]
            or payload.get("proposal_only") is not True
            or payload.get("execution_authorized") is not False
            or payload.get("trusted") is not False
            or payload.get("usable_as_authority") is not False
            or not isinstance(context_payload.get("server_issue_marker"), str)
            or not context_payload.get("server_issue_marker")
            or context_payload.get("server_issue_number") != result_number
            or context_payload.get("server_issue_url")
            != f"https://github.com/{self.repository}/issues/{result_number}"
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "orientation flags, server context or response Issue identity mismatch"
            )
        request = context_payload.get("request")
        if not isinstance(request, Mapping):
            raise GitExchangeServerPlanCellularIntakeError(
                "server_context has no initial request provenance"
            )
        initial_ref = request.get("initial_artifact_ref")
        initial_digest = request.get("initial_payload_digest")
        request_artifact_ref = request.get("request_artifact_ref")
        if (
            not isinstance(initial_ref, str)
            or not initial_ref
            or not isinstance(initial_digest, str)
            or len(initial_digest) != 64
            or not isinstance(request_artifact_ref, str)
            or not request_artifact_ref.startswith("github-request:")
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "server_context authoritative request provenance is incomplete"
            )
        try:
            orientation_payload = validate_orientation(payload.get("orientation"))
        except (TypeError, ValueError) as exc:
            raise GitExchangeServerPlanCellularIntakeError(
                f"canonical orientation failed schema validation: {exc}"
            ) from exc
        source_issue = await self._read_authoritative_source_issue(
            source_number,
            request_artifact_ref=request_artifact_ref,
        )
        source_issue_artifact = await self._persist_authoritative_source_issue(
            source_issue,
        )
        project_proposal = {
            "schema": "missipy.research.project_proposal.v1",
            "objective": orientation_payload["problem_formulation"],
            "orientation": orientation_payload,
            "authoritative_source_issue": {
                "artifact_ref": source_issue_artifact.artifact_ref,
                "content_digest": source_issue_artifact.content_digest,
                "content_schema_ref": source_issue_artifact.content_schema_ref,
                "request_artifact_ref": request_artifact_ref,
                "updated_at": source_issue["updated_at"],
            },
        }
        root_ref = issue_ref(self.repository, source_root)
        verified_refs = tuple(
            issue_ref(self.repository, number)
            for number in dict.fromkeys((*source_chain, *result_chain))
        )
        ordinal = int(artifact["cycle_ordinal"])
        client = PostgreSqlCellClient(self.scheduler)
        project_identity = project_ref(self.repository, root_ref)
        parent_revision_ref = ""
        if ordinal > 1:
            parent_revision_ref = await self._find_parent_revision(
                client,
                project_ref=project_identity,
                root_issue_ref=root_ref,
                previous_ordinal=ordinal - 1,
            )
        lineage = GitHubIssueProjectLineage(
            repository=self.repository,
            root_issue_ref=root_ref,
            cycle_ordinal=ordinal,
            source_issue_ref=issue_ref(self.repository, source_number),
            result_issue_ref=issue_ref(self.repository, result_number),
            verified_issue_refs=verified_refs,
            parent_revision_ref=parent_revision_ref,
            metadata=(("lineage_source", "github_graphql_issue_parent"),),
        )
        snapshot = ResearchProjectSnapshot(
            repository=self.repository,
            root_issue_ref=root_ref,
            source_issue_ref=lineage.source_issue_ref,
            result_issue_ref=lineage.result_issue_ref,
            project_id=self.project_id,
            cycle_ref=lineage.cycle_ref,
            cycle_ordinal=ordinal,
            initial_artifact_ref=initial_ref,
            initial_artifact_digest=initial_digest,
            copilot_artifact_ref=str(artifact["artifact_ref"]),
            copilot_response_digest=str(artifact["payload_digest"]),
            source_revision=context.source_revision,
            created_at=str(artifact["created_at"]),
            approval_state="proposed",
            proposal=project_proposal,
            parent_revision_ref=parent_revision_ref or None,
        )
        receipt = await persist_research_project_snapshot_cellular(
            snapshot,
            postgresql_client=client,
        )
        self.last_persistence_receipt = receipt
        await self.receiver(
            artifact,
            durable_project_ref=receipt.project_ref,
            durable_snapshot_ref=receipt.snapshot_ref,
            durable_revision_ref=receipt.revision_ref,
            root_issue_ref=lineage.root_issue_ref,
            source_issue_ref=lineage.source_issue_ref,
            result_issue_ref=lineage.result_issue_ref,
            source_revision=context.source_revision,
        )

    async def _read_authoritative_source_issue(
        self,
        issue_number: int,
        *,
        request_artifact_ref: str,
    ) -> dict[str, Any]:
        """Read the exact human-authored Issue version bound by the first request."""
        if self.issue_reader is None:
            raise GitExchangeServerPlanCellularIntakeError(
                "authoritative GitHub Issue reader is not configured"
            )
        endpoint = f"repos/{self.repository}/issues/{issue_number}"
        try:
            raw = await asyncio.to_thread(self.issue_reader, endpoint)
        except Exception as exc:
            raise GitExchangeServerPlanCellularIntakeError(
                f"authoritative source Issue read failed: {type(exc).__name__}"
            ) from exc
        if not isinstance(raw, Mapping):
            raise GitExchangeServerPlanCellularIntakeError(
                "GitHub source Issue response must be an object"
            )
        if (
            isinstance(raw.get("number"), bool)
            or not isinstance(raw.get("number"), int)
            or raw.get("number") != issue_number
            or "pull_request" in raw
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "GitHub source response is not the expected Issue"
            )
        repository_url = raw.get("repository_url")
        expected_repository_url = f"https://api.github.com/repos/{self.repository}"
        if (
            not isinstance(repository_url, str)
            or repository_url.rstrip("/") != expected_repository_url
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "source Issue belongs to a different repository"
            )
        title_value = raw.get("title")
        body_value = raw.get("body")
        updated_value = raw.get("updated_at") or raw.get("created_at")
        if (
            not isinstance(title_value, str)
            or not title_value.strip()
            or not isinstance(body_value, str)
            or not body_value.strip()
            or not isinstance(updated_value, str)
            or not updated_value.strip()
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "authoritative source Issue title, body or timestamp is missing"
            )
        title = title_value.strip()
        body = body_value
        updated_at = updated_value
        if not updated_at.endswith("Z"):
            raise GitExchangeServerPlanCellularIntakeError(
                "authoritative source Issue timestamp must be UTC"
            )
        revision_digest = hashlib.sha256(
            (
                self.repository
                + str(issue_number)
                + updated_at
                + title
                + body
            ).encode("utf-8")
        ).hexdigest()[:16]
        expected_request_ref = (
            f"github-request:{self.repository}:{issue_number}:{revision_digest}"
        )
        if request_artifact_ref != expected_request_ref:
            raise GitExchangeServerPlanCellularIntakeError(
                "live source Issue no longer matches the original authoritative request"
            )
        issue_url = raw.get("html_url")
        expected_issue_url = (
            f"https://github.com/{self.repository}/issues/{issue_number}"
        )
        if issue_url != expected_issue_url:
            raise GitExchangeServerPlanCellularIntakeError(
                "GitHub source Issue URL does not match the repository/number"
            )
        labels_value = raw.get("labels", [])
        if not isinstance(labels_value, list):
            raise GitExchangeServerPlanCellularIntakeError(
                "GitHub source Issue labels must be an array"
            )
        labels: list[str] = []
        for label in labels_value:
            if not isinstance(label, Mapping) or not isinstance(label.get("name"), str):
                raise GitExchangeServerPlanCellularIntakeError(
                    "GitHub source Issue contains an invalid label"
                )
            labels.append(label["name"])
        return {
            "schema": SOURCE_ISSUE_SNAPSHOT_SCHEMA,
            "repository": self.repository,
            "issue_number": issue_number,
            "issue_ref": issue_ref(self.repository, issue_number),
            "request_artifact_ref": request_artifact_ref,
            "title": title,
            "body": body,
            "html_url": expected_issue_url,
            "state": raw.get("state"),
            "created_at": raw.get("created_at"),
            "updated_at": updated_at,
            "labels": labels,
        }

    async def _persist_authoritative_source_issue(
        self,
        source_issue: Mapping[str, Any],
    ) -> ContextArtifactDescriptor:
        """Persist source Issue bytes in the existing CAS through PostgreSQL cell access."""
        if self.cell_access is None:
            raise GitExchangeServerPlanCellularIntakeError(
                "GitExchange CELL_MESSAGE/memfd access is not bound"
            )
        encoded = json.dumps(
            dict(source_issue),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        digest_hex = hashlib.sha256(encoded).hexdigest()
        digest = "sha256:" + digest_hex
        artifact_identity = hashlib.sha256(
            chr(0).join(
                (
                    str(source_issue["repository"]),
                    str(source_issue["issue_ref"]),
                    digest,
                )
            ).encode("utf-8")
        ).hexdigest()[:32]
        created_at = str(source_issue["updated_at"])
        descriptor = ContextArtifactDescriptor(
            schema=CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
            artifact_ref=f"artifact:github-source-issue-{artifact_identity}",
            content_schema_ref=SOURCE_ISSUE_SNAPSHOT_SCHEMA,
            content_digest=digest,
            storage_ref="cas:sha256:" + digest_hex,
            media_type="application/json",
            byte_count=len(encoded),
            created_at=created_at,
            metadata={
                "repository": source_issue["repository"],
                "issue_ref": source_issue["issue_ref"],
                "request_artifact_ref": source_issue["request_artifact_ref"],
                "updated_at": source_issue["updated_at"],
                "source": "github_rest_issue_read",
                "copilot_content_is_authority": False,
            },
        )
        data_blocks = self.cell_access.data_blocks
        handle = data_blocks.create(
            encoded,
            content_schema=SOURCE_ISSUE_SNAPSHOT_SCHEMA,
            zone="github-source-issue",
        )
        client = PostgreSqlCellClient(self.cell_access)
        try:
            await client.execute(
                "context.artifact.put",
                {
                    **descriptor.to_mapping(),
                    "input_handle_id": handle.handle_id,
                },
                data_handles=(handle,),
            )
        finally:
            data_blocks.release(handle.handle_id)

        descriptor_result = await client.execute(
            "context.artifact.descriptor.get",
            {"artifact_ref": descriptor.artifact_ref},
        )
        if descriptor_result.get("artifact") != descriptor.to_mapping():
            raise GitExchangeServerPlanCellularIntakeError(
                "authoritative source Issue descriptor readback mismatch"
            )
        content_result = await client.execute(
            "context.artifact.get",
            {"artifact_ref": descriptor.artifact_ref},
        )
        if content_result.get("artifact") != descriptor.to_mapping():
            raise GitExchangeServerPlanCellularIntakeError(
                "authoritative source Issue CAS readback descriptor mismatch"
            )
        raw_handle = content_result.get("artifact_data_handle")
        if not isinstance(raw_handle, Mapping):
            raise GitExchangeServerPlanCellularIntakeError(
                "authoritative source Issue CAS readback has no DataHandle"
            )
        handle_id = raw_handle.get("handle_id")
        if not isinstance(handle_id, str) or not handle_id:
            raise GitExchangeServerPlanCellularIntakeError(
                "authoritative source Issue CAS readback handle is invalid"
            )
        readback_digest = hashlib.sha256()
        readback_bytes = 0
        try:
            for chunk in client.iter_artifact_chunks(handle_id):
                readback_digest.update(chunk)
                readback_bytes += len(chunk)
        finally:
            client.release_artifact(handle_id)
        if (
            "sha256:" + readback_digest.hexdigest() != descriptor.content_digest
            or readback_bytes != descriptor.byte_count
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "authoritative source Issue CAS readback digest mismatch"
            )
        return descriptor

    async def _resolve_root(
        self,
        issue_number: int,
    ) -> tuple[int, tuple[int, ...]]:
        try:
            root, chain = await asyncio.to_thread(
                self.lineage_resolver.resolve_issue_root,
                issue_number,
            )
        except Exception as exc:
            raise RuntimeError(
                f"GitHub Issue lineage lookup failed: {type(exc).__name__}"
            ) from exc
        if (
            isinstance(root, bool)
            or not isinstance(root, int)
            or root <= 0
            or not isinstance(chain, tuple)
            or issue_number not in chain
            or chain[-1] != root
        ):
            raise GitExchangeServerPlanCellularIntakeError(
                "GitHub Issue root resolver returned an invalid parent chain"
            )
        return root, chain

    async def _find_parent_revision(
        self,
        client: PostgreSqlCellClient,
        *,
        project_ref: str,
        root_issue_ref: str,
        previous_ordinal: int,
    ) -> str:
        result = await client.execute(
            "context.revision.list",
            {"context_ref": project_ref},
        )
        revisions = result.get("revisions")
        if not isinstance(revisions, list):
            raise GitExchangeServerPlanCellularIntakeError(
                "PostgreSQL returned an invalid project revision list"
            )
        matches: list[str] = []
        for revision in revisions:
            if not isinstance(revision, Mapping):
                continue
            memberships = revision.get("memberships")
            if not isinstance(memberships, list):
                continue
            for membership in memberships:
                if not isinstance(membership, Mapping):
                    continue
                object_ref = membership.get("object_ref")
                if not isinstance(object_ref, str) or not object_ref.startswith(
                    "research-project-snapshot:"
                ):
                    continue
                snapshot = await load_research_project_snapshot_cellular(
                    object_ref,
                    postgresql_client=client,
                )
                if (
                    snapshot.repository == self.repository
                    and snapshot.root_issue_ref == root_issue_ref
                    and snapshot.cycle_ordinal == previous_ordinal
                ):
                    revision_ref = revision.get("revision_ref")
                    if isinstance(revision_ref, str):
                        matches.append(revision_ref)
        if len(matches) != 1:
            raise GitExchangeServerPlanCellularIntakeError(
                "the previous Issue-first project cycle must resolve "
                "to exactly one SQL revision"
            )
        return matches[0]


__all__ = (
    "GitExchangeServerPlanCellularIntakeError",
    "GitExchangeServerPlanProjectCellularIntake",
    "IssueRootResolver",
)
