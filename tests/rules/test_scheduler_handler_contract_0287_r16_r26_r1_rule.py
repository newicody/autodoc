from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast

import pytest

from kernel.scheduler_handler_contract import (
    HandlerDescriptor,
    HandlerExecutionPolicy,
    HandlerIdempotencyKind,
    HandlerInformation,
    HandlerLifecyclePhase,
    SchedulerHandler,
    TextHandlerInformationSink,
)


ROOT = Path(__file__).resolve().parents[2]
ARCH = ROOT / "doc/history/architecture/SCHEDULER_HANDLER_STRUCTURE_LOCK_0287_R16_R26_R1.md"
RULE = ROOT / "doc/history/code-rules/0287_r16_r26_r1_scheduler_handler_contract_rule.md"
ROADMAP = ROOT / "doc/history/architecture/SCHEDULER_HANDLER_ROADMAP_0287_R16_R26_R1.md"


class ExampleCommand:
    pass


class ExampleResult:
    pass


class ExampleHandler(SchedulerHandler[ExampleCommand, ExampleResult]):
    HANDLER_REF = "handler:example"
    CAPABILITY_REF = "capability:example.execute.v1"
    COMMAND_TYPE = ExampleCommand
    RESULT_TYPE = ExampleResult
    CONTRACT_VERSION = 1
    EXECUTION_POLICY = HandlerExecutionPolicy(
        idempotency=HandlerIdempotencyKind.IDEMPOTENT,
        timeout_policy_ref="timeout-policy:example",
        retry_policy_ref="retry-policy:example",
        resource_profile_ref="resource-profile:example",
        laboratory_compatibility=("laboratory-kind:local",),
    )
    INFORMATION = HandlerInformation(
        title="Handler d'exemple",
        summary="Prouve la déclaration typée et l'information de cycle de vie.",
        started_text="Début de {handler_title} pour {command_ref}.",
        succeeded_text="Fin de {handler_title} pour {command_ref} en {elapsed_ms} ms.",
    )

    async def execute(self, command: ExampleCommand, context: object) -> ExampleResult:
        return ExampleResult()


def test_metaclass_builds_immutable_descriptor_without_launching_handler(capsys) -> None:
    descriptor = ExampleHandler.descriptor()
    assert descriptor.handler_ref == "handler:example"
    assert descriptor.capability_ref == "capability:example.execute.v1"
    assert descriptor.command_type is ExampleCommand
    assert descriptor.result_type is ExampleResult
    assert descriptor.contract_version == 1
    assert capsys.readouterr().out == ""


def test_concrete_handler_contract_attributes_cannot_be_reassigned_or_deleted() -> None:
    descriptor = ExampleHandler.descriptor()
    for name, value in (
        ("HANDLER_REF", "handler:replacement"),
        ("CAPABILITY_REF", "capability:replacement"),
        ("COMMAND_TYPE", str),
        ("RESULT_TYPE", str),
        ("CONTRACT_VERSION", 2),
        ("EXECUTION_POLICY", descriptor.execution_policy),
        ("INFORMATION", descriptor.information),
        ("__handler_descriptor__", descriptor),
    ):
        with pytest.raises(AttributeError, match="sealed"):
            setattr(ExampleHandler, name, value)
        with pytest.raises(AttributeError, match="sealed"):
            delattr(ExampleHandler, name)


def test_descriptor_notice_rejects_invalid_attribute_mappings() -> None:
    descriptor = ExampleHandler.descriptor()
    with pytest.raises(TypeError, match="attributes doit être un Mapping"):
        descriptor.notice(
            HandlerLifecyclePhase.STARTED,
            attributes=["attempt", 1],  # type: ignore[arg-type]
        )
    with pytest.raises(TypeError, match="clés de attributes"):
        descriptor.notice(
            HandlerLifecyclePhase.STARTED,
            attributes={1: "invalid"},  # type: ignore[arg-type]
        )


def test_descriptor_notice_rejects_untyped_phase_and_level() -> None:
    descriptor = ExampleHandler.descriptor()
    with pytest.raises(TypeError, match="phase doit être"):
        descriptor.notice("started")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="level doit être"):
        descriptor.notice(
            HandlerLifecyclePhase.STARTED,
            level="warning",  # type: ignore[arg-type]
        )


def test_lifecycle_attributes_render_informative_text_through_injected_sink() -> None:
    lines: list[str] = []
    sink = TextHandlerInformationSink(lines.append)
    created = ExampleHandler.lifecycle_notice(HandlerLifecyclePhase.CREATED)
    started = ExampleHandler.lifecycle_notice(
        HandlerLifecyclePhase.STARTED,
        command_ref="scheduler-command:example-1",
        task_ref="task:example-1",
        attempt=1,
    )
    succeeded = ExampleHandler.lifecycle_notice(
        HandlerLifecyclePhase.SUCCEEDED,
        command_ref="scheduler-command:example-1",
        result_ref="result:example-1",
        elapsed_ms=12,
    )
    closed = ExampleHandler.lifecycle_notice(HandlerLifecyclePhase.CLOSED)
    sink.publish(created)
    sink.publish(started)
    sink.publish(succeeded)
    sink.publish(closed)
    assert lines == [
        "[info] [created] handler:example — Handler d'exemple est prêt.",
        "[info] [started] handler:example — Début de Handler d'exemple pour scheduler-command:example-1.",
        "[info] [succeeded] handler:example — Fin de Handler d'exemple pour scheduler-command:example-1 en 12 ms.",
        "[warning] [closed] handler:example — Handler d'exemple est fermé.",
    ]


