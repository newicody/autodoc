from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any

import pytest

from context.sdf_initial_analysis_persistence_0307 import (
    SDFInitialAnalysisIntent,
    SDFInitialAnalysisPersistenceError,
    SDFInitialAnalysisResult,
    load_sdf_initial_analysis_intent_cellular,
    load_sdf_initial_analysis_result_cellular,
    persist_sdf_initial_analysis_intent_cellular,
    persist_sdf_initial_analysis_result_cellular,
)
from context.sdf_intake_invocation_persistence_0301 import (
    persist_sdf_intake_invocation_cellular,
)
from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
)
from contracts.sdf_initial_analysis_0307 import SDF_INITIAL_ANALYSIS_SCHEMA
from contracts.sdf_intake_invocation_0301 import build_sdf_intake_invocation_request

STAMP = "2026-12-30T08:00:00Z"


def _request():
    return build_sdf_intake_invocation_request(
        intake_ref="github-research-intake:root",
        intake_revision_ref="context-revision:github-research-intake-root",
        work_package_ref="research-work-package:root",
        authoritative_request_ref="github-request:issue-42",
        authoritative_request_digest="a" * 64,
        source_proposal_ref="copilot-proposal:orientation",
        subject_artifact_ref="artifact:github-subject-root",
        scientist_ref="research-scientist:sdf",
        created_at=STAMP,
    )


def _intent(
    request,
    *,
    memory_recall_status: str = "not_configured",
    memory_source_refs: tuple[str, ...] = (),
):
    return SDFInitialAnalysisIntent(
        invocation_ref=request.invocation_ref,
        request_ref=f"llm-request:sdf-initial-analysis-{request.suffix}",
        model_ref="model:qwen3-1.7b-int4-ov",
        model_component_ref="component:llm-access",
        qualification="experimental",
        prompt_digest="b" * 64,
        timeout_seconds=180.0,
        created_at=STAMP,
        memory_recall_status=memory_recall_status,
        memory_source_refs=memory_source_refs,
    )


def _analysis() -> dict[str, object]:
    return {
        "schema": SDF_INITIAL_ANALYSIS_SCHEMA,
        "understanding": "Étudier la stabilité du matériau.",
        "orientation_assessment": "L'orientation Copilot reste consultative.",
        "research_axes": [
            {
                "title": "Modélisation thermique",
                "objective": "Construire un modèle de transfert.",
                "rationale": "Le problème porte sur la stabilité thermique.",
            }
        ],
        "assumptions": [],
        "unknowns": ["Les propriétés mesurées du matériau."],
        "questions": ["Quelles mesures sont disponibles ?"],
        "next_steps": ["Identifier les données nécessaires."],
        "resource_needs": ["Un solveur thermique à vérifier."],
    }


class _CellClient:
    supports_artifact_streams = True

    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}
        self.parent_revision = {
            "schema": "missipy.context.revision.v1",
            "revision_ref": "context-revision:github-research-intake-root",
            "context_ref": "context:love-root",
            "parent_revision_refs": ["context-revision:love-base"],
            "memberships": [],
            "validation_status": "accepted",
            "significance": "material",
            "evidence_refs": ["artifact:github-subject-root"],
            "producer_task_ref": None,
            "producer_specialist_ref": None,
            "producer_laboratory_ref": None,
            "created_at": STAMP,
            "metadata": {
                "intake_ref": "github-research-intake:root",
                "work_package_ref": "research-work-package:root",
            },
        }

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        *,
        data_handles: tuple[Any, ...] = (),
    ) -> dict[str, Any]:
        del data_handles
        if operation == "context.revision.list":
            context_ref = str(arguments["context_ref"])
            return {
                "revisions": [
                    item
                    for item in self.revisions.values()
                    if item.get("context_ref") == context_ref
                ]
            }
        if operation == "context.revision.get":
            revision_ref = str(arguments["revision_ref"])
            if revision_ref == self.parent_revision["revision_ref"]:
                return {"revision": self.parent_revision}
            return {"revision": self.revisions.get(revision_ref)}
        if operation == "context.object.get":
            return {"object": self.objects.get(str(arguments["object_ref"]))}
        if operation == "context.object.put":
            item = dict(arguments)
            object_ref = str(item["object_ref"])
            old = self.objects.get(object_ref)
            if old is not None and old != item:
                raise RuntimeError("immutable object conflict")
            self.objects[object_ref] = item
            return {"entity_ref": object_ref}
        if operation == "context.revision.put":
            item = dict(arguments)
            revision_ref = str(item["revision_ref"])
            old = self.revisions.get(revision_ref)
            if old is not None and old != item:
                raise RuntimeError("immutable revision conflict")
            self.revisions[revision_ref] = item
            return {"entity_ref": revision_ref}
        if operation == "context.revision.bundle.read":
            revision_ref = str(arguments["revision_ref"])
            revision = self.revisions.get(revision_ref)
            if revision is None:
                return {"revision": None, "objects": [], "artifacts": []}
            memberships = revision.get("memberships", [])
            refs = {
                item["object_ref"]
                for item in memberships
                if isinstance(item, Mapping)
            }
            return {
                "revision": revision,
                "objects": [
                    item for key, item in self.objects.items() if key in refs
                ],
                "artifacts": [],
                "relations": [],
                "projections": [],
            }
        raise AssertionError(f"unexpected operation: {operation}")


