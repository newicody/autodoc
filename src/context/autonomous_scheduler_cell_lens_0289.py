from __future__ import annotations

from pathlib import Path
import os
from typing import Protocol

from observability.linux_process_collector import LinuxProcessCollector

from context.event_bus_cell_lens_live_bridge_0284 import EventBusCellLensLiveBridge
from observability.cell_lens_linux_runtime_observer import CellLensLinuxRuntimeObserver


class _SchedulerObservationPort(Protocol):
    event_bus: object
    hardware_collector: object
    registry: object


class AutonomousSchedulerCellLens0289:
    """Attach passive Cell Lens observation to the Scheduler's existing EventBus."""

    def __init__(
        self,
        scheduler: _SchedulerObservationPort,
        journal_path: Path,
        *,
        transport_journal_path: Path | None = None,
        process_collector: LinuxProcessCollector | None = None,
    ) -> None:
        event_bus = scheduler.event_bus
        if not callable(getattr(event_bus, "subscribe", None)):
            raise TypeError("le Scheduler doit exposer son EventBus canonique")
        if not callable(getattr(event_bus, "publish", None)):
            raise TypeError("l'EventBus canonique doit exposer publish()")
        hardware = scheduler.hardware_collector
        if not callable(getattr(hardware, "collect", None)) or not callable(
            getattr(hardware, "to_cell_states", None)
        ):
            raise TypeError("le collecteur matériel du Scheduler est incompatible")
        if process_collector is None:
            registry = getattr(scheduler, "registry", None)
            all_components = getattr(registry, "all", None)
            if not callable(all_components):
                raise TypeError("le Scheduler doit exposer son registre canonique")
            process_collector = LinuxProcessCollector(
                component_refs_provider=lambda: {
                    os.getpid(): tuple(
                        name if str(name).startswith("component:") else f"component:{name}"
                        for name in all_components().keys()
                    )
                }
            )
        self.bridge = EventBusCellLensLiveBridge(
            event_bus,
            Path(journal_path),
            transport_journal_path=transport_journal_path,
        )
        self.observer = CellLensLinuxRuntimeObserver(
            event_bus,
            hardware_collector=hardware,
            process_collector=process_collector,
        )
        self.started = False
        self.errors: list[str] = []

    async def start(self) -> None:
        if self.started:
            return
        try:
            # Subscribe the journal first so the initial host/process snapshot
            # is captured on the exact same Scheduler EventBus.
            await self.bridge.start()
            await self.observer.start()
            self.started = True
        except Exception as exc:
            self.errors.append(f"start {type(exc).__name__}: {exc}")
            await self.stop()

    async def stop(self) -> None:
        # Stop the producer before draining and closing the passive journal tap.
        try:
            await self.observer.stop()
        except Exception as exc:
            self.errors.append(f"observer stop {type(exc).__name__}: {exc}")
        try:
            await self.bridge.stop()
        except Exception as exc:
            self.errors.append(f"bridge stop {type(exc).__name__}: {exc}")
        self.started = False


__all__ = ("AutonomousSchedulerCellLens0289",)
