from __future__ import annotations

from abc import abstractmethod
from pathlib import Path

import pytest

from kernel.scheduler_handler_catalog import (
    HandlerCapabilityKey,
    SchedulerHandlerBinding,
    SchedulerHandlerCatalog,
)
from kernel.scheduler_handler_contract import (
    HandlerExecutionPolicy,
    HandlerIdempotencyKind,
    HandlerInformation,
    SchedulerHandler,
)


ROOT = Path(__file__).resolve().parents[2]
ARCH = ROOT / "doc/history/architecture/SCHEDULER_HANDLER_CATALOG_0287_R16_R27.md"
RULE = ROOT / "doc/history/code-rules/0287_r16_r27_scheduler_handler_catalog_rule.md"
ROADMAP = ROOT / "doc/history/architecture/SCHEDULER_HANDLER_ROADMAP_0287_R16_R26_R1.md"


class CommandA:
    pass


class ResultA:
    pass


_POLICY = HandlerExecutionPolicy(
    idempotency=HandlerIdempotencyKind.IDEMPOTENT,
    timeout_policy_ref="timeout-policy:test",
    retry_policy_ref="retry-policy:test",
    resource_profile_ref="resource-profile:test",
    laboratory_compatibility=("laboratory-kind:local",),
)


class HandlerA1(SchedulerHandler[CommandA, ResultA]):
    HANDLER_REF = "handler:test-a-v1"
    CAPABILITY_REF = "capability:test.a"
    COMMAND_TYPE = CommandA
    RESULT_TYPE = ResultA
    CONTRACT_VERSION = 1
    EXECUTION_POLICY = _POLICY
    INFORMATION = HandlerInformation(title="A v1", summary="Première version")

    async def execute(self, command: CommandA, context: object) -> ResultA:
        return ResultA()


class HandlerA2(SchedulerHandler[CommandA, ResultA]):
    HANDLER_REF = "handler:test-a-v2"
    CAPABILITY_REF = "capability:test.a"
    COMMAND_TYPE = CommandA
    RESULT_TYPE = ResultA
    CONTRACT_VERSION = 2
    EXECUTION_POLICY = _POLICY
    INFORMATION = HandlerInformation(title="A v2", summary="Seconde version")

    async def execute(self, command: CommandA, context: object) -> ResultA:
        return ResultA()


def test_catalog_is_explicit_immutable_and_resolves_exact_version(capsys) -> None:
    empty = SchedulerHandlerCatalog()
    assert len(empty) == 0
    with pytest.raises(LookupError):
        empty.resolve(
            command_type=CommandA,
            capability_ref="capability:test.a",
            contract_version=1,
        )

    catalog = SchedulerHandlerCatalog((HandlerA1, HandlerA2))
    assert len(catalog) == 2
    binding = catalog.resolve_for(
        CommandA(),
        capability_ref="capability:test.a",
        contract_version=2,
    )
    assert binding.handler_type is HandlerA2
    assert binding.descriptor.information.title == "A v2"
    assert binding.descriptor.execution_policy.resource_profile_ref == (
        "resource-profile:test"
    )
    assert capsys.readouterr().out == ""


def test_catalog_internal_indexes_cannot_be_reassigned_or_deleted() -> None:
    catalog = SchedulerHandlerCatalog((HandlerA1,))
    for name in ("_by_key", "_by_handler_ref", "_sealed"):
        with pytest.raises(AttributeError, match="immutable"):
            setattr(catalog, name, {})
        with pytest.raises(AttributeError, match="immutable"):
            delattr(catalog, name)


def test_capability_key_rejects_empty_reference_suffix() -> None:
    with pytest.raises(TypeError, match="capability_ref doit être"):
        HandlerCapabilityKey(
            command_type=CommandA,
            capability_ref="capability: ",
            contract_version=1,
        )


def test_capability_key_rejects_boolean_contract_version() -> None:
    with pytest.raises(TypeError, match="entier strictement positif"):
        HandlerCapabilityKey(
            command_type=CommandA,
            capability_ref="capability:test.a",
            contract_version=True,  # type: ignore[arg-type]
        )


