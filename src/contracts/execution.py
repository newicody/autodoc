from __future__ import annotations

import contextvars
import functools
import inspect
import time
import uuid
from collections import deque
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, TypeVar

T = TypeVar("T")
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

class ExecutionRecorder:
    """Bounded in-memory buffer for selected Python execution observations."""

    def __init__(self, *, capacity: int = 4096) -> None:
        if isinstance(capacity, bool) or not isinstance(capacity, int):
            raise TypeError("capacity must be an integer")
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._observations: deque[ExecutionObservation] = deque(maxlen=capacity)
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
        if len(self._observations) == self._observations.maxlen:
            self.dropped_count += 1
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

    def drain(self, *, limit: int | None = None) -> tuple[ExecutionObservation, ...]:
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 0):
            raise ValueError("limit must be a non-negative integer")
        count = len(self._observations) if limit is None else min(limit, len(self._observations))
        return tuple(self._observations.popleft() for _ in range(count))

    def snapshot(self) -> tuple[ExecutionObservation, ...]:
        return tuple(self._observations)

    def __len__(self) -> int:
        return len(self._observations)

_active_recorder: contextvars.ContextVar[ExecutionRecorder | None] = contextvars.ContextVar(
    "missipy_execution_recorder", default=None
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
    try:
        yield frame
    finally:
        _active_frame.reset(frame_token)
        _active_recorder.reset(recorder_token)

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
            _record("attribute.write", object_ref=f"object:{id(self):x}", attribute=name)

    def __delattr__(self, name: str) -> None:
        observed = type(self).__observed_attributes__
        object.__delattr__(self, name)
        if name in observed:
            _record("attribute.delete", object_ref=f"object:{id(self):x}", attribute=name)

def observed_function(function: F) -> F:
    """Observe a selected function while preserving its execution protocol."""
    function_ref = f"{function.__module__}:{function.__qualname__}"
    if inspect.isasyncgenfunction(function):
        @functools.wraps(function)
        async def async_generator_wrapper(*args: Any, **kwargs: Any):
            started = time.monotonic_ns()
            frame = _active_frame.get()
            recorder = _active_recorder.get()
            if frame is None or recorder is None:
                async for item in function(*args, **kwargs):
                    yield item
                return
            with execution_scope(recorder, component_ref=frame.component_ref, function_ref=function_ref) as child:
                recorder.record(kind="function.start", frame=child)
                outcome = "completed"
                try:
                    async for item in function(*args, **kwargs):
                        yield item
                except BaseException:
                    outcome = "raised"
                    raise
                finally:
                    recorder.record(kind="function.finish", frame=child, outcome=outcome, duration_ns=time.monotonic_ns()-started)
        return async_generator_wrapper  # type: ignore[return-value]
    if inspect.isgeneratorfunction(function):
        @functools.wraps(function)
        def generator_wrapper(*args: Any, **kwargs: Any):
            started = time.monotonic_ns()
            frame = _active_frame.get()
            recorder = _active_recorder.get()
            if frame is None or recorder is None:
                yield from function(*args, **kwargs)
                return
            with execution_scope(recorder, component_ref=frame.component_ref, function_ref=function_ref) as child:
                recorder.record(kind="function.start", frame=child)
                outcome = "completed"
                try:
                    return (yield from function(*args, **kwargs))
                except BaseException:
                    outcome = "raised"
                    raise
                finally:
                    recorder.record(kind="function.finish", frame=child, outcome=outcome, duration_ns=time.monotonic_ns()-started)
        return generator_wrapper  # type: ignore[return-value]
    if inspect.iscoroutinefunction(function):
        @functools.wraps(function)
        async def coroutine_wrapper(*args: Any, **kwargs: Any):
            started = time.monotonic_ns()
            frame = _active_frame.get()
            recorder = _active_recorder.get()
            if frame is None or recorder is None:
                return await function(*args, **kwargs)
            with execution_scope(recorder, component_ref=frame.component_ref, function_ref=function_ref) as child:
                recorder.record(kind="function.start", frame=child)
                outcome = "completed"
                try:
                    return await function(*args, **kwargs)
                except BaseException:
                    outcome = "raised"
                    raise
                finally:
                    recorder.record(kind="function.finish", frame=child, outcome=outcome, duration_ns=time.monotonic_ns()-started)
        return coroutine_wrapper  # type: ignore[return-value]
    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any):
        started = time.monotonic_ns()
        frame = _active_frame.get()
        recorder = _active_recorder.get()
        if frame is None or recorder is None:
            return function(*args, **kwargs)
        with execution_scope(recorder, component_ref=frame.component_ref, function_ref=function_ref) as child:
            recorder.record(kind="function.start", frame=child)
            outcome = "completed"
            try:
                return function(*args, **kwargs)
            except BaseException:
                outcome = "raised"
                raise
            finally:
                recorder.record(kind="function.finish", frame=child, outcome=outcome, duration_ns=time.monotonic_ns()-started)
    return wrapper  # type: ignore[return-value]
