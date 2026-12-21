"""Durable Scheduler-owned handoff record for the first Love visit.

The handler returns a typed result in memory.  This boundary archives its
LaboratoryVisitResult through the canonical Scheduler/PostgreSQL cell path,
commits an immutable context revision, then reloads the CAS bytes and verifies
every correlation field before the task outcome may be committed.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from context.context_artifact_content_store_0287 import ContextArtifactContentStore
from context.context_revision_sql_authority_0287 import (
    CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
    CONTEXT_REVISION_BUNDLE_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextArtifactDescriptor,
    ContextRevision,
    ContextRevisionMembership,
)
from context.laboratory_framework_contract_0273 import (
    LABORATORY_VISIT_RESULT_SCHEMA,
    LaboratoryVisitResult,
)
from context.love_study_contracts_0287 import (
    LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
    LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
    LOVE_STUDIES_LABORATORY_REF,
)
from context.postgresql_cell_client_0287 import (
    PostgreSqlCellClient,
    PostgreSqlCellClientError,
)
from context.specialist_laboratory_request_codec_0289 import (
    laboratory_visit_result_from_mapping,
)

LOVE_FIRST_VISIT_RESULT_PROVENANCE_SCHEMA = (
    "missipy.love.first_visit_result_provenance.v1"
)
LOVE_FIRST_VISIT_RESULT_MAX_BYTES = 8 * 1024 * 1024


class GitHubResearchLoveIntermediateResultError(RuntimeError):
    """The first visit result could not be durably written and verified."""


@dataclass(frozen=True, slots=True)
class GitHubResearchLoveIntermediateResultReceipt:
    """Verified references and identity for one first-visit result artifact."""

    scheduler_ref: str
    command_ref: str
    scheduler_task_ref: str
    attempt_ref: str
    reservation_ref: str
    scheduler_result_ref: str
    specialist_task_ref: str
    visit_ref: str
    specialist_ref: str
    laboratory_ref: str
    output_contract_ref: str
    artifact_ref: str
    revision_ref: str
    content_digest: str
    byte_count: int
    readback_verified: bool

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": LOVE_FIRST_VISIT_RESULT_PROVENANCE_SCHEMA,
            "scheduler_ref": self.scheduler_ref,
            "command_ref": self.command_ref,
            "scheduler_task_ref": self.scheduler_task_ref,
            "attempt_ref": self.attempt_ref,
            "reservation_ref": self.reservation_ref,
            "scheduler_result_ref": self.scheduler_result_ref,
            "specialist_task_ref": self.specialist_task_ref,
            "visit_ref": self.visit_ref,
            "specialist_ref": self.specialist_ref,
            "laboratory_ref": self.laboratory_ref,
            "output_contract_ref": self.output_contract_ref,
            "artifact_ref": self.artifact_ref,
            "revision_ref": self.revision_ref,
            "content_digest": self.content_digest,
            "byte_count": self.byte_count,
            "readback_verified": self.readback_verified,
        }


def love_first_visit_result_artifact_ref(attempt_ref: str) -> str:
    """Return the deterministic artifact identity for one Scheduler attempt."""
    _typed_ref("attempt_ref", attempt_ref, "scheduler-attempt:")
    digest = hashlib.sha256(attempt_ref.encode("utf-8")).hexdigest()
    return f"artifact:love-first-visit-result:{digest[:24]}"


async def persist_github_research_love_first_visit_result(
    *,
    client: PostgreSqlCellClient,
    handler_result: object,
    scheduler_ref: str,
    command_ref: str,
    scheduler_task_ref: str,
    attempt_ref: str,
    reservation_ref: str,
    scheduler_result_ref: str,
    base_revision_ref: str,
    created_at: str,
) -> GitHubResearchLoveIntermediateResultReceipt:
    """Persist, commit and read back the first Love result before task closure.

    The artifact bytes are sent as a separate memfd payload to the existing
    PostgreSQL component.  The context revision is the durable commit marker;
    no business payload is added to SchedulerTaskResult.
    """
    if not isinstance(client, PostgreSqlCellClient):
        raise TypeError("client doit être PostgreSqlCellClient")
    _typed_ref("scheduler_ref", scheduler_ref, "scheduler:")
    _typed_ref("command_ref", command_ref, "scheduler-command:")
    _typed_ref("scheduler_task_ref", scheduler_task_ref, "scheduler-task:")
    _typed_ref("attempt_ref", attempt_ref, "scheduler-attempt:")
    _typed_ref("reservation_ref", reservation_ref, "scheduler-reservation:")
    _typed_ref("scheduler_result_ref", scheduler_result_ref, "scheduler-task-result:")
    _typed_ref("base_revision_ref", base_revision_ref, "context-revision:")
    _utc("created_at", created_at)

    result, study_ref, work_package_ref, specialist_task_ref = (
        _extract_first_visit_result(handler_result)
    )
    if (
        result.specialist_ref != LOVE_CONCEPT_AFFECT_SPECIALIST_REF
        or result.laboratory_ref != LOVE_STUDIES_LABORATORY_REF
        or result.output_contract_ref
        != LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF
    ):
        raise GitHubResearchLoveIntermediateResultError(
            "la première visite ne correspond pas au spécialiste Love attendu"
        )
    if result.machine_result.get("context_revision_ref") != base_revision_ref:
        raise GitHubResearchLoveIntermediateResultError(
            "la révision de contexte du résultat spécialiste diverge "
            "de la demande admise"
        )
    visit_ref = result.visit_ref
    specialist_ref = result.specialist_ref
    laboratory_ref = result.laboratory_ref
    output_contract_ref = result.output_contract_ref
    artifact_ref = love_first_visit_result_artifact_ref(attempt_ref)
    identity_digest = hashlib.sha256(attempt_ref.encode("utf-8")).hexdigest()
    revision_ref = f"context-revision:love-first-visit-result:{identity_digest[:24]}"
    try:
        base_readback = await client.execute(
            "context.revision.get",
            {"revision_ref": base_revision_ref},
        )
    except PostgreSqlCellClientError as exc:
        raise GitHubResearchLoveIntermediateResultError(
            "la révision racine ne peut pas être relue par le composant PostgreSQL"
        ) from exc
    base_revision = base_readback.get("revision")
    if (
        not isinstance(base_revision, Mapping)
        or base_revision.get("schema") != CONTEXT_REVISION_SCHEMA
        or base_revision.get("revision_ref") != base_revision_ref
        or base_revision.get("validation_status") != "accepted"
        or not isinstance(base_revision.get("context_ref"), str)
    ):
        raise GitHubResearchLoveIntermediateResultError(
            "la révision racine doit être présente, acceptée et typée"
        )
    context_ref = base_revision["context_ref"]
    _typed_ref("context_ref", context_ref, "context:")

    payload = result.to_mapping()
    payload_bytes = json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    if not payload_bytes or len(payload_bytes) > LOVE_FIRST_VISIT_RESULT_MAX_BYTES:
        raise GitHubResearchLoveIntermediateResultError(
            "le résultat de première visite est vide ou dépasse la limite de transfert"
        )
    content_digest = "sha256:" + hashlib.sha256(payload_bytes).hexdigest()
    storage_ref = ContextArtifactContentStore.storage_ref_for_digest(content_digest)
    provenance = {
        "schema": LOVE_FIRST_VISIT_RESULT_PROVENANCE_SCHEMA,
        "scheduler_ref": scheduler_ref,
        "command_ref": command_ref,
        "scheduler_task_ref": scheduler_task_ref,
        "attempt_ref": attempt_ref,
        "reservation_ref": reservation_ref,
        "scheduler_result_ref": scheduler_result_ref,
        "specialist_task_ref": specialist_task_ref,
        "study_ref": study_ref,
        "work_package_ref": work_package_ref,
        "visit_ref": visit_ref,
        "specialist_ref": specialist_ref,
        "laboratory_ref": laboratory_ref,
        "output_contract_ref": output_contract_ref,
        "artifact_ref": artifact_ref,
        "revision_ref": revision_ref,
        "context_ref": context_ref,
        "base_revision_ref": base_revision_ref,
        "result_schema": result.schema,
        "content_digest": content_digest,
    }
    descriptor = ContextArtifactDescriptor(
        schema=CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
        artifact_ref=artifact_ref,
        content_schema_ref=LABORATORY_VISIT_RESULT_SCHEMA,
        content_digest=content_digest,
        storage_ref=storage_ref,
        media_type="application/json",
        byte_count=len(payload_bytes),
        producer_task_ref=scheduler_task_ref,
        producer_specialist_ref=specialist_ref,
        producer_laboratory_ref=laboratory_ref,
        created_at=created_at,
        metadata=provenance,
    )
    revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=revision_ref,
        context_ref=context_ref,
        parent_revision_refs=(base_revision_ref,),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=artifact_ref,
                state="active",
            ),
        ),
        validation_status="proposed",
        significance="material",
        evidence_refs=tuple(
            dict.fromkeys(
                (artifact_ref, *result.evidence_refs, *result.provenance_refs)
            )
        ),
        producer_task_ref=scheduler_task_ref,
        producer_specialist_ref=specialist_ref,
        producer_laboratory_ref=laboratory_ref,
        created_at=created_at,
        metadata={
            **provenance,
            "context_revision_parent_ref": base_revision_ref,
            "artifact_ref": artifact_ref,
            "result_content_digest": content_digest,
        },
    )

    try:
        stored = await client.execute(
            "context.artifact.put",
            {
                **descriptor.to_mapping(),
                "input_handle_id": f"block:love-first-result-{identity_digest[:24]}",
            },
            data_payload=payload_bytes,
            data_handle_id=f"block:love-first-result-{identity_digest[:24]}",
            data_content_schema=LABORATORY_VISIT_RESULT_SCHEMA,
            data_zone="love-first-visit-result",
        )
        if (
            stored.get("entity_kind") != "artifact_descriptor"
            or stored.get("entity_ref") != artifact_ref
        ):
            raise GitHubResearchLoveIntermediateResultError(
                "l'autorité PostgreSQL n'a pas confirmé le descripteur du résultat"
            )

        revision_write = await client.execute(
            "context.revision.put",
            revision.to_mapping(),
        )
        if (
            revision_write.get("entity_kind") != "context_revision"
            or revision_write.get("entity_ref") != revision_ref
        ):
            raise GitHubResearchLoveIntermediateResultError(
                "l'autorité PostgreSQL n'a pas confirmé la révision intermédiaire"
            )

        bundle = await client.execute(
            "context.revision.bundle.read",
            {"revision_ref": revision_ref},
        )
        if (
            bundle.get("schema") != CONTEXT_REVISION_BUNDLE_SCHEMA
            or not isinstance(bundle.get("revision"), Mapping)
            or not isinstance(bundle.get("artifacts"), list)
            or bundle.get("objects") != []
            or dict(bundle["revision"]) != revision.to_mapping()
        ):
            raise GitHubResearchLoveIntermediateResultError(
                "le readback du bundle SQL de première visite "
                "est incomplet ou divergent"
            )
        artifacts = bundle["artifacts"]
        if (
            len(artifacts) != 1
            or not isinstance(artifacts[0], Mapping)
            or dict(artifacts[0]) != descriptor.to_mapping()
        ):
            raise GitHubResearchLoveIntermediateResultError(
                "le bundle SQL ne référence pas exactement l'artefact attendu"
            )

        artifact_readback = await client.execute(
            "context.artifact.get",
            {"artifact_ref": artifact_ref},
        )
        raw_descriptor = artifact_readback.get("artifact")
        data_handle = artifact_readback.get("artifact_data_handle")
        readback_bytes = artifact_readback.get("artifact_data_bytes")
        if (
            not isinstance(raw_descriptor, Mapping)
            or dict(raw_descriptor) != descriptor.to_mapping()
            or not isinstance(data_handle, Mapping)
            or not isinstance(readback_bytes, bytes)
            or data_handle.get("content_schema") != LABORATORY_VISIT_RESULT_SCHEMA
            or data_handle.get("size_bytes") != len(payload_bytes)
            or data_handle.get("hash") != content_digest
            or len(readback_bytes) != len(payload_bytes)
            or "sha256:" + hashlib.sha256(readback_bytes).hexdigest()
            != content_digest
            or readback_bytes != payload_bytes
        ):
            raise GitHubResearchLoveIntermediateResultError(
                "le readback des octets CAS ne correspond pas au résultat écrit"
            )
        decoded = json.loads(readback_bytes.decode("utf-8"))
        if not isinstance(decoded, Mapping) or dict(decoded) != payload:
            raise GitHubResearchLoveIntermediateResultError(
                "le payload JSON relu diffère du résultat spécialiste"
            )
        rehydrated = laboratory_visit_result_from_mapping(decoded)
        if rehydrated != result:
            raise GitHubResearchLoveIntermediateResultError(
                "la réhydratation du résultat de première visite diverge"
            )
    except PostgreSqlCellClientError as exc:
        raise GitHubResearchLoveIntermediateResultError(
            "échec de l'écriture ou de la relecture cellulaire PostgreSQL "
            f"({type(exc).__name__})"
        ) from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise GitHubResearchLoveIntermediateResultError(
            "contrat du résultat intermédiaire invalide "
            f"({type(exc).__name__})"
        ) from exc

    return GitHubResearchLoveIntermediateResultReceipt(
        scheduler_ref=scheduler_ref,
        command_ref=command_ref,
        scheduler_task_ref=scheduler_task_ref,
        attempt_ref=attempt_ref,
        reservation_ref=reservation_ref,
        scheduler_result_ref=scheduler_result_ref,
        specialist_task_ref=specialist_task_ref,
        visit_ref=visit_ref,
        specialist_ref=specialist_ref,
        laboratory_ref=laboratory_ref,
        output_contract_ref=output_contract_ref,
        artifact_ref=artifact_ref,
        revision_ref=revision_ref,
        content_digest=content_digest,
        byte_count=len(payload_bytes),
        readback_verified=True,
    )


def _extract_first_visit_result(
    handler_result: object,
) -> tuple[LaboratoryVisitResult, str, str, str]:
    to_mapping = getattr(handler_result, "to_mapping", None)
    if not callable(to_mapping):
        raise GitHubResearchLoveIntermediateResultError(
            "le handler de première visite doit exposer to_mapping()"
        )
    raw_result = to_mapping()
    if not isinstance(raw_result, Mapping):
        raise GitHubResearchLoveIntermediateResultError(
            "le résultat du handler doit être un mapping"
        )
    if (
        raw_result.get("schema")
        != "missipy.github.research_love_first_visit_dispatch.v1"
        or raw_result.get("valid") is not True
        or raw_result.get("status") != "first-specialist-completed"
    ):
        raise GitHubResearchLoveIntermediateResultError(
            "le handler ne fournit pas une première visite Love achevée"
        )
    surface = _mapping(raw_result.get("surface"), "surface")
    study = _mapping(surface.get("study"), "study")
    first_task = _mapping(surface.get("first_task"), "first_task")
    first_visit = _mapping(surface.get("first_visit"), "first_visit")
    scheduler_receipt = _mapping(
        raw_result.get("scheduler_receipt"), "scheduler_receipt"
    )
    execution = _mapping(scheduler_receipt.get("execution"), "execution")
    result_mapping = _mapping(execution.get("result"), "execution.result")

    study_ref = _required_ref(study, "study_ref")
    work_package_ref = _required_ref(raw_result, "work_package_ref")
    specialist_task_ref = _required_ref(first_task, "task_ref", "specialist-task:")
    visit_ref = _required_ref(first_visit, "visit_ref", "laboratory-visit:")
    specialist_ref = _required_ref(first_visit, "specialist_ref", "specialist:")
    laboratory_ref = _required_ref(first_visit, "laboratory_ref", "laboratory:")
    output_contract_ref = _required_ref(
        first_task, "expected_output_contract_ref", "contract:"
    )
    if (
        first_task.get("specialist_ref") != specialist_ref
        or first_visit.get("expected_output_contract_ref") != output_contract_ref
    ):
        raise GitHubResearchLoveIntermediateResultError(
            "les identités de tâche, visite, spécialiste et contrat ne concordent pas"
        )
    try:
        result = laboratory_visit_result_from_mapping(result_mapping)
    except (KeyError, TypeError, ValueError) as exc:
        raise GitHubResearchLoveIntermediateResultError(
            "le résultat laboratoire de première visite est mal formé "
            f"({type(exc).__name__})"
        ) from exc
    expected_domain_schema = output_contract_ref.removeprefix("contract:")
    if (
        result.schema != LABORATORY_VISIT_RESULT_SCHEMA
        or result.status != "completed"
        or result.visit_ref != visit_ref
        or result.specialist_ref != specialist_ref
        or result.laboratory_ref != laboratory_ref
        or result.output_contract_ref != output_contract_ref
        or result.machine_result.get("schema") != expected_domain_schema
        or result.machine_result.get("study_ref") != study_ref
        or result.machine_result.get("specialist_ref") != specialist_ref
    ):
        raise GitHubResearchLoveIntermediateResultError(
            "le résultat laboratoire ne satisfait pas le contrat métier "
            "de première visite"
        )
    return result, study_ref, work_package_ref, specialist_task_ref


def _mapping(value: object, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise GitHubResearchLoveIntermediateResultError(
            f"{name} doit être un mapping"
        )
    return value


def _required_ref(
    values: Mapping[str, Any],
    name: str,
    prefix: str = "",
) -> str:
    value = values.get(name)
    if not isinstance(value, str) or not value.strip():
        raise GitHubResearchLoveIntermediateResultError(
            f"{name} doit être une référence typée non vide"
        )
    _typed_ref(name, value, prefix)
    return value


def _typed_ref(name: str, value: str, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or not value[len(prefix):].strip()
        or any(character.isspace() for character in value)
    ):
        raise GitHubResearchLoveIntermediateResultError(
            f"{name} doit commencer par {prefix}"
        )


def _utc(name: str, value: str) -> None:
    if (
        not isinstance(value, str)
        or "T" not in value
        or not value.endswith("Z")
    ):
        raise GitHubResearchLoveIntermediateResultError(
            f"{name} doit être une date UTC terminée par Z"
        )


__all__ = (
    "LOVE_FIRST_VISIT_RESULT_MAX_BYTES",
    "LOVE_FIRST_VISIT_RESULT_PROVENANCE_SCHEMA",
    "GitHubResearchLoveIntermediateResultError",
    "GitHubResearchLoveIntermediateResultReceipt",
    "love_first_visit_result_artifact_ref",
    "persist_github_research_love_first_visit_result",
)