def test_catalog_rejects_abstract_handler_even_with_inherited_descriptor() -> None:
    class AbstractHandler(HandlerA1):
        HANDLER_REF = "handler:test-a-abstract"
        CAPABILITY_REF = "capability:test.a.abstract"
        COMMAND_TYPE = CommandA
        RESULT_TYPE = ResultA
        CONTRACT_VERSION = 1
        EXECUTION_POLICY = _POLICY
        INFORMATION = HandlerInformation(title="Abstract", summary="Non instanciable")

        @abstractmethod
        def unfinished(self) -> None:
            ...

    with pytest.raises(TypeError, match="handler_type doit être concret"):
        SchedulerHandlerCatalog((AbstractHandler,))


def test_catalog_rejects_duplicate_capability_key() -> None:
    class DuplicateKey(SchedulerHandler[CommandA, ResultA]):
        HANDLER_REF = "handler:test-a-duplicate"
        CAPABILITY_REF = "capability:test.a"
        COMMAND_TYPE = CommandA
        RESULT_TYPE = ResultA
        CONTRACT_VERSION = 1
        EXECUTION_POLICY = _POLICY
        INFORMATION = HandlerInformation(title="Duplicate", summary="Invalide")

        async def execute(self, command: CommandA, context: object) -> ResultA:
            return ResultA()

    with pytest.raises(ValueError, match="capacité de handler déjà cataloguée"):
        SchedulerHandlerCatalog((HandlerA1, DuplicateKey))


def test_catalog_rejects_duplicate_handler_ref() -> None:
    class DuplicateRef(SchedulerHandler[CommandA, ResultA]):
        HANDLER_REF = "handler:test-a-v1"
        CAPABILITY_REF = "capability:test.other"
        COMMAND_TYPE = CommandA
        RESULT_TYPE = ResultA
        CONTRACT_VERSION = 1
        EXECUTION_POLICY = _POLICY
        INFORMATION = HandlerInformation(title="Duplicate ref", summary="Invalide")

        async def execute(self, command: CommandA, context: object) -> ResultA:
            return ResultA()

    with pytest.raises(ValueError, match="handler_ref déjà catalogué"):
        SchedulerHandlerCatalog((HandlerA1, DuplicateRef))


def test_binding_rejects_invalid_components_before_dereferencing() -> None:
    binding = SchedulerHandlerBinding.from_handler_type(HandlerA1)
    with pytest.raises(TypeError, match="key doit être"):
        SchedulerHandlerBinding(
            key=object(),  # type: ignore[arg-type]
            handler_ref=binding.handler_ref,
            handler_type=HandlerA1,
            descriptor=binding.descriptor,
        )
    with pytest.raises(TypeError, match="handler_type doit hériter"):
        SchedulerHandlerBinding(
            key=binding.key,
            handler_ref=binding.handler_ref,
            handler_type=object,  # type: ignore[arg-type]
            descriptor=binding.descriptor,
        )
    with pytest.raises(TypeError, match="descriptor doit être HandlerDescriptor"):
        SchedulerHandlerBinding(
            key=binding.key,
            handler_ref=binding.handler_ref,
            handler_type=HandlerA1,
            descriptor=object(),  # type: ignore[arg-type]
        )


def test_by_handler_ref_rejects_malformed_reference_before_lookup() -> None:
    catalog = SchedulerHandlerCatalog((HandlerA1,))
    for invalid_ref in ("handler:", "handler: ", 42):
        with pytest.raises(TypeError, match="référence handler non vide"):
            catalog.by_handler_ref(invalid_ref)  # type: ignore[arg-type]


def test_catalog_snapshot_exposes_bindings_without_mutator() -> None:
    catalog = SchedulerHandlerCatalog((HandlerA1,))
    assert catalog.snapshot()[0].handler_ref == "handler:test-a-v1"
    assert not hasattr(catalog, "register")
    assert catalog.by_handler_ref("handler:test-a-v1").handler_type is HandlerA1


def test_docs_lock_catalog_boundary_and_vispy_temporal_memory() -> None:
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    roadmap = ROADMAP.read_text(encoding="utf-8")
    for token in [
        "instances actives de `ComponentProxy`",
        "catalogue immuable",
        "aucun auto-enregistrement à l'import",
        "command_type + capability_ref + contract_version",
        "Frontière VisPy différée",
    ]:
        assert token in architecture
    for token in [
        "Ne pas étendre `kernel.Registry`",
        "Ne pas créer de `HandlerManager`",
        "Construire `SchedulerHandlerCatalog` explicitement",
        "instancier aucun handler",
    ]:
        assert token in rule
    for token in [
        "r16-r41",
        "apparitions et disparitions d'objets temporaires",
        "agrégation/dénombrement",
        "read model d'observation",
    ]:
        assert token in roadmap
