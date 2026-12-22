from __future__ import annotations

import contextvars
import functools
import inspect
import math
import time
import uuid
from collections import deque
from collections.abc import Callable, Coroutine, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, TypeVar

F = TypeVar("F", bound=Callable[..., Any])

@dataclass(frozen=True, slots=True)
class ExecutionFrame:
    component_ref: str
    execution_ref: str
    parent_execution_ref: str | None = None
    function_ref: str | None = None

@dataclass(frozen=True, slots=True)
class ExecutionObservation:
    observation_ref: str
    kind: str
    component_ref: str
    execution_ref: str
    parent_execution_ref: str | None
    function_ref: str | None
    object_ref: str | None
    attribute: str | None
    outcome: str
    duration_ns: int
    observed_at_ns: int

class ExecutionRecorderCapacityError(RuntimeError):
    """Raised rather than silently discarding an unacknowledged observation."""


class ExecutionRecorder:
    """Bounded in-memory store with non-destructive selection and explicit acknowledgement."""

    def __init__(self, *, capacity: int = 4096) -> None:
        if isinstance(capacity, bool) or not isinstance(capacity, int):
            raise TypeError("capacity must be an integer")
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self.capacity = capacity
        self._observations: deque[ExecutionObservation] = deque()
        self._acknowledged: set[str] = set()
        self.dropped_count = 0

    def record(
        self,
        *,
        kind: str,
        frame: ExecutionFrame,
        object_ref: str | None = None,
        attribute: str | None = None,
        outcome: str = "observed",
        duration_ns: int = 0,
    ) -> None:
        if len(self._observations) >= self.capacity:
            raise ExecutionRecorderCapacityError(
                f"execution observation store is full ({self.capacity} records)"
            )
        self._observations.append(
            ExecutionObservation(
                observation_ref=f"python-execution:{uuid.uuid4().hex}",
                kind=kind,
                component_ref=frame.component_ref,
                execution_ref=frame.execution_ref,
                parent_execution_ref=frame.parent_execution_ref,
                function_ref=frame.function_ref,
                object_ref=object_ref,
                attribute=attribute,
                outcome=outcome,
                duration_ns=max(0, duration_ns),
                observed_at_ns=time.monotonic_ns(),
            )
        )

    def select(
        self,
        *,
        limit: int = 100,
        pending_only: bool = True,
        after_ref: str | None = None,
        order: str = "oldest",
        since_monotonic_ns: int | None = None,
        period_seconds: float | None = None,
        now_monotonic_ns: int | None = None,
    ) -> tuple[ExecutionObservation, ...]:
        """Select retained observations without consuming or acknowledging them."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("limit must be a non-negative integer")
        if order not in {"oldest", "newest"}:
            raise ValueError("order must be 'oldest' or 'newest'")
        if since_monotonic_ns is not None and (
            isinstance(since_monotonic_ns, bool)
            or not isinstance(since_monotonic_ns, int)
            or since_monotonic_ns < 0
        ):
            raise ValueError("since_monotonic_ns must be a non-negative integer or None")
        if period_seconds is not None and (
            isinstance(period_seconds, bool)
            or not isinstance(period_seconds, (int, float))
            or not math.isfinite(float(period_seconds))
            or period_seconds <= 0
        ):
            raise ValueError("period_seconds must be positive or None")
        if limit == 0:
            return ()
        selected: list[ExecutionObservation] = []
        after_reached = after_ref is None
        items = tuple(self._observations)
        if order == "newest":
            items = tuple(reversed(items))
        if after_ref is not None and not any(
            item.observation_ref == after_ref for item in items
        ):
            return ()
        now_ns = time.monotonic_ns() if now_monotonic_ns is None else now_monotonic_ns
        cutoff_ns = (
            now_ns - int(period_seconds * 1_000_000_000)
            if period_seconds is not None else None
        )
        for item in items:
            if not after_reached:
                if item.observation_ref == after_ref:
                    after_reached = True
                continue
            if pending_only and item.observation_ref in self._acknowledged:
                continue
            if since_monotonic_ns is not None and item.observed_at_ns < since_monotonic_ns:
                continue
            if cutoff_ns is not None and item.observed_at_ns < cutoff_ns:
                continue
            selected.append(item)
            if len(selected) >= limit:
                break
        return tuple(selected)

    def acknowledge(self, observation_refs: Sequence[str]) -> int:
        """Mark explicitly transmitted references; records remain retained in memory."""
        retained = {item.observation_ref for item in self._observations}
        accepted = {
            ref for ref in observation_refs
            if isinstance(ref, str) and ref in retained
        }
        before = len(self._acknowledged)
        self._acknowledged.update(accepted)
        return len(self._acknowledged) - before

    def snapshot(self) -> tuple[ExecutionObservation, ...]:
        return tuple(self._observations)

    def drain(self, *, limit: int | None = None) -> tuple[ExecutionObservation, ...]:
        """Compatibility alias: historically destructive; now deliberately non-destructive."""
        return self.select(
            limit=self.capacity if limit is None else limit,
            pending_only=False,
        )

    @property
    def pending_count(self) -> int:
        return sum(
            item.observation_ref not in self._acknowledged
            for item in self._observations
        )

    @property
    def acknowledged_count(self) -> int:
        return sum(
            item.observation_ref in self._acknowledged
            for item in self._observations
        )

    def __len__(self) -> int:
        return len(self._observations)

_active_recorder: contextvars.ContextVar[ExecutionRecorder | None] = (
    contextvars.ContextVar(
        "missipy_execution_recorder", default=None
    )
)
_active_frame: contextvars.ContextVar[ExecutionFrame | None] = contextvars.ContextVar(
    "missipy_execution_frame", default=None
)

@contextmanager
def execution_scope(
    recorder: ExecutionRecorder,
    *,
    component_ref: str,
    execution_ref: str | None = None,
    function_ref: str | None = None,
):
    """Bind observation to the current task without global tracing hooks."""
    parent = _active_frame.get()
    frame = ExecutionFrame(
        component_ref=component_ref,
        execution_ref=execution_ref or f"execution:{uuid.uuid4().hex}",
        parent_execution_ref=parent.execution_ref if parent else None,
        function_ref=function_ref,
    )
    recorder_token = _active_recorder.set(recorder)
    frame_token = _active_frame.set(frame)
    started_ns = time.monotonic_ns()
    recorder.record(kind="execution.enter", frame=frame)
    outcome = "completed"
    try:
        yield frame
    except BaseException:
        outcome = "raised"
        raise
    finally:
        recorder.record(
            kind="execution.exit",
            frame=frame,
            outcome=outcome,
            duration_ns=time.monotonic_ns() - started_ns,
        )
        _active_frame.reset(frame_token)
        _active_recorder.reset(recorder_token)

def current_execution_frame() -> ExecutionFrame | None:
    """Return the active component/execution identity for trusted nested services."""
    return _active_frame.get()


def _record(
    kind: str,
    *,
    object_ref: str | None = None,
    attribute: str | None = None,
    outcome: str = "observed",
    duration_ns: int = 0,
) -> None:
    recorder = _active_recorder.get()
    frame = _active_frame.get()
    if recorder is not None and frame is not None:
        recorder.record(
            kind=kind,
            frame=frame,
            object_ref=object_ref,
            attribute=attribute,
            outcome=outcome,
            duration_ns=duration_ns,
        )

class ObservableObject:
    """Opt-in attribute instrumentation configured on the class at definition.

    Subclasses declare names in __observed_attributes__. Values are never
    inspected or serialized; hooks only record access metadata when an
    execution_scope is active.
    """

    __observed_attributes__: frozenset[str] = frozenset()

    def __new__(cls, *args: Any, **kwargs: Any):
        instance = super().__new__(cls)
        _record(
            "object.create",
            object_ref=f"object:{id(instance):x}",
            outcome=f"{cls.__module__}:{cls.__qualname__}",
        )
        return instance

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        names = cls.__dict__.get("__observed_attributes__", frozenset())
        if not isinstance(names, (set, frozenset, tuple)):
            raise TypeError("__observed_attributes__ must be a set, frozenset or tuple")
        if any(not isinstance(name, str) or not name for name in names):
            raise ValueError("observed attribute names must be non-empty strings")
        cls.__observed_attributes__ = frozenset(names)

    def __getattribute__(self, name: str) -> Any:
        value = object.__getattribute__(self, name)
        observed = object.__getattribute__(self, "__observed_attributes__")
        if name in observed:
            _record("attribute.read", object_ref=f"object:{id(self):x}", attribute=name)
        return value

    def __setattr__(self, name: str, value: Any) -> None:
        object.__setattr__(self, name, value)
        observed = type(self).__observed_attributes__
        if name in observed:
            _record(
                "attribute.write",
                object_ref=f"object:{id(self):x}",
                attribute=name,
            )

    def __delattr__(self, name: str) -> None:
        observed = type(self).__observed_attributes__
        object.__delattr__(self, name)
        if name in observed:
            _record(
                "attribute.delete",
                object_ref=f"object:{id(self):x}",
                attribute=name,
            )

class ObservedDescriptor:
    """Transparent descriptor wrapper that observes get, set and delete hooks."""

    def __init__(self, descriptor: Any) -> None:
        if not hasattr(descriptor, "__get__"):
            raise TypeError("descriptor must implement __get__")
        self._descriptor = descriptor
        self._name = getattr(descriptor, "__name__", type(descriptor).__name__)

    def __set_name__(self, owner: type[Any], name: str) -> None:
        self._name = name
        set_name = getattr(self._descriptor, "__set_name__", None)
        if callable(set_name):
            set_name(owner, name)

    def __get__(self, instance: Any, owner: type[Any] | None = None) -> Any:
        value = self._descriptor.__get__(instance, owner)
        if instance is not None:
            _record(
                "descriptor.read",
                object_ref=f"object:{id(instance):x}",
                attribute=self._name,
            )
        return value

    def __set__(self, instance: Any, value: Any) -> None:
        setter = getattr(self._descriptor, "__set__", None)
        if not callable(setter):
            raise AttributeError(f"{self._name} is read-only")  # noqa: TRY004 - descriptor assignment must preserve Python attribute semantics
        setter(instance, value)
        _record(
            "descriptor.write",
            object_ref=f"object:{id(instance):x}",
            attribute=self._name,
        )

    def __delete__(self, instance: Any) -> None:
        deleter = getattr(self._descriptor, "__delete__", None)
        if not callable(deleter):
            raise AttributeError(f"{self._name} cannot be deleted")  # noqa: TRY004 - descriptor deletion must preserve Python attribute semantics
        deleter(instance)
        _record(
            "descriptor.delete",
            object_ref=f"object:{id(instance):x}",
            attribute=self._name,
        )


def observed_descriptor(descriptor: Any) -> ObservedDescriptor:
    """Wrap a Python descriptor without changing its get/set/delete contract."""
    return ObservedDescriptor(descriptor)


class _ObservedGenerator:
    def __init__(
        self,
        generator: Any,
        recorder: ExecutionRecorder,
        component_ref: str,
        function_ref: str,
        parent_execution_ref: str,
    ) -> None:
        self._generator = generator
        self._recorder = recorder
        self._component_ref = component_ref
        self._function_ref = function_ref
        self._parent_execution_ref = parent_execution_ref
        self._execution_ref = f"execution:{uuid.uuid4().hex}"
        self._started = False
        self._finished = False
        self._started_ns = 0

    def __iter__(self):
        return self

    def _finish(self, outcome: str) -> None:
        if not self._finished:
            self._finished = True
            frame = ExecutionFrame(
                self._component_ref,
                self._execution_ref,
                self._parent_execution_ref,
                self._function_ref,
            )
            self._recorder.record(
                kind="function.finish",
                frame=frame,
                outcome=outcome,
                duration_ns=time.monotonic_ns() - self._started_ns,
            )

    def _invoke(self, method: Callable[..., Any], *args: Any) -> Any:
        if not self._started:
            self._started = True
            self._started_ns = time.monotonic_ns()
            frame = ExecutionFrame(
                self._component_ref,
                self._execution_ref,
                self._parent_execution_ref,
                self._function_ref,
            )
            self._recorder.record(kind="function.start", frame=frame)
        with execution_scope(
            self._recorder,
            component_ref=self._component_ref,
            execution_ref=self._execution_ref,
            function_ref=self._function_ref,
        ):
            try:
                result = method(*args)
            except StopIteration:
                self._finish("completed")
                raise
            except BaseException:
                self._finish("raised")
                raise
        if self._generator.gi_frame is None:
            self._finish("completed")
        return result

    def __next__(self) -> Any:
        return self._invoke(next, self._generator)

    def send(self, value: Any) -> Any:
        return self._invoke(self._generator.send, value)

    def throw(self, *args: Any) -> Any:
        return self._invoke(self._generator.throw, *args)

    def close(self) -> None:
        try:
            self._invoke(self._generator.close)
        finally:
            if self._started:
                self._finish("closed")


class _ObservedAsyncGenerator:
    def __init__(
        self,
        generator: Any,
        recorder: ExecutionRecorder,
        component_ref: str,
        function_ref: str,
        parent_execution_ref: str,
    ) -> None:
        self._generator = generator
        self._recorder = recorder
        self._component_ref = component_ref
        self._function_ref = function_ref
        self._parent_execution_ref = parent_execution_ref
        self._execution_ref = f"execution:{uuid.uuid4().hex}"
        self._started = False
        self._finished = False
        self._started_ns = 0

    def __aiter__(self):
        return self

    def _finish(self, outcome: str) -> None:
        if not self._finished:
            self._finished = True
            frame = ExecutionFrame(self._component_ref, self._execution_ref, self._parent_execution_ref, self._function_ref)
            self._recorder.record(
                kind="function.finish",
                frame=frame,
                outcome=outcome,
                duration_ns=time.monotonic_ns() - self._started_ns,
            )

    async def _invoke(self, method: Callable[..., Any], *args: Any) -> Any:
        first_invocation = not self._started
        if first_invocation:
            self._started = True
            self._started_ns = time.monotonic_ns()
            frame = ExecutionFrame(self._component_ref, self._execution_ref, self._parent_execution_ref, self._function_ref)
            self._recorder.record(kind="function.start", frame=frame)
        with execution_scope(
            self._recorder,
            component_ref=self._component_ref,
            execution_ref=self._execution_ref,
            function_ref=self._function_ref,
        ) as frame:
            self._recorder.record(
                kind="coroutine.enter" if first_invocation else "coroutine.resume",
                frame=frame,
            )
            try:
                result = await method(*args)
            except StopAsyncIteration:
                self._finish("completed")
                raise
            except BaseException:
                self._finish("raised")
                raise
            self._recorder.record(kind="coroutine.suspend", frame=frame)
            return result

    async def __anext__(self) -> Any:
        return await self._invoke(self._generator.__anext__)

    async def asend(self, value: Any) -> Any:
        return await self._invoke(self._generator.asend, value)

    async def athrow(self, *args: Any) -> Any:
        return await self._invoke(self._generator.athrow, *args)

    async def aclose(self) -> None:
        try:
            await self._invoke(self._generator.aclose)
        finally:
            if self._started:
                self._finish("closed")


class _ObservedCoroutine(Coroutine[Any, Any, Any]):
    """Drive a coroutine one task step at a time and observe suspend/resume."""

    def __init__(
        self,
        coroutine: Any,
        recorder: ExecutionRecorder,
        component_ref: str,
        function_ref: str,
        parent_execution_ref: str,
    ) -> None:
        self._coroutine = coroutine
        self._iterator = coroutine.__await__()
        self._recorder = recorder
        self._component_ref = component_ref
        self._function_ref = function_ref
        self._parent_execution_ref = parent_execution_ref
        self._execution_ref = f"execution:{uuid.uuid4().hex}"
        self._started = False
        self._finished = False
        self._started_ns = 0

    def __await__(self):
        return self

    def __iter__(self):
        return self

    def __next__(self) -> Any:
        return self.send(None)

    def _frame(self) -> ExecutionFrame:
        return ExecutionFrame(
            self._component_ref,
            self._execution_ref,
            self._parent_execution_ref,
            self._function_ref,
        )

    def _finish(self, outcome: str) -> None:
        if self._finished:
            return
        self._finished = True
        self._recorder.record(
            kind="function.finish",
            frame=self._frame(),
            outcome=outcome,
            duration_ns=time.monotonic_ns() - self._started_ns,
        )

    def _step(self, method: Callable[..., Any], *args: Any) -> Any:
        completed: StopIteration | None = None
        yielded: Any = None
        with execution_scope(
            self._recorder,
            component_ref=self._component_ref,
            execution_ref=self._execution_ref,
            function_ref=self._function_ref,
        ) as frame:
            if not self._started:
                self._started = True
                self._started_ns = time.monotonic_ns()
                self._recorder.record(kind="function.start", frame=frame)
                self._recorder.record(kind="coroutine.enter", frame=frame)
            else:
                self._recorder.record(kind="coroutine.resume", frame=frame)
            try:
                yielded = method(*args)
            except StopIteration as stop:
                self._finish("completed")
                completed = stop
            except BaseException:
                self._finish("raised")
                raise
            else:
                self._recorder.record(kind="coroutine.suspend", frame=frame)
        if completed is not None:
            raise completed
        return yielded

    def send(self, value: Any) -> Any:
        return self._step(self._iterator.send, value)

    def throw(self, typ: Any, val: Any = None, tb: Any = None) -> Any:
        if val is None and tb is None:
            return self._step(self._iterator.throw, typ)
        if tb is None:
            return self._step(self._iterator.throw, typ, val)
        return self._step(self._iterator.throw, typ, val, tb)

    def close(self) -> None:
        try:
            self._coroutine.close()
        finally:
            if self._started:
                self._finish("closed")


def observed_function(function: F) -> F:
    """Observe selected calls without changing execution protocols."""
    function_ref = f"{function.__module__}:{function.__qualname__}"
    if inspect.isasyncgenfunction(function):
        @functools.wraps(function)
        def async_generator_wrapper(*args: Any, **kwargs: Any):
            recorder = _active_recorder.get()
            frame = _active_frame.get()
            generator = function(*args, **kwargs)
            if recorder is None or frame is None:
                return generator
            return _ObservedAsyncGenerator(
                generator,
                recorder,
                frame.component_ref,
                function_ref,
                frame.execution_ref,
            )
        return async_generator_wrapper  # type: ignore[return-value]
    if inspect.isgeneratorfunction(function):
        @functools.wraps(function)
        def generator_wrapper(*args: Any, **kwargs: Any):
            recorder = _active_recorder.get()
            frame = _active_frame.get()
            generator = function(*args, **kwargs)
            if recorder is None or frame is None:
                return generator
            return _ObservedGenerator(
                generator, recorder, frame.component_ref, function_ref, frame.execution_ref
            )
        return generator_wrapper  # type: ignore[return-value]
    if inspect.iscoroutinefunction(function):
        @functools.wraps(function)
        async def coroutine_wrapper(*args: Any, **kwargs: Any):
            recorder = _active_recorder.get()
            frame = _active_frame.get()
            coroutine = function(*args, **kwargs)
            if frame is None or recorder is None:
                return await coroutine
            return await _ObservedCoroutine(
                coroutine,
                recorder,
                frame.component_ref,
                function_ref,
                frame.execution_ref,
            )
        return coroutine_wrapper  # type: ignore[return-value]
    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any):
        started = time.monotonic_ns()
        recorder = _active_recorder.get()
        frame = _active_frame.get()
        if frame is None or recorder is None:
            return function(*args, **kwargs)
        with execution_scope(
            recorder,
            component_ref=frame.component_ref,
            function_ref=function_ref,
        ) as child:
            recorder.record(kind="function.start", frame=child)
            outcome = "completed"
            try:
                return function(*args, **kwargs)
            except BaseException:
                outcome = "raised"
                raise
            finally:
                recorder.record(
                    kind="function.finish",
                    frame=child,
                    outcome=outcome,
                    duration_ns=time.monotonic_ns() - started,
                )
    return wrapper  # type: ignore[return-value]
