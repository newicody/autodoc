"""Autonomous cellular component for the first native Love specialist.

The component accepts Scheduler-admitted visit inputs that have already been
rehydrated by an authorized caller. CELL_MESSAGE carries control and contract
mappings; study text is a separate DataHandle/memfd block. It owns no SQL
resolver, Scheduler, EventBus, queue, registry, or alternate transport.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import AsyncGenerator, Mapping
from typing import Any

from context.love_study_contracts_0287 import (
    LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
    LOVE_STUDIES_LABORATORY_REF,
)
from context.native_love_laboratory_first_specialist_0287 import (
    execute_native_love_laboratory_inputs,
)
from context.specialist_laboratory_request_codec_0289 import (
    laboratory_visit_request_from_mapping,
    love_study_request_from_mapping,
    specialist_task_request_from_mapping,
)
from contracts.component import Component
from contracts.event import CellMessageResponse, Event, EventType
from contracts.specialist_station import SPECIALIST_STATION_COMPONENT_REF

LOVE_CONCEPT_AFFECT_COMPONENT_REF = (
    "component:specialist-love-concept-affect"
)
LOVE_CONCEPT_AFFECT_COMMAND_SCHEMA = (
    "missipy.specialist.love_concept_affect.command.v1"
)
LOVE_CONCEPT_AFFECT_RESULT_SCHEMA = (
    "missipy.specialist.love_concept_affect.result.v1"
)
LOVE_STUDY_TEXT_SCHEMA = "missipy.love.study.text.v1"
LOVE_SPECIALIST_RESULT_SCHEMA = "missipy.specialist.love_concept_affect.output.v1"


class LoveConceptAffectSpecialistComponent(Component):
    """Run the existing first-specialist engine behind the standard cell membrane.

    Admission and authoritative SQL rehydration happen before this component
    is addressed. This component validates the supplied contracts and their
    cross-references, but it does not claim or independently grant admission.
    """

    name = LOVE_CONCEPT_AFFECT_COMPONENT_REF
    specialist_ref = LOVE_CONCEPT_AFFECT_SPECIALIST_REF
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
        """No private runtime or model is created by this lexical backend."""

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        await asyncio.Event().wait()

    async def context(self) -> dict[str, Any]:
        return {
            "schema": "missipy.specialist.component_context.v1",
            "component_ref": self.name,
            "specialist_ref": LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
            "laboratory_ref": LOVE_STUDIES_LABORATORY_REF,
            "capabilities": [
                "love.evidence_extraction",
                "love.concept_analysis",
                "love.affect_mapping",
                "analysis.local_synthesis",
            ],
            "backend": "stdlib_lexical_v1",
            "openvino_used": False,
            "model_backend": "not_configured",
            "admission_authority": "scheduler",
            "completed_visits": self._completed,
            "failed_visits": self._failed,
        }

    async def on_cell_message(self, event: Event) -> CellMessageResponse:
        """Execute one admitted visit; release every received input block."""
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
                raise PermissionError("specialist visit has no Scheduler admission status")
            admission_ref = event.metadata.get("scheduler_admission_ref")
            scheduler_task_ref = event.metadata.get("scheduler_task_ref")
            if (
                not isinstance(admission_ref, str)
                or not admission_ref.startswith("scheduler-reservation:")
                or not isinstance(scheduler_task_ref, str)
                or not scheduler_task_ref.startswith("scheduler-task:")
            ):
                raise PermissionError(
                    "specialist visit requires Scheduler reservation references"
                )
            payload = event.payload
            if not isinstance(payload, Mapping):
                raise TypeError("specialist command must be an object")
            if (
                payload.get("kind") != "specialist.visit.execute"
                or payload.get("schema") != LOVE_CONCEPT_AFFECT_COMMAND_SCHEMA
            ):
                raise ValueError("unsupported specialist command")
            if len(event.data_handles) != 1:
                raise ValueError("specialist visit requires exactly one study text block")

            handle = event.data_handles[0]
            if (
                payload.get("subject_text_handle_id") != handle.handle_id
                or handle.content_schema != LOVE_STUDY_TEXT_SCHEMA
            ):
                raise ValueError("study text DataHandle does not match command")
            if handle.size_bytes > 4_000_000:
                raise ValueError("study text exceeds the specialist input limit")
            raw_text = self._data_blocks.read(handle.handle_id)
            if len(raw_text) != handle.size_bytes:
                raise ValueError("study text size does not match DataHandle")
            actual_digest = "sha256:" + hashlib.sha256(raw_text).hexdigest()
            if actual_digest != handle.hash:
                raise ValueError("study text digest does not match DataHandle")
            subject_text = raw_text.decode("utf-8", errors="strict")

            visit = laboratory_visit_request_from_mapping(payload.get("visit"))
            study = love_study_request_from_mapping(
                payload.get("study"),
                subject_text=subject_text,
            )
            task = specialist_task_request_from_mapping(payload.get("task"))
            if (
                event.metadata.get("specialist_task_ref") != task.task_ref
                or event.metadata.get("laboratory_visit_ref") != visit.visit_ref
            ):
                raise PermissionError(
                    "Scheduler admission references do not match the specialist visit"
                )
            result = execute_native_love_laboratory_inputs(
                request=visit,
                study=study,
                task=task,
            )
            encoded = json.dumps(
                {
                    "schema": LOVE_SPECIALIST_RESULT_SCHEMA,
                    "visit_ref": result.visit_ref,
                    "study_ref": study.study_ref,
                    "task_ref": task.task_ref,
                    "specialist_ref": result.specialist_ref,
                    "result": result.to_mapping(),
                    "backend": "stdlib_lexical_v1",
                    "openvino_used": False,
                    "durable_write_performed": False,
                    "admission_granted": False,
                },
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8")
            output_handle = self._data_blocks.create(
                encoded,
                content_schema=LOVE_CONCEPT_AFFECT_RESULT_SCHEMA,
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
    "LOVE_CONCEPT_AFFECT_COMMAND_SCHEMA",
    "LOVE_CONCEPT_AFFECT_COMPONENT_REF",
    "LOVE_CONCEPT_AFFECT_RESULT_SCHEMA",
    "LOVE_SPECIALIST_RESULT_SCHEMA",
    "LOVE_STUDY_TEXT_SCHEMA",
    "LoveConceptAffectSpecialistComponent",
]
