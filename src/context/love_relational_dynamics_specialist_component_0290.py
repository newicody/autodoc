"""Autonomous cellular component for the second native Love specialist.

The Scheduler supplies the continuation task/visit, first-specialist result,
and study body. In production, the caller must perform admission and durable
readback before this dispatch; this component does not prove those operations.
It rebuilds the exact digest-backed source artifact and executes only the
relational-dynamics specialist. It creates no Scheduler, store, SQL connection,
resolver service, or parallel transport.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import AsyncGenerator, Mapping
from typing import Any

from context.laboratory_framework_contract_0273 import (
    LABORATORY_VISIT_RESULT_SCHEMA,
)
from context.love_study_contracts_0287 import (
    LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
    LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF,
    LOVE_STUDIES_LABORATORY_REF,
)
from context.native_love_laboratory_second_specialist_0287 import (
    NATIVE_LOVE_COLLABORATIVE_PROVIDER_REF,
    InMemoryCollaborativeLoveLaboratoryInputResolver,
    build_concept_analysis_artifact,
    build_native_love_collaborative_provider,
    concept_analysis_from_visit_result,
)
from context.specialist_laboratory_request_codec_0289 import (
    laboratory_visit_request_from_mapping,
    laboratory_visit_result_from_mapping,
    love_study_request_from_mapping,
    specialist_task_request_from_mapping,
)
from contracts.component import Component
from contracts.event import CellMessageResponse, Event, EventType
from contracts.specialist_station import SPECIALIST_STATION_COMPONENT_REF

LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF = (
    "component:specialist-love-relational-dynamics"
)
LOVE_RELATIONAL_DYNAMICS_COMMAND_SCHEMA = (
    "missipy.specialist.love_relational_dynamics.command.v1"
)
LOVE_RELATIONAL_DYNAMICS_INPUT_SCHEMA = (
    "missipy.love.relational_dynamics.input.v1"
)
LOVE_RELATIONAL_DYNAMICS_INPUT_DATA_SCHEMA = (
    "missipy.love.relational_dynamics.input_data.v1"
)
LOVE_RELATIONAL_DYNAMICS_RESULT_DATA_SCHEMA = (
    "missipy.love.relational_dynamics.result_data.v1"
)
LOVE_RELATIONAL_DYNAMICS_OUTPUT_SCHEMA = (
    "missipy.specialist.love_relational_dynamics.output.v1"
)


class LoveRelationalDynamicsSpecialistComponent(Component):
    """Run the existing second-specialist engine behind ComponentProxy."""

    name = LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF
    specialist_ref = LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF
    station_component_ref = SPECIALIST_STATION_COMPONENT_REF

    def __init__(self, *, idle_interval_seconds: float = 30.0) -> None:
        if idle_interval_seconds <= 0:
            raise ValueError("idle_interval_seconds must be positive")
        self._idle_interval_seconds = idle_interval_seconds
        self._data_blocks: Any | None = None
        self._completed = 0
        self._failed = 0

    def bind_data_blocks_access(self, access: Any) -> None:
        """Receive the existing ComponentProxy-owned memfd access facade."""
        if self._data_blocks is not None:
            raise RuntimeError("specialist memfd access is already bound")
        self._data_blocks = access

    async def initialize(self) -> None:
        """No private model, resolver service, or persistent store is created."""

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        await asyncio.Event().wait()

    async def context(self) -> dict[str, Any]:
        return {
            "schema": "missipy.specialist.component_context.v1",
            "component_ref": self.name,
            "specialist_ref": LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF,
            "laboratory_ref": LOVE_STUDIES_LABORATORY_REF,
            "capabilities": [
                "love.relational_dynamics",
                "love.source_analysis_validation",
            ],
            "provider_ref": NATIVE_LOVE_COLLABORATIVE_PROVIDER_REF,
            "backend": "stdlib_lexical_v1",
            "openvino_used": False,
            "admission_authority": "scheduler",
            "completed_visits": self._completed,
            "failed_visits": self._failed,
        }

    async def on_cell_message(self, event: Event) -> CellMessageResponse:
        """Execute one Scheduler-addressed continuation and release its input."""
        if self._data_blocks is None:
            raise RuntimeError("specialist memfd access is not bound")
        try:
            if event.dest != self.name:
                raise ValueError("specialist command targets another component")
            if event.source != "scheduler:main":
                raise PermissionError(
                    "specialist visits must be dispatched by the canonical Scheduler"
                )
            if event.metadata.get("scheduler_admission_status") != "admitted":
                raise PermissionError(
                    "specialist continuation has no Scheduler admission status"
                )
            admission_ref = event.metadata.get("scheduler_admission_ref")
            scheduler_task_ref = event.metadata.get("scheduler_task_ref")
            if (
                not isinstance(admission_ref, str)
                or not admission_ref.startswith("scheduler-reservation:")
                or not isinstance(scheduler_task_ref, str)
                or not scheduler_task_ref.startswith("scheduler-task:")
            ):
                raise PermissionError(
                    "specialist continuation requires Scheduler reservation references"
                )

            payload = event.payload
            if not isinstance(payload, Mapping):
                raise TypeError("specialist command must be an object")
            if (
                payload.get("kind") != "specialist.visit.execute"
                or payload.get("schema") != LOVE_RELATIONAL_DYNAMICS_COMMAND_SCHEMA
            ):
                raise ValueError("unsupported relational-dynamics specialist command")
            if len(event.data_handles) != 1:
                raise ValueError(
                    "relational-dynamics visit requires one input data block"
                )

            handle = event.data_handles[0]
            handle_id = payload.get("input_data_handle_id")
            if (
                handle_id != handle.handle_id
                or handle.content_schema != LOVE_RELATIONAL_DYNAMICS_INPUT_DATA_SCHEMA
            ):
                raise ValueError("specialist input DataHandle does not match command")
            if handle.size_bytes > 5_000_000:
                raise ValueError("relational-dynamics input exceeds the size limit")
            raw_data = self._data_blocks.read(handle.handle_id)
            if len(raw_data) != handle.size_bytes:
                raise ValueError("specialist input size does not match DataHandle")
            digest = "sha256:" + hashlib.sha256(raw_data).hexdigest()
            if digest != handle.hash:
                raise ValueError("specialist input digest does not match DataHandle")

            decoded = json.loads(raw_data.decode("utf-8", errors="strict"))
            if not isinstance(decoded, Mapping):
                raise TypeError("relational-dynamics input data must be an object")
            if (
                decoded.get("schema") != LOVE_RELATIONAL_DYNAMICS_INPUT_SCHEMA
                or set(decoded) != {"schema", "subject_text", "first_visit_result"}
            ):
                raise ValueError("unsupported relational-dynamics input data schema")
            subject_text = decoded.get("subject_text")
            if not isinstance(subject_text, str) or not subject_text.strip():
                raise ValueError("subject_text must be a non-empty string")

            study_mapping = payload.get("study")
            if (
                not isinstance(study_mapping, Mapping)
                or "subject_text" in study_mapping
            ):
                raise ValueError("study metadata must not carry inline subject_text")
            study = love_study_request_from_mapping(
                study_mapping,
                subject_text=subject_text,
            )
            visit = laboratory_visit_request_from_mapping(payload.get("visit"))
            task = specialist_task_request_from_mapping(payload.get("task"))
            first_result = laboratory_visit_result_from_mapping(
                decoded.get("first_visit_result")
            )

            if (
                event.metadata.get("specialist_task_ref") != task.task_ref
                or event.metadata.get("laboratory_visit_ref") != visit.visit_ref
                or event.metadata.get("scheduler_admission_status") != "admitted"
            ):
                raise PermissionError(
                    "Scheduler admission references do not match the continuation"
                )
            if (
                visit.parent_visit_ref != first_result.visit_ref
                or first_result.specialist_ref != LOVE_CONCEPT_AFFECT_SPECIALIST_REF
                or first_result.status != "completed"
                or visit.source_candidate_ref != study.study_ref
                or visit.specialist_ref != LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF
                or task.specialist_ref != LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF
                or task.task_ref != visit.objective_ref
            ):
                raise ValueError(
                    "first result, study and relational-dynamics continuation "
                    "do not match"
                )
            if first_result.schema != LABORATORY_VISIT_RESULT_SCHEMA:
                raise ValueError("unsupported first specialist result schema")

            analysis = concept_analysis_from_visit_result(first_result)
            artifact = build_concept_analysis_artifact(
                analysis,
                producer_visit_ref=first_result.visit_ref,
            )
            resolver = InMemoryCollaborativeLoveLaboratoryInputResolver(
                studies={study.study_ref: study},
                tasks={task.task_ref: task},
            )
            resolver.register_concept_analysis(analysis, artifact)
            provider = build_native_love_collaborative_provider(resolver)
            result = provider.execute(visit)

            encoded = json.dumps(
                {
                    "schema": LOVE_RELATIONAL_DYNAMICS_OUTPUT_SCHEMA,
                    "visit_ref": result.visit_ref,
                    "study_ref": study.study_ref,
                    "task_ref": task.task_ref,
                    "specialist_ref": result.specialist_ref,
                    "source_analysis_ref": analysis.analysis_ref,
                    "source_artifact_ref": artifact.artifact_ref,
                    "result": result.to_mapping(),
                    "backend": "stdlib_lexical_v1",
                    "provider_ref": NATIVE_LOVE_COLLABORATIVE_PROVIDER_REF,
                    "openvino_used": False,
                    "durable_write_performed": False,
                    "admission_granted": False,
                    "global_synthesis_created": False,
                },
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8")
            output_handle = self._data_blocks.create(
                encoded,
                content_schema=LOVE_RELATIONAL_DYNAMICS_RESULT_DATA_SCHEMA,
                zone="specialist-result",
            )
            self._completed += 1
            return CellMessageResponse(
                payload={
                    "kind": "specialist.visit.result",
                    "schema": "missipy.specialist.visit.result-envelope.v1",
                    "ok": True,
                    "visit_ref": result.visit_ref,
                    "result_handle_id": output_handle.handle_id,
                    "result_content_schema": output_handle.content_schema,
                    "result_size_bytes": output_handle.size_bytes,
                    "result_hash": output_handle.hash,
                },
                data_handles=(output_handle,),
            )
        except Exception:
            self._failed += 1
            raise
        finally:
            for input_handle in event.data_handles:
                self._data_blocks.release(input_handle.handle_id)


__all__ = [
    "LOVE_RELATIONAL_DYNAMICS_COMMAND_SCHEMA",
    "LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF",
    "LOVE_RELATIONAL_DYNAMICS_INPUT_DATA_SCHEMA",
    "LOVE_RELATIONAL_DYNAMICS_INPUT_SCHEMA",
    "LOVE_RELATIONAL_DYNAMICS_OUTPUT_SCHEMA",
    "LOVE_RELATIONAL_DYNAMICS_RESULT_DATA_SCHEMA",
    "LoveRelationalDynamicsSpecialistComponent",
]