def test_initial_analysis_intent_and_result_are_durable_and_replay_safe() -> None:
    client = _CellClient()
    request = _request()
    intent = _intent(
        request,
        memory_recall_status="recalled",
        memory_source_refs=("sdf-memory-passage:previous-observation",),
    )
    asyncio.run(persist_sdf_intake_invocation_cellular(client, request))

    first_intent = asyncio.run(
        persist_sdf_initial_analysis_intent_cellular(client, request, intent)
    )
    replayed_intent = asyncio.run(
        persist_sdf_initial_analysis_intent_cellular(client, request, intent)
    )
    restored_intent = asyncio.run(
        load_sdf_initial_analysis_intent_cellular(client, request)
    )
    assert first_intent.readback_verified is True
    assert first_intent.replayed is False
    assert replayed_intent.replayed is True
    assert restored_intent == intent
    assert restored_intent.memory_recall_status == "recalled"
    assert restored_intent.memory_source_refs == (
        "sdf-memory-passage:previous-observation",
    )
    assert client.revisions[intent.intent_revision_ref]["evidence_refs"][-1] == (
        "sdf-memory-passage:previous-observation"
    )

    result = SDFInitialAnalysisResult(
        intent_ref=intent.intent_ref,
        outcome="valid",
        observed_at="2026-12-30T08:01:00Z",
        raw_output=json.dumps(
            _analysis(),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ),
        analysis=_analysis(),
        validation_error=None,
        error_type=None,
        backend="openvino-genai",
        model_revision="local-installation-unpinned",
        qualification="experimental",
    )
    persisted = asyncio.run(
        persist_sdf_initial_analysis_result_cellular(
            client, request, intent, result
        )
    )
    replayed = asyncio.run(
        persist_sdf_initial_analysis_result_cellular(
            client, request, intent, result
        )
    )
    restored = asyncio.run(
        load_sdf_initial_analysis_result_cellular(client, request)
    )

    assert persisted.readback_verified is True
    assert persisted.replayed is False
    assert replayed.replayed is True
    assert restored == (intent, result)
    assert len(client.revisions) == 3


def test_memory_refs_require_a_verified_recall_status() -> None:
    request = _request()
    with pytest.raises(SDFInitialAnalysisPersistenceError):
        _intent(
            request,
            memory_source_refs=("sdf-memory-passage:previous-observation",),
        )


