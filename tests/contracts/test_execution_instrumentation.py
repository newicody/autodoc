from __future__ import annotations

import inspect

import pytest

from contracts.execution import (
    ExecutionFrame,
    ExecutionRecorder,
    ExecutionRecorderCapacityError,
    ObservableObject,
    current_execution_frame,
    execution_scope,
    observed_descriptor,
    observed_function,
)


class ObservedProbe(ObservableObject):
    __observed_attributes__ = frozenset({"state"})

    def __init__(self) -> None:
        self.state = "created"
        self.untracked = "private"


def test_observable_object_records_only_declared_attribute_accesses() -> None:
    recorder = ExecutionRecorder()
    probe = ObservedProbe()

    with execution_scope(recorder, component_ref="component:probe", execution_ref="execution:probe"):
        assert probe.state == "created"
        probe.state = "running"
        del probe.state
        assert probe.untracked == "private"

    observations = recorder.drain()
    assert [item.kind for item in observations if item.kind.startswith("attribute.")] == [
        "attribute.read",
        "attribute.write",
        "attribute.delete",
    ]
    assert {
        item.attribute
        for item in observations
        if item.kind.startswith("attribute.")
    } == {"state"}
    assert all(item.component_ref == "component:probe" for item in observations)
    assert all(item.execution_ref == "execution:probe" for item in observations)


def test_observable_object_preserves_descriptor_and_property_semantics() -> None:
    class Probe(ObservableObject):
        __observed_attributes__ = frozenset({"value"})

        def __init__(self) -> None:
            self._value = 1

        @property
        def value(self) -> int:
            return self._value

        @value.setter
        def value(self, new_value: int) -> None:
            self._value = new_value

    recorder = ExecutionRecorder()
    probe = Probe()
    with execution_scope(recorder, component_ref="component:property"):
        probe.value = 2
        assert probe.value == 2

    assert [item.kind for item in recorder.drain() if item.kind.startswith("attribute.")] == [
        "attribute.write",
        "attribute.read",
    ]


def test_observed_function_records_nested_call_and_return() -> None:
    @observed_function
    def calculate(value: int) -> int:
        return value * 2

    recorder = ExecutionRecorder()
    with execution_scope(recorder, component_ref="component:function", execution_ref="execution:root"):
        assert calculate(21) == 42

    observations = recorder.drain()
    start = next(item for item in observations if item.kind == "function.start")
    finish = next(item for item in observations if item.kind == "function.finish")
    assert start.kind == "function.start"
    assert finish.kind == "function.finish"
    assert start.function_ref is not None
    assert start.function_ref.endswith(":test_observed_function_records_nested_call_and_return.<locals>.calculate")
    assert finish.outcome == "completed"
    assert start.parent_execution_ref == "execution:root"


@pytest.mark.asyncio
async def test_observed_async_generator_preserves_yield_resume_protocol() -> None:
    @observed_function
    async def values():
        received = yield 1
        yield received

    recorder = ExecutionRecorder()
    with execution_scope(recorder, component_ref="component:async-generator"):
        generator = values()
        assert await generator.__anext__() == 1
        assert await generator.asend(7) == 7
        with pytest.raises(StopAsyncIteration):
            await generator.__anext__()

    observations = recorder.drain()
    assert [item.kind for item in observations if item.kind.startswith("function.")] == ["function.start", "function.finish"]
    function_events = [item for item in observations if item.kind.startswith("function.")]
    assert function_events[-1].outcome == "completed"
    assert function_events[0].execution_ref == function_events[-1].execution_ref
    assert function_events[0].parent_execution_ref is not None


def test_execution_recorder_rejects_overflow_and_keeps_selection_non_destructive() -> None:
    recorder = ExecutionRecorder(capacity=2)
    frame = ExecutionFrame(
        component_ref="component:bounded",
        execution_ref="execution:bounded",
    )
    recorder.record(kind="first", frame=frame)
    recorder.record(kind="second", frame=frame)

    with pytest.raises(ExecutionRecorderCapacityError):
        recorder.record(kind="third", frame=frame)

    selected = recorder.select(limit=1, pending_only=True, order="newest")
    assert len(selected) == 1
    assert len(recorder) == 2
    assert recorder.pending_count == 2
    assert recorder.acknowledge([selected[0].observation_ref]) == 1
    assert recorder.pending_count == 1
    assert len(recorder.select(limit=2, pending_only=True)) == 1
    assert len(recorder.select(limit=2, pending_only=False)) == 2


