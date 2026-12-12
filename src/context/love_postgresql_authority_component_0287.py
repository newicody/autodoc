"""PostgreSQL authority as a lifecycle-managed MissiPy component.

The component owns the existing authority binding. It does not create a
Scheduler, register handlers, or expose the raw DB-API connection. Composition
code may obtain the typed stores after component initialization and inject
those existing ports into Scheduler handler builders.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Callable
from typing import Any

from context.love_postgresql_authority_binding_0287 import (
    LovePostgreSqlAuthorityBinding,
)
from contracts.component import Component
from contracts.event import Event, EventType

LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF = (
    "component:love-postgresql-authority"
)


class LovePostgreSqlAuthorityComponent(Component):
    """Own one PostgreSQL binding for the lifetime of its ComponentProxy."""

    name = LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF

    def __init__(
        self,
        binding_factory: Callable[[], LovePostgreSqlAuthorityBinding],
        *,
        idle_interval_seconds: float = 30.0,
    ) -> None:
        if not callable(binding_factory):
            raise TypeError("binding_factory doit être callable")
        if idle_interval_seconds <= 0:
            raise ValueError("idle_interval_seconds doit être positif")
        self._binding_factory = binding_factory
        self._idle_interval_seconds = idle_interval_seconds
        self._binding: LovePostgreSqlAuthorityBinding | None = None

    @property
    def binding(self) -> LovePostgreSqlAuthorityBinding:
        """Return the initialized binding; fail closed before initialization."""
        binding = self._binding
        if binding is None or binding.closed:
            raise RuntimeError("l'autorité PostgreSQL n'est pas initialisée")
        return binding

    async def initialize(self) -> None:
        if self._binding is not None:
            raise RuntimeError("l'autorité PostgreSQL est déjà initialisée")
        binding = self._binding_factory()
        if not isinstance(binding, LovePostgreSqlAuthorityBinding):
            raise TypeError(
                "binding_factory doit retourner LovePostgreSqlAuthorityBinding"
            )
        if binding.closed:
            raise RuntimeError("la fabrique a retourné un binding déjà fermé")
        self._binding = binding

    async def tick(self) -> AsyncGenerator[Event, Any]:
        # PostgreSQL is request-driven through its typed stores. The component
        # owns the connection but does not poll or publish raw database events.
        if False:
            yield Event(EventType.TICK, source=self.name)
        while True:
            await asyncio.sleep(self._idle_interval_seconds)

    async def context(self) -> dict[str, Any]:
        binding = self._binding
        return {
            "status": (
                "uninitialized"
                if binding is None
                else "closed" if binding.closed else "ready"
            ),
            "authority_ref": (
                binding.receipt.sql_authority_ref if binding is not None else None
            ),
            "connection_owned": binding is not None,
            "connection_closed": binding.closed if binding is not None else None,
            "scheduler_command_store_bound": (
                binding.scheduler_command_store is not None
                if binding is not None
                else False
            ),
            "scheduler_task_launch_transaction_bound": (
                binding.scheduler_task_launch_transaction is not None
                if binding is not None
                else False
            ),
            "scheduler_handler_execution_transaction_bound": (
                binding.scheduler_handler_execution_transaction is not None
                if binding is not None
                else False
            ),
        }

    async def finalize(self) -> None:
        binding = self._binding
        self._binding = None
        if binding is not None:
            binding.close()


__all__ = (
    "LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF",
    "LovePostgreSqlAuthorityComponent",
)