def test_sdf_initial_analysis_calls_bound_llm_once_and_replays_durable_result() -> None:
    client = _CellClient()
    request = _request()
    asyncio.run(persist_sdf_intake_invocation_cellular(client, request))
    component = SDFResearchSpecialistComponent(
        llm_access_bindings=(
            ("model:qwen3-1.7b-int4-ov", "component:llm-access", "experimental"),
        ),
        initial_analysis_settings={
            "enabled": True,
            "model_ref": "model:qwen3-1.7b-int4-ov",
            "allow_experimental": True,
            "timeout_seconds": 180,
            "max_calls_per_invocation": 1,
            "max_prompt_chars": 32768,
        },
    )
    generated: list[dict[str, Any]] = []

    async def generate_with_llm(**kwargs: Any) -> Any:
        generated.append(dict(kwargs))
        return SimpleNamespace(
            text=json.dumps(
                _analysis(),
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ),
            backend="test-openvino-genai",
            metadata={"model_revision": "test-model-revision"},
        )

    component.generate_with_llm = generate_with_llm
    empty_catalogue = SimpleNamespace(to_mapping=dict)
    task = SimpleNamespace(
        task_ref="task:sdf-initial-analysis-test",
        objective="Étudier la stabilité du matériau.",
        capability="materials.thermal-stability",
        task_type_ref="task-type:research",
        context_refs=(),
        evidence_refs=(),
    )
    arguments = {
        "client": client,
        "request": request,
        "authoritative_issue": {
            "issue_ref": "github-issue:42",
            "title": "Stabilité thermique",
            "body": "Étudier la stabilité thermique du matériau.",
        },
        "parsed_request": {"objective": task.objective},
        "orientation": {"proposal": "Comparer les modèles thermiques."},
        "task": task,
        "candidate_ref": "sdf-candidate:initial-analysis-test",
        "laboratory_catalog": empty_catalogue,
        "owned_executor_catalog": empty_catalogue,
        "blueprints": empty_catalogue,
        "machine_context": {},
        "memory_provision_status": "unavailable",
        "problem_memory_status": "unavailable",
        "exclude_memory_source_ref": None,
    }

    first = asyncio.run(component._run_initial_analysis(**arguments))
    replay = asyncio.run(component._run_initial_analysis(**arguments))

    assert first["status"] == "started"
    assert first["analysis_started"] is True
    assert first["result_readback_verified"] is True
    assert replay["status"] == "started"
    assert replay["result_readback_verified"] is True
    assert len(generated) == 1
    assert generated[0]["model_ref"] == "model:qwen3-1.7b-int4-ov"
    assert generated[0]["allow_experimental"] is True
    prompt = generated[0]["prompt"]
    assert all(name in prompt for name in ("Relay", "Kiosk", "Metro Opera"))
    assert '"relationship":"optional_independent_component_consumed_by_sdf"' in prompt
    assert '"consumer_specialist_ref":"specialist:sdf"' in prompt
    assert prompt.count('"interaction_boundary":"scheduler_b.cell_message"') == 3
    assert '"availability":"not_observed"' in prompt
    assert '"component_ref":null' in prompt
    assert "Les relations fonctionnelles du SDF avec Relay, Kiosk et Metro Opera" in prompt
    assert generated[0]["context"]["scheduler_authorization_granted"] is False
    analysis_objects = [
        item
        for item in client.objects.values()
        if item.get("object_kind")
        in {"sdf_initial_analysis_intent", "sdf_initial_analysis_result"}
    ]
    assert len(analysis_objects) == 2
    assert all(
        item.get("metadata", {}).get("scheduler_authorization_granted") is False
        for item in analysis_objects
    )


def test_an_intent_without_a_result_is_detectable_and_never_implicit_success() -> None:
    client = _CellClient()
    request = _request()
    intent = _intent(request)
    asyncio.run(persist_sdf_intake_invocation_cellular(client, request))
    asyncio.run(
        persist_sdf_initial_analysis_intent_cellular(client, request, intent)
    )

    assert asyncio.run(
        load_sdf_initial_analysis_result_cellular(client, request)
    ) is None


def test_initial_analysis_result_cannot_replace_an_immutable_outcome() -> None:
    client = _CellClient()
    request = _request()
    intent = _intent(request)
    asyncio.run(persist_sdf_intake_invocation_cellular(client, request))
    asyncio.run(
        persist_sdf_initial_analysis_intent_cellular(client, request, intent)
    )
    first = SDFInitialAnalysisResult(
        intent_ref=intent.intent_ref,
        outcome="invalid",
        observed_at="2026-12-30T08:01:00Z",
        raw_output="not-json",
        analysis=None,
        validation_error="SDFInitialAnalysisContractError",
        error_type=None,
        backend="openvino-genai",
        model_revision="local-installation-unpinned",
        qualification="experimental",
    )
    asyncio.run(
        persist_sdf_initial_analysis_result_cellular(
            client, request, intent, first
        )
    )
    changed = SDFInitialAnalysisResult(
        intent_ref=intent.intent_ref,
        outcome="invalid",
        observed_at="2026-12-30T08:01:01Z",
        raw_output="still-not-json",
        analysis=None,
        validation_error="SDFInitialAnalysisContractError",
        error_type=None,
        backend="openvino-genai",
        model_revision="local-installation-unpinned",
        qualification="experimental",
    )
    with pytest.raises(SDFInitialAnalysisPersistenceError, match="collision"):
        asyncio.run(
            persist_sdf_initial_analysis_result_cellular(
                client, request, intent, changed
            )
        )