def test_observable_object_creation_is_linked_to_active_execution() -> None:
    recorder = ExecutionRecorder()
    with execution_scope(recorder, component_ref="component:factory", execution_ref="execution:factory"):
        probe = ObservedProbe()

    observation = next(item for item in recorder.drain() if item.kind == "object.create")
    assert observation.component_ref == "component:factory"
    assert observation.execution_ref == "execution:factory"
    assert observation.outcome.endswith(":ObservedProbe")
    assert probe.untracked == "private"


def test_observed_generator_preserves_send_and_completion_identity() -> None:
    @observed_function
    def values():
        received = yield 1
        yield received

    recorder = ExecutionRecorder()
    with execution_scope(recorder, component_ref="component:generator", execution_ref="execution:parent"):
        generator = values()
        assert next(generator) == 1
        assert generator.send(9) == 9
        with pytest.raises(StopIteration):
            next(generator)

    observations = recorder.drain()
    function_events = [item for item in observations if item.kind.startswith("function.")]
    assert [item.kind for item in function_events] == ["function.start", "function.finish"]
    assert function_events[0].execution_ref == function_events[1].execution_ref
    assert function_events[0].parent_execution_ref == "execution:parent"
    assert function_events[1].outcome == "completed"


def test_observed_descriptor_preserves_property_get_set_protocol() -> None:
    class Probe(ObservableObject):
        value = observed_descriptor(
            property(
                lambda instance: instance._value,
                lambda instance, value: setattr(instance, "_value", value),
            )
        )

        def __init__(self) -> None:
            self._value = 1

    recorder = ExecutionRecorder()
    probe = Probe()
    with execution_scope(recorder, component_ref="component:descriptor"):
        probe.value = 5
        assert probe.value == 5

    kinds = [item.kind for item in recorder.drain()]
    assert "descriptor.write" in kinds
    assert "descriptor.read" in kinds


@pytest.mark.asyncio
async def test_observed_coroutine_records_entry_suspend_resume_and_completion() -> None:
    import asyncio

    gate = asyncio.Event()

    @observed_function
    async def wait_for_gate() -> str:
        await gate.wait()
        return "released"

    assert inspect.iscoroutinefunction(wait_for_gate)
    recorder = ExecutionRecorder()
    with execution_scope(
        recorder,
        component_ref="component:coroutine",
        execution_ref="execution:parent",
    ):
        task = asyncio.create_task(wait_for_gate())
    await asyncio.sleep(0)
    assert not task.done()
    gate.set()
    assert await task == "released"

    observations = recorder.drain()
    coroutine_events = [
        item.kind for item in observations
        if item.kind.startswith("coroutine.")
    ]
    assert coroutine_events == [
        "coroutine.enter",
        "coroutine.suspend",
        "coroutine.resume",
    ]
    finish = next(item for item in observations if item.kind == "function.finish")
    assert finish.outcome == "completed"
    assert finish.parent_execution_ref == "execution:parent"
    scope_exits = [
        item for item in observations if item.kind == "execution.exit"
    ]
    assert scope_exits
    assert all(item.outcome == "completed" for item in scope_exits)


def test_current_execution_frame_exposes_only_active_scope() -> None:
    assert current_execution_frame() is None
    recorder = ExecutionRecorder()
    with execution_scope(
        recorder,
        component_ref="component:git-exchange",
        execution_ref="execution:git-scan",
        function_ref="GitExchangeComponent.tick",
    ) as frame:
        assert current_execution_frame() is frame
        assert current_execution_frame().component_ref == "component:git-exchange"
        assert current_execution_frame().execution_ref == "execution:git-scan"
    assert current_execution_frame() is None