def test_lifecycle_notice_recursively_freezes_nested_attributes() -> None:
    source = {"labels": ["initial"], "metadata": {"attempt": 1}}
    notice = ExampleHandler.lifecycle_notice(
        HandlerLifecyclePhase.STARTED,
        nested=source,
    )

    source["labels"].append("mutated")
    source["metadata"]["attempt"] = 2

    nested = cast(Mapping[str, object], notice.attributes["nested"])
    labels = cast(tuple[str, ...], nested["labels"])
    metadata = cast(Mapping[str, object], nested["metadata"])
    assert labels == ("initial",)
    assert metadata["attempt"] == 1
    with pytest.raises(TypeError):
        cast(Any, metadata)["attempt"] = 3
    with pytest.raises(AttributeError):
        labels.append("mutated")  # type: ignore[attr-defined]


def test_metaclass_rejects_implicit_or_incomplete_handler_declarations() -> None:
    with pytest.raises(TypeError, match="doit déclarer explicitement"):

        class InvalidHandler(SchedulerHandler[ExampleCommand, ExampleResult]):
            async def execute(
                self,
                command: ExampleCommand,
                context: object,
            ) -> ExampleResult:
                return ExampleResult()


def test_metaclass_rejects_non_string_handler_references_without_coercion() -> None:
    with pytest.raises(TypeError, match="handler_ref doit être une chaîne"):
        class InvalidReferenceHandler(SchedulerHandler[ExampleCommand, ExampleResult]):
            HANDLER_REF = cast(Any, 123)
            CAPABILITY_REF = "capability:invalid"
            COMMAND_TYPE = ExampleCommand
            RESULT_TYPE = ExampleResult
            CONTRACT_VERSION = 1
            EXECUTION_POLICY = ExampleHandler.EXECUTION_POLICY
            INFORMATION = ExampleHandler.INFORMATION

            async def execute(
                self,
                command: ExampleCommand,
                context: object,
            ) -> ExampleResult:
                return ExampleResult()


def test_concrete_handler_cannot_bypass_declaration_with_abstract_flag() -> None:
    with pytest.raises(TypeError, match="doit déclarer explicitement"):

        class UncertifiedConcreteHandler(ExampleHandler):
            ABSTRACT_HANDLER = True

            async def execute(
                self,
                command: ExampleCommand,
                context: object,
            ) -> ExampleResult:
                return ExampleResult()


def test_typed_references_reject_empty_suffixes() -> None:
    with pytest.raises(TypeError, match="handler_ref doit commencer"):
        HandlerDescriptor(
            handler_ref="handler: ",
            capability_ref="capability:example",
            command_type=ExampleCommand,
            result_type=ExampleResult,
            contract_version=1,
            execution_policy=ExampleHandler.EXECUTION_POLICY,
            information=ExampleHandler.INFORMATION,
        )
    with pytest.raises(TypeError, match="timeout_policy_ref doit commencer"):
        HandlerExecutionPolicy(
            idempotency=HandlerIdempotencyKind.IDEMPOTENT,
            timeout_policy_ref="timeout-policy:",
            retry_policy_ref="retry-policy:example",
            resource_profile_ref="resource-profile:example",
        )


def test_advanced_policy_rejects_untyped_values() -> None:
    with pytest.raises(TypeError, match="idempotency doit être"):
        HandlerExecutionPolicy(
            idempotency="idempotent",  # type: ignore[arg-type]
            timeout_policy_ref="timeout-policy:example",
            retry_policy_ref="retry-policy:example",
            resource_profile_ref="resource-profile:example",
        )
    with pytest.raises(TypeError, match="laboratory_compatibility doit être"):
        HandlerExecutionPolicy(
            idempotency=HandlerIdempotencyKind.IDEMPOTENT,
            timeout_policy_ref="timeout-policy:example",
            retry_policy_ref="retry-policy:example",
            resource_profile_ref="resource-profile:example",
            laboratory_compatibility="laboratory-kind:local",  # type: ignore[arg-type]
        )


def test_handler_descriptor_rejects_boolean_contract_version() -> None:
    descriptor = ExampleHandler.descriptor()
    with pytest.raises(TypeError, match="entier strictement positif"):
        HandlerDescriptor(
            handler_ref=descriptor.handler_ref,
            capability_ref=descriptor.capability_ref,
            command_type=descriptor.command_type,
            result_type=descriptor.result_type,
            contract_version=True,  # type: ignore[arg-type]
            execution_policy=descriptor.execution_policy,
            information=descriptor.information,
        )


def test_information_templates_refuse_unknown_dynamic_fields() -> None:
    with pytest.raises(TypeError, match="attributs informatifs inconnus"):
        HandlerInformation(
            title="Invalide",
            summary="Test",
            started_text="{secret_value}",
        )


def test_docs_lock_scheduler_authority_handler_boundary_and_roadmap() -> None:
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    roadmap = ROADMAP.read_text(encoding="utf-8")
    for token in [
        "Scheduler = autorité unique d'orchestration",
        "métaclasse valide mais ne lance jamais",
        "Dispatcher reste mécanique et transitoire",
        "PostgreSQL reste l'autorité durable",
    ]:
        assert token in architecture
    for token in [
        "HANDLER_REF",
        "CAPABILITY_REF",
        "COMMAND_TYPE",
        "RESULT_TYPE",
        "EXECUTION_POLICY",
        "INFORMATION",
        "aucun print implicite",
    ]:
        assert token in rule
    for token in [
        "r16-r26-r1",
        "r16-r27",
        "r16-r28",
        "r16-r40",
        "prototype bout-en-bout",
    ]:
        assert token in roadmap
