"""Poubelle-owned GitHub intake processing over the canonical cell access."""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Protocol

from context.context_revision_sql_authority_0287 import (
    CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
    ContextArtifactDescriptor,
)
from context.correlated_research_work_package_0287 import (
    ORIENTATION_WORK_PACKAGE_SCHEMA,
    build_copilot_orientation_source_proposal_ref,
)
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
from context.github_research_love_intake_persistence_0287 import (
    SUBJECT_CONTENT_SCHEMA,
    build_github_research_love_intake_bundle,
    persist_github_research_love_intake_cellular,
)
from context.laboratory_framework_contract_0273 import (
    LABORATORY_VISIT_REQUEST_SCHEMA,
    LaboratoryResourceBudget,
    LaboratoryVisitRequest,
)
from context.love_study_contracts_0287 import (
    LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
    LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
    LOVE_STUDIES_LABORATORY_REF,
    LOVE_STUDY_REQUEST_CONTRACT_REF,
    LOVE_STUDY_REQUEST_SCHEMA,
    LoveStudyRequest,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from context.research_project_durable_snapshot_0287 import (
    ResearchProjectSnapshot,
    load_research_project_snapshot_cellular,
    persist_research_project_snapshot_cellular,
)
from context.sdf_intake_invocation_persistence_0301 import (
    persist_sdf_intake_invocation_cellular,
)
from context.specialist_laboratory_message_v2_0287 import (
    SPECIALIST_ARTIFACT_REFERENCE_SCHEMA,
    SpecialistArtifactReference,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskRequest,
    build_stable_task_idempotency_key,
    build_stable_task_plan_ref,
    build_stable_task_ref,
)
from contracts.copilot_orientation_candidate import validate_orientation
from contracts.data_handle import DataHandle
from contracts.git_artifact_exchange import (
    validate_git_exchange_artifact,
    validate_git_exchange_artifact_v2,
)
from contracts.sdf_intake_invocation_0301 import (
    build_sdf_intake_invocation_request_from_source_artifact,
)

SOURCE_ISSUE_SNAPSHOT_SCHEMA = "missipy.github.issue.source_snapshot.v1"


class IssueRootResolver(Protocol):
    def resolve_issue_root(self, issue_number: int) -> tuple[int, tuple[int, ...]]: ...


class PoubelleIntakeError(GitExchangeArtifactRejectedError):
    """Raised when a Copilot proposal cannot be bound to durable Issue lineage."""


class PoubelleIntakeProcessor:
    """Validate and persist authoritative GitHub intake proposals."""

    def __init__(
        self,
        *,
        repository: str,
        lineage_resolver: IssueRootResolver,
        project_id: str | None = None,
        issue_reader: Callable[[str], Mapping[str, Any]] | None = None,
        base_revision_ref: str | None = None,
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
        self.lineage_resolver = lineage_resolver
        self.issue_reader = issue_reader
        if base_revision_ref is not None and not base_revision_ref.startswith(
            "context-revision:"
        ):
            raise ValueError("base_revision_ref must be a context-revision reference")
        self.base_revision_ref = base_revision_ref
        self.cell_access: Any | None = None
        self.receiver = receiver or GitExchangeServerPlanArtifactReceiver(
            repository=repository,
        )
        self.last_persistence_receipt: object | None = None
        self.last_love_intake_receipt: object | None = None

    def bind_cell_access(self, cell_access: Any) -> None:
        """Bind the Poubelle proxy's existing CELL_MESSAGE/memfd path."""
        if not callable(getattr(cell_access, "request_cell", None)):
            raise TypeError("cell_access must expose request_cell()")
        if not callable(getattr(getattr(cell_access, "data_blocks", None), "create", None)):
            raise TypeError("cell_access must expose its existing data-block access")
        if self.cell_access is not None:
            raise RuntimeError("Poubelle intake cellular access is already bound")
        self.cell_access = cell_access
        bind_receiver = getattr(self.receiver, "bind_cell_access", None)
        if callable(bind_receiver):
            bind_receiver(cell_access)

    async def __call__(
        self,
        context: GitExchangeServerPlanArtifactContext,
    ) -> Mapping[str, object]:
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
            raise PoubelleIntakeError(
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
            raise PoubelleIntakeError(
                "source and result Issue numbers must be positive integers"
            )
        source_root, source_chain = await self._resolve_root(source_number)
        result_root, result_chain = await self._resolve_root(result_number)
        if (
            source_root != result_root
            or len(result_chain) != 2
            or result_chain[-1] != result_root
        ):
            raise PoubelleIntakeError(
                "result Issue must be a direct child of the shared verified root"
            )
        root_ref = issue_ref(self.repository, source_root)
        verified_refs = tuple(
            issue_ref(self.repository, number)
            for number in dict.fromkeys((*source_chain, *result_chain))
        )
        ordinal = int(artifact["cycle_ordinal"])
        if self.cell_access is None:
            raise PoubelleIntakeError(
                "Poubelle CELL_MESSAGE/memfd access is not bound"
            )
        client = PostgreSqlCellClient(self.cell_access)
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
        return {
            "status": "proposed",
            "approval_state": "proposed",
            "project_ref": receipt.project_ref,
            "snapshot_ref": receipt.snapshot_ref,
            "revision_ref": receipt.revision_ref,
            "root_issue_ref": lineage.root_issue_ref,
            "source_issue_ref": lineage.source_issue_ref,
            "result_issue_ref": lineage.result_issue_ref,
            "cycle_ordinal": lineage.cycle_ordinal,
            "source_revision": context.source_revision,
            # The persistence primitive returns only after exact object/revision readback.
            "project_snapshot_readback_verified": True,
            "readback_verified": True,
            "analysis_dispatched": False,
            "scheduler_authorization_granted": False,
        }

    async def accept_orientation(
        self,
        context: GitExchangeCopilotOrientationArtifactContext,
    ) -> Mapping[str, object]:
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
            raise PoubelleIntakeError(
                "canonical orientation does not bind the exact server_context"
            )
        result_issue_ref = artifact.get("result_issue_ref")
        if not isinstance(result_issue_ref, str) or not result_issue_ref.strip():
            raise PoubelleIntakeError(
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
            raise PoubelleIntakeError(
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
            raise PoubelleIntakeError(
                "orientation flags, server context or response Issue identity mismatch"
            )
        request = context_payload.get("request")
        if not isinstance(request, Mapping):
            raise PoubelleIntakeError(
                "server_context has no initial request provenance"
            )
        initial_ref = request.get("initial_artifact_ref")
        initial_digest = request.get("initial_payload_digest")
        request_artifact_ref = request.get("request_artifact_ref")
        request_revision_timestamp = request.get("request_revision_timestamp")
        if request_revision_timestamp is not None and (
            not isinstance(request_revision_timestamp, str)
            or not request_revision_timestamp.endswith("Z")
        ):
            raise PoubelleIntakeError(
                "server_context request revision timestamp must be ISO-8601 UTC"
            )
        if (
            not isinstance(initial_ref, str)
            or not initial_ref
            or not isinstance(initial_digest, str)
            or len(initial_digest) != 64
            or not isinstance(request_artifact_ref, str)
            or not request_artifact_ref.startswith("github-request:")
        ):
            raise PoubelleIntakeError(
                "server_context authoritative request provenance is incomplete"
            )
        try:
            orientation_payload = validate_orientation(payload.get("orientation"))
        except (TypeError, ValueError) as exc:
            raise PoubelleIntakeError(
                f"canonical orientation failed schema validation: {exc}"
            ) from exc
        if self.base_revision_ref is None:
            raise PoubelleIntakeError(
                "configured accepted SDF intake base_revision_ref is required before durable research intake"
            )
        if self.cell_access is None:
            raise PoubelleIntakeError(
                "GitExchange CELL_MESSAGE/memfd access is not bound"
            )
        source_issue = await self._read_authoritative_source_issue(
            source_number,
            request_artifact_ref=request_artifact_ref,
            request_revision_timestamp=request_revision_timestamp,
        )
        human_request = self._parse_authoritative_issue_request(source_issue)
        source_issue_artifact = await self._persist_authoritative_source_issue(
            source_issue,
        )
        root_ref = str(artifact["root_issue_ref"])
        ordinal = int(artifact["cycle_ordinal"])
        client = PostgreSqlCellClient(self.cell_access)
        project_identity = project_ref(self.repository, root_ref)
        snapshot_source_revision = await self._find_existing_snapshot_source_revision(
            client,
            project_ref=project_identity,
            root_issue_ref=root_ref,
            cycle_ordinal=ordinal,
            copilot_artifact_ref=str(artifact["artifact_ref"]),
        )
        # The first durable project snapshot owns the observation revision.
        # Reuse it before building the immutable intake, whose work-package
        # provenance also records that commit.
        effective_source_revision = snapshot_source_revision or context.source_revision
        love_intake = await self._persist_love_research_intake(
            source_issue=source_issue,
            source_issue_artifact=source_issue_artifact,
            human_request=human_request,
            root_issue_number=int(root_ref.rsplit("/", 1)[-1]),
            root_issue_ref=root_ref,
            source_issue_ref=str(artifact["source_issue_ref"]),
            result_issue_ref=str(artifact["result_issue_ref"]),
            cycle_ordinal=ordinal,
            source_revision=effective_source_revision,
            initial_artifact_ref=initial_ref,
            orientation_artifact=artifact,
            server_context_artifact=server_context,
            orientation_artifact_ref=str(artifact["artifact_ref"]),
        )
        self.last_poubelle_intake_receipt = love_intake["receipt"].to_mapping()
        self.last_love_intake_receipt = self.last_poubelle_intake_receipt

        project_proposal = {
            "schema": "missipy.research.project_proposal.v1",
            "objective": human_request["objective"],
            "orientation": orientation_payload,
            "authoritative_source_issue": {
                "artifact_ref": source_issue_artifact.artifact_ref,
                "content_digest": source_issue_artifact.content_digest,
                "content_schema_ref": source_issue_artifact.content_schema_ref,
                "request_artifact_ref": request_artifact_ref,
                "updated_at": source_issue["updated_at"],
            },
            "github_research_love_intake": {
                "intake_ref": love_intake["receipt"].intake_ref,
                "revision_ref": love_intake["receipt"].revision_ref,
                "subject_artifact_ref": love_intake["receipt"].subject_artifact_ref,
                "work_package_ref": love_intake["work_package_ref"],
                "study_ref": love_intake["study_ref"],
                "specialist_task_ref": love_intake["task_ref"],
                "laboratory_visit_ref": love_intake["visit_ref"],
                "readback_verified": love_intake["receipt"].readback_verified,
                "proposal_only": True,
                "execution_authorized": False,
            },
        }
        root_ref = issue_ref(self.repository, source_root)
        verified_refs = tuple(
            issue_ref(self.repository, number)
            for number in dict.fromkeys((*source_chain, *result_chain))
        )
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
            source_revision=effective_source_revision,
            created_at=str(artifact["created_at"]),
            approval_state="proposed",
            proposal=project_proposal,
            parent_revision_ref=parent_revision_ref or None,
        )
        receipt = await persist_research_project_snapshot_cellular(
            snapshot,
            postgresql_client=client,
        )
        authoritative_request_digest = hashlib.sha256(
            str(source_issue["body"]).encode("utf-8")
        ).hexdigest()
        invocation = build_sdf_intake_invocation_request_from_source_artifact(
            intake_ref=love_intake["receipt"].intake_ref,
            intake_revision_ref=love_intake["receipt"].revision_ref,
            work_package_ref=love_intake["work_package_ref"],
            request_artifact_ref=request_artifact_ref,
            authoritative_request_digest=authoritative_request_digest,
            source_proposal_ref=love_intake["source_proposal_ref"],
            subject_artifact_ref=love_intake["subject_artifact_ref"],
            scientist_ref="research-scientist:sdf",
            created_at=str(source_issue["updated_at"]),
        )
        invocation_receipt = await persist_sdf_intake_invocation_cellular(
            PostgreSqlCellClient(self.cell_access),
            invocation,
        )
        if not invocation_receipt.readback_verified:
            raise PoubelleIntakeError(
                "SDF invocation PostgreSQL readback was not verified"
            )
        sdf_invocation_command = {
            "kind": "sdf.intake.invoke",
            "schema": "missipy.research.sdf_intake_invocation_command.v2",
            "invocation_ref": invocation.invocation_ref,
            "request": invocation.to_mapping(),
            "authoritative_issue": {
                **dict(source_issue),
                "body_sha256": authoritative_request_digest,
                "parsed_request": {
                    "objective": human_request["objective"],
                    "success_criteria": list(human_request["success_criteria"]),
                    "constraints": list(human_request["constraints"]),
                    "context_level": human_request["context_level"],
                },
            },
        }

        self.last_persistence_receipt = receipt
        await self.receiver(
            artifact,
            durable_project_ref=receipt.project_ref,
            durable_snapshot_ref=receipt.snapshot_ref,
            durable_revision_ref=receipt.revision_ref,
            root_issue_ref=lineage.root_issue_ref,
            source_issue_ref=lineage.source_issue_ref,
            result_issue_ref=lineage.result_issue_ref,
            source_revision=effective_source_revision,
            durable_love_intake_ref=love_intake["receipt"].intake_ref,
            durable_love_intake_revision_ref=love_intake["receipt"].revision_ref,
            love_study_ref=love_intake["study_ref"],
            specialist_task_ref=love_intake["task_ref"],
            laboratory_visit_ref=love_intake["visit_ref"],
            source_proposal_ref=love_intake["source_proposal_ref"],
        )
        return {
            "status": "proposed",
            "approval_state": "proposed",
            "project_ref": receipt.project_ref,
            "snapshot_ref": receipt.snapshot_ref,
            "revision_ref": receipt.revision_ref,
            "root_issue_ref": lineage.root_issue_ref,
            "source_issue_ref": lineage.source_issue_ref,
            "result_issue_ref": lineage.result_issue_ref,
            "cycle_ordinal": lineage.cycle_ordinal,
            "source_revision": effective_source_revision,
            "poubelle_intake_ref": love_intake["receipt"].intake_ref,
            "poubelle_intake_revision_ref": love_intake["receipt"].revision_ref,
            "intake_ref": love_intake["receipt"].intake_ref,
            "intake_revision_ref": love_intake["receipt"].revision_ref,
            "source_proposal_ref": love_intake["source_proposal_ref"],
            "sdf_invocation_command": sdf_invocation_command,
            "sdf_invocation_ref": invocation.invocation_ref,
            "sdf_invocation_readback_verified": invocation_receipt.readback_verified,
            "project_snapshot_readback_verified": True,
            "readback_verified": bool(
                love_intake["receipt"].readback_verified
                and invocation_receipt.readback_verified
            ),
            "analysis_dispatched": False,
            "scheduler_authorization_granted": False,
        }

    @staticmethod
    def _parse_authoritative_issue_request(
        source_issue: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Extract only human-authored request fields; never use Copilot advice as authority."""
        body = source_issue.get("body")
        if not isinstance(body, str) or not body.strip():
            raise PoubelleIntakeError(
                "authoritative source Issue body is empty"
            )
        matches = tuple(
            re.finditer(r"(?m)^###\s+(.+?)\s*$", body)
        )
        if not matches:
            raise PoubelleIntakeError(
                "authoritative source Issue does not use the research request form"
            )
        sections: dict[str, str] = {}
        for index, match in enumerate(matches):
            key = match.group(1).strip().casefold()
            if key in sections:
                raise PoubelleIntakeError(
                    f"authoritative source Issue repeats section {match.group(1)!r}"
                )
            end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
            sections[key] = body[match.end():end].strip()
        objective = sections.get("question ou objectif", "")
        expected_result = sections.get("résultat attendu", "")
        if not objective or not expected_result:
            raise PoubelleIntakeError(
                "authoritative source Issue requires Question ou objectif and Résultat attendu"
            )
        parameters = sections.get("paramètres et précisions", "")
        parameter_lines = tuple(
            line.strip()
            for line in parameters.splitlines()
            if line.strip()
        )
        parameter_content = tuple(
            line
            for line in parameter_lines
            if re.fullmatch(
                r"(?:contraintes|hypothèses|éléments à exclure|format attendu)\s*:",
                line,
                flags=re.IGNORECASE,
            ) is None
        )
        constraint_text = parameters.strip() if parameter_content else ""
        context_level = sections.get("niveau de contexte", "")
        if context_level not in {"Complet", "Condensé", "Minimal"}:
            raise PoubelleIntakeError(
                "authoritative source Issue requires a valid Niveau de contexte"
            )
        return {
            "objective": objective,
            "success_criteria": (expected_result,),
            "constraints": (constraint_text,) if constraint_text else (),
            "context_level": context_level,
        }

    async def _persist_love_research_intake(
        self,
        *,
        source_issue: Mapping[str, Any],
        source_issue_artifact: ContextArtifactDescriptor,
        human_request: Mapping[str, Any],
        root_issue_number: int,
        root_issue_ref: str,
        source_issue_ref: str,
        result_issue_ref: str,
        cycle_ordinal: int,
        source_revision: str,
        initial_artifact_ref: str,
        orientation_artifact: Mapping[str, Any],
        server_context_artifact: Mapping[str, Any],
        orientation_artifact_ref: str,
    ) -> dict[str, Any]:
        """Turn the exact human Issue request into an immutable, non-admitted Love intake."""
        if self.cell_access is None or self.base_revision_ref is None:
            raise PoubelleIntakeError(
                "Poubelle intake requires the bound PostgreSQL cell and configured base revision"
            )
        body = source_issue.get("body")
        request_artifact_ref = source_issue.get("request_artifact_ref")
        issue_number = source_issue.get("issue_number")
        updated_at = source_issue.get("updated_at")
        if (
            not isinstance(body, str)
            or not isinstance(request_artifact_ref, str)
            or not isinstance(issue_number, int)
            or isinstance(issue_number, bool)
            or not isinstance(updated_at, str)
            or not re.fullmatch(r"git-commit:[0-9a-f]{40}", source_revision)
        ):
            raise PoubelleIntakeError(
                "human source request identity is incomplete for Love intake"
            )
        if (
            root_issue_ref
            != f"github-frame:{self.repository}/issues/{root_issue_number}"
            or source_issue_ref
            != f"github-frame:{self.repository}/issues/{issue_number}"
            or not result_issue_ref.startswith(
                f"github-frame:{self.repository}/issues/"
            )
        ):
            raise PoubelleIntakeError(
                "Love intake Issue lineage differs from its verified GitHub frame"
            )
        request_body_sha256 = hashlib.sha256(body.encode("utf-8")).hexdigest()
        orientation_payload = orientation_artifact.get("payload")
        if not isinstance(orientation_payload, Mapping):
            raise PoubelleIntakeError(
                "canonical orientation payload is missing"
            )
        if (
            orientation_artifact.get("predecessor_ref")
            != server_context_artifact.get("artifact_ref")
            or orientation_artifact.get("predecessor_digest")
            != server_context_artifact.get("payload_digest")
        ):
            raise PoubelleIntakeError(
                "orientation does not bind the exact supplied server_context"
            )
        orientation_sha256 = orientation_artifact.get("payload_digest")
        server_context_sha256 = server_context_artifact.get("payload_digest")
        if (
            not isinstance(orientation_sha256, str)
            or not re.fullmatch(r"[0-9a-f]{64}", orientation_sha256)
            or not isinstance(server_context_sha256, str)
            or not re.fullmatch(r"[0-9a-f]{64}", server_context_sha256)
            or not source_issue_artifact.content_digest.startswith("sha256:")
        ):
            raise PoubelleIntakeError(
                "orientation, server_context or source snapshot digest is invalid"
            )
        try:
            source_proposal_ref = build_copilot_orientation_source_proposal_ref(
                repository=self.repository,
                root_issue_ref=root_issue_ref,
                source_issue_ref=source_issue_ref,
                result_issue_ref=result_issue_ref,
                cycle_ordinal=cycle_ordinal,
                request_artifact_ref=request_artifact_ref,
                request_sha256=request_body_sha256,
                source_issue_snapshot_artifact_ref=source_issue_artifact.artifact_ref,
                source_issue_snapshot_sha256=source_issue_artifact.content_digest.removeprefix("sha256:"),
                orientation_artifact_ref=orientation_artifact_ref,
                orientation_sha256=orientation_sha256,
                server_context_artifact_ref=str(
                    orientation_artifact.get("predecessor_ref", "")
                ),
                server_context_sha256=str(
                    orientation_artifact.get("predecessor_digest", "")
                ),
            )
        except (TypeError, ValueError) as exc:
            raise PoubelleIntakeError(
                f"orientation source-proposal identity is invalid: {exc}"
            ) from exc
        identity = hashlib.sha256(
            f"{request_artifact_ref}|{cycle_ordinal}|{source_proposal_ref}".encode()
        ).hexdigest()[:24]
        work_package_ref = f"research-work-package:github-{identity}"
        study_ref = f"love-study:github-{identity}"
        intake_suffix = hashlib.sha256(
            work_package_ref.encode("utf-8")
        ).hexdigest()[:20]
        intake_revision_ref = (
            f"context-revision:github-research-intake-{intake_suffix}"
        )
        subject_artifact_ref = (
            f"artifact:github-research-subject-{intake_suffix}"
        )
        subject_bytes = body.encode("utf-8")
        subject_digest = hashlib.sha256(subject_bytes).hexdigest()
        study_source_issue_ref = f"github-issue:{self.repository}#{issue_number}"
        evidence_refs = (source_issue_artifact.artifact_ref,)
        study = LoveStudyRequest(
            schema=LOVE_STUDY_REQUEST_SCHEMA,
            study_ref=study_ref,
            source_issue_ref=study_source_issue_ref,
            objective=str(human_request["objective"]),
            subject_text=body,
            constraints=tuple(human_request["constraints"]),
            success_criteria=tuple(human_request["success_criteria"]),
            context_refs=(self.base_revision_ref,),
            evidence_refs=evidence_refs,
            metadata={
                "request_artifact_ref": request_artifact_ref,
                "source_issue_title": source_issue.get("title", ""),
                "source_issue_updated_at": updated_at,
                "context_level": human_request.get("context_level", ""),
                "initial_artifact_ref": initial_artifact_ref,
                "copilot_orientation_artifact_ref": orientation_artifact_ref,
                "proposal_only": True,
                "execution_authorized": False,
            },
        )
        task_type_ref = "task-type:love.concept_analysis"
        task_ref = build_stable_task_ref(
            work_package_ref,
            study_ref,
            LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
            task_type_ref,
        )
        plan_ref = build_stable_task_plan_ref(
            work_package_ref,
            study_ref,
            LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
            task_type_ref,
        )
        mission_ref = f"mission:github-{identity}"
        conversation_ref = f"laboratory-conversation:github-{identity}"
        return_route_ref = f"route:github-research-{identity}"
        input_artifact = SpecialistArtifactReference(
            schema=SPECIALIST_ARTIFACT_REFERENCE_SCHEMA,
            artifact_ref=subject_artifact_ref,
            artifact_schema=SUBJECT_CONTENT_SCHEMA,
            producer_ref="autodoc:git-exchange",
            storage_ref=subject_artifact_ref,
            content_sha256=subject_digest,
            media_type="text/plain; charset=utf-8",
            byte_count=len(subject_bytes),
            evidence_refs=evidence_refs,
            provenance_refs=(source_issue_artifact.artifact_ref,),
        )
        task = SpecialistTaskRequest(
            schema=SPECIALIST_TASK_REQUEST_SCHEMA,
            task_ref=task_ref,
            plan_ref=plan_ref,
            mission_ref=mission_ref,
            specialist_ref=LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
            task_type_ref=task_type_ref,
            capability="love.concept_analysis",
            objective=study.objective,
            input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
            expected_output_contract_ref=LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
            conversation_ref=conversation_ref,
            return_route_ref=return_route_ref,
            constraints=study.constraints,
            success_criteria=study.success_criteria,
            context_refs=(work_package_ref,),
            evidence_refs=evidence_refs,
            input_artifact_refs=(input_artifact,),
            idempotency_key=build_stable_task_idempotency_key(
                work_package_ref,
                request_artifact_ref,
                LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
                task_type_ref,
            ),
            metadata={
                "context_revision_ref": intake_revision_ref,
                "work_package_ref": work_package_ref,
                "study_ref": study_ref,
                "proposal_only": True,
                "execution_authorized": False,
            },
        )
        visit_ref = f"laboratory-visit:github-research-{identity}"
        visit = LaboratoryVisitRequest(
            schema=LABORATORY_VISIT_REQUEST_SCHEMA,
            visit_ref=visit_ref,
            laboratory_ref=LOVE_STUDIES_LABORATORY_REF,
            specialist_ref=LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
            objective_ref=task_ref,
            source_candidate_ref=f"candidate:github-research-{identity}",
            context_generation=cycle_ordinal,
            input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
            expected_output_contract_ref=LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
            resource_budget=LaboratoryResourceBudget(
                max_followup_requests=0,
                max_specialist_messages=0,
                max_external_calls=0,
                allow_network=False,
            ),
            return_route_ref=return_route_ref,
            evidence_refs=evidence_refs,
            conversation_ref=conversation_ref,
            metadata=(
                ("context_revision_ref", intake_revision_ref),
                ("proposal_only", "true"),
                ("execution_authorized", "false"),
            ),
        )
        work_package = {
            "schema": ORIENTATION_WORK_PACKAGE_SCHEMA,
            "work_package_ref": work_package_ref,
            "repository": self.repository,
            "source_issue": {
                "number": issue_number,
                "url": source_issue["html_url"],
            },
            "root_issue_ref": root_issue_ref,
            "source_issue_ref": source_issue_ref,
            "result_issue_ref": result_issue_ref,
            "cycle_ordinal": cycle_ordinal,
            "source_candidate_ref": visit.source_candidate_ref,
            "run_id": f"run:github-research-{identity}",
            "commit_sha": source_revision.removeprefix("git-commit:"),
            "context_generation": cycle_ordinal,
            "authoritative_request": {
                "schema": "missipy.github.authoritative_request.v1",
                "artifact_ref": request_artifact_ref,
                "repository": self.repository,
                "issue_number": issue_number,
                "issue_url": source_issue["html_url"],
                "body": body,
                "body_sha256": request_body_sha256,
                "request_revision_timestamp": updated_at,
                "authoritative": True,
                "advisory_content_embedded": False,
            },
            "correlation_manifest": {
                "schema": "missipy.github.copilot_orientation_correlation_manifest.v1",
                "request_artifact_ref": request_artifact_ref,
                "request_sha256": request_body_sha256,
                "source_issue_snapshot_artifact_ref": source_issue_artifact.artifact_ref,
                "source_issue_snapshot_sha256": source_issue_artifact.content_digest.removeprefix("sha256:"),
                "orientation_artifact_ref": orientation_artifact_ref,
                "orientation_sha256": orientation_sha256,
                "server_context_artifact_ref": str(orientation_artifact.get("predecessor_ref", "")),
                "server_context_sha256": str(orientation_artifact.get("predecessor_digest", "")),
                "root_issue_ref": root_issue_ref,
                "source_issue_ref": source_issue_ref,
                "result_issue_ref": result_issue_ref,
                "cycle_ordinal": cycle_ordinal,
                "request_is_authority": True,
                "orientation_is_authority": False,
            },
            "copilot_orientation": {
                "schema": orientation_payload.get("schema"),
                "artifact_ref": orientation_artifact_ref,
                "payload_digest": orientation_sha256,
                "root_issue_ref": root_issue_ref,
                "source_issue_ref": source_issue_ref,
                "result_issue_ref": result_issue_ref,
                "cycle_ordinal": cycle_ordinal,
                "predecessor_ref": orientation_artifact.get("predecessor_ref"),
                "predecessor_digest": orientation_artifact.get("predecessor_digest"),
                "server_context_artifact_ref": orientation_artifact.get("predecessor_ref"),
                "server_context_digest": orientation_artifact.get("predecessor_digest"),
                "orientation": orientation_payload.get("orientation"),
                "proposal_only": True,
                "execution_authorized": False,
                "trusted": False,
                "usable_as_hint": True,
                "usable_as_authority": False,
            },
            "source_proposal_ref": source_proposal_ref,
            "request_authoritative": True,
            "orientation_used_as_hint_only": True,
            "context_refs": [self.base_revision_ref],
            "evidence_refs": list(evidence_refs),
        }
        client = PostgreSqlCellClient(self.cell_access)
        parent_result = await client.execute(
            "context.revision.get",
            {"revision_ref": self.base_revision_ref},
        )
        parent_revision = parent_result.get("revision")
        if (
            not isinstance(parent_revision, Mapping)
            or parent_revision.get("revision_ref") != self.base_revision_ref
            or parent_revision.get("validation_status") != "accepted"
        ):
            raise PoubelleIntakeError(
                "configured Love base revision is absent or not accepted in PostgreSQL"
            )
        data_blocks = self.cell_access.data_blocks
        subject_handle: DataHandle = data_blocks.create(
            subject_bytes,
            content_schema=SUBJECT_CONTENT_SCHEMA,
            zone="github-research-intake",
        )
        try:
            bundle = build_github_research_love_intake_bundle(
                work_package=work_package,
                study=study.to_mapping(),
                task=task.to_mapping(),
                visit=visit.to_mapping(),
                subject_handle=subject_handle,
                parent_revision=parent_revision,
                created_at=updated_at,
            )
            receipt = await persist_github_research_love_intake_cellular(
                client,
                bundle,
                subject_handle,
            )
        finally:
            data_blocks.release(subject_handle.handle_id)
        if not receipt.readback_verified:
            raise PoubelleIntakeError(
                "Love intake PostgreSQL/CAS readback was not verified"
            )
        return {
            "receipt": receipt,
            "work_package_ref": work_package_ref,
            "source_proposal_ref": source_proposal_ref,
            "study_ref": study_ref,
            "task_ref": task_ref,
            "visit_ref": visit_ref,
            "subject_artifact_ref": subject_artifact_ref,
            "intake_revision_ref": intake_revision_ref,
        }

    async def _read_authoritative_source_issue(
        self,
        issue_number: int,
        *,
        request_artifact_ref: str,
        request_revision_timestamp: str | None = None,
    ) -> dict[str, Any]:
        """Read the exact human-authored Issue version bound by the first request."""
        if self.issue_reader is None:
            raise PoubelleIntakeError(
                "authoritative GitHub Issue reader is not configured"
            )
        endpoint = f"repos/{self.repository}/issues/{issue_number}"
        try:
            raw = await asyncio.to_thread(self.issue_reader, endpoint)
        except Exception as exc:
            raise PoubelleIntakeError(
                f"authoritative source Issue read failed: {type(exc).__name__}"
            ) from exc
        if not isinstance(raw, Mapping):
            raise PoubelleIntakeError(
                "GitHub source Issue response must be an object"
            )
        if (
            isinstance(raw.get("number"), bool)
            or not isinstance(raw.get("number"), int)
            or raw.get("number") != issue_number
            or "pull_request" in raw
        ):
            raise PoubelleIntakeError(
                "GitHub source response is not the expected Issue"
            )
        repository_url = raw.get("repository_url")
        expected_repository_url = f"https://api.github.com/repos/{self.repository}"
        if (
            not isinstance(repository_url, str)
            or repository_url.rstrip("/") != expected_repository_url
        ):
            raise PoubelleIntakeError(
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
            raise PoubelleIntakeError(
                "authoritative source Issue title, body or timestamp is missing"
            )
        title = title_value.strip()
        body = self._remove_project_activity_projection(body_value)
        created_at_value = raw.get("created_at")
        if not isinstance(created_at_value, str) or not created_at_value.endswith("Z"):
            raise PoubelleIntakeError(
                "authoritative source Issue creation timestamp must be UTC"
            )
        updated_at = updated_value
        if request_revision_timestamp is not None:
            candidate_timestamps = (request_revision_timestamp,)
        else:
            # Legacy envelopes did not carry the original revision timestamp.
            candidate_timestamps = tuple(dict.fromkeys((
                created_at_value,
                updated_at,
            )))
        matching_timestamps: list[str] = []
        for candidate_timestamp in candidate_timestamps:
            if not candidate_timestamp.endswith("Z"):
                continue
            revision_digest = hashlib.sha256(
                (
                    self.repository
                    + str(issue_number)
                    + candidate_timestamp
                    + title
                    + body
                ).encode("utf-8")
            ).hexdigest()[:16]
            expected_request_ref = (
                f"github-request:{self.repository}:{issue_number}:{revision_digest}"
            )
            if request_artifact_ref == expected_request_ref:
                matching_timestamps.append(candidate_timestamp)
        if len(matching_timestamps) != 1:
            raise PoubelleIntakeError(
                "live human Issue fields no longer match the original authoritative request"
            )
        # ProjectV2 status/activity publication may change Issue.updated_at and
        # append a managed body section. Keep the immutable timestamp that
        # actually formed github-request:<repo>:<issue>:<digest>.
        request_revision_at = matching_timestamps[0]
        issue_url = raw.get("html_url")
        expected_issue_url = (
            f"https://github.com/{self.repository}/issues/{issue_number}"
        )
        if issue_url != expected_issue_url:
            raise PoubelleIntakeError(
                "GitHub source Issue URL does not match the repository/number"
            )
        return {
            "schema": SOURCE_ISSUE_SNAPSHOT_SCHEMA,
            "repository": self.repository,
            "issue_number": issue_number,
            "issue_ref": issue_ref(self.repository, issue_number),
            "request_artifact_ref": request_artifact_ref,
            "title": title,
            "body": body,
            "html_url": expected_issue_url,
            "created_at": created_at_value,
            "updated_at": request_revision_at,
        }

    @staticmethod
    def _remove_project_activity_projection(body: str) -> str:
        """Remove only MissiPy's root-Issue projection before source verification."""
        start_marker = "<!-- missipy:project-activity:v1 -->"
        end_marker = "<!-- /missipy:project-activity -->"
        starts = body.count(start_marker)
        ends = body.count(end_marker)
        if starts == 0 and ends == 0:
            return body
        if starts != 1 or ends != 1:
            raise PoubelleIntakeError(
                "source Issue has an ambiguous ProjectV2 activity projection"
            )
        start = body.index(start_marker)
        end = body.index(end_marker)
        if end < start:
            raise PoubelleIntakeError(
                "source Issue ProjectV2 activity projection markers are reversed"
            )
        trailing = body[end + len(end_marker):]
        if trailing.strip():
            raise PoubelleIntakeError(
                "source Issue has human content after the managed ProjectV2 activity section"
            )
        return body[:start].rstrip()

    async def _persist_authoritative_source_issue(
        self,
        source_issue: Mapping[str, Any],
    ) -> ContextArtifactDescriptor:
        """Persist source Issue bytes in the existing CAS through PostgreSQL cell access."""
        if self.cell_access is None:
            raise PoubelleIntakeError(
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
            raise PoubelleIntakeError(
                "authoritative source Issue descriptor readback mismatch"
            )
        content_result = await client.execute(
            "context.artifact.get",
            {"artifact_ref": descriptor.artifact_ref},
        )
        if content_result.get("artifact") != descriptor.to_mapping():
            raise PoubelleIntakeError(
                "authoritative source Issue CAS readback descriptor mismatch"
            )
        raw_handle = content_result.get("artifact_data_handle")
        if not isinstance(raw_handle, Mapping):
            raise PoubelleIntakeError(
                "authoritative source Issue CAS readback has no DataHandle"
            )
        handle_id = raw_handle.get("handle_id")
        if not isinstance(handle_id, str) or not handle_id:
            raise PoubelleIntakeError(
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
            raise PoubelleIntakeError(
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
            raise PoubelleIntakeError(
                "GitHub Issue root resolver returned an invalid parent chain"
            )
        return root, chain

    async def _find_existing_snapshot_source_revision(
        self,
        client: PostgreSqlCellClient,
        *,
        project_ref: str,
        root_issue_ref: str,
        cycle_ordinal: int,
        copilot_artifact_ref: str,
    ) -> str | None:
        """Reuse the first durable observation commit when GitExchange replays an artifact."""
        result = await client.execute(
            "context.revision.list",
            {"context_ref": project_ref},
        )
        revisions = result.get("revisions")
        if not isinstance(revisions, list):
            raise PoubelleIntakeError(
                "PostgreSQL returned an invalid project revision list"
            )
        source_revisions: set[str] = set()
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
                    and snapshot.cycle_ordinal == cycle_ordinal
                    and snapshot.copilot_artifact_ref == copilot_artifact_ref
                ):
                    source_revisions.add(snapshot.source_revision)
        if len(source_revisions) > 1:
            raise PoubelleIntakeError(
                "the same immutable Copilot artifact has conflicting durable source revisions"
            )
        return next(iter(source_revisions), None)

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
            raise PoubelleIntakeError(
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
            raise PoubelleIntakeError(
                "the previous Issue-first project cycle must resolve "
                "to exactly one SQL revision"
            )
        return matches[0]


__all__ = (
    "SOURCE_ISSUE_SNAPSHOT_SCHEMA",
    "IssueRootResolver",
    "PoubelleIntakeError",
    "PoubelleIntakeProcessor",
)
