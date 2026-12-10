from __future__ import annotations

from pathlib import Path
from typing import Protocol, cast

from context.event_bus_cell_lens_live_bridge_0284 import EventBusCellLensLiveBridge
from contracts.telemetry import CellularProducer
from kernel.event_bus import EventBus
from observability.cell_lens_linux_runtime_observer import CellLensLinuxRuntimeObserver
from observability.linux_hardware_collector import LinuxHardwareCollector
from observability.linux_process_collector import LinuxProcessCollector


class _SchedulerObservationPort(Protocol):
    event_bus: EventBus
    hardware_collector: CellularProducer | None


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
            # No synthetic PID-to-component association: each component must
            # provide its own explicit process declaration to the collector.
            # With no declaration, the collector emits no process cell.
            process_collector = LinuxProcessCollector()
        self.bridge = EventBusCellLensLiveBridge(
            event_bus,
            Path(journal_path),
            transport_journal_path=transport_journal_path,
        )
        self.observer = CellLensLinuxRuntimeObserver(
            event_bus,
            hardware_collector=cast(LinuxHardwareCollector, hardware),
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
        except Exception as exc:  # noqa: BLE001 — record startup failure and roll back partial startup.
            self.errors.append(f"start {type(exc).__name__}: {exc}")
            await self.stop()

    async def stop(self) -> None:
        # Stop the producer before draining and closing the passive journal tap.
        try:
            await self.observer.stop()
        except Exception as exc:  # noqa: BLE001 — continue cleanup after observer shutdown failure.
            self.errors.append(f"observer stop {type(exc).__name__}: {exc}")
        try:
            await self.bridge.stop()
        except Exception as exc:  # noqa: BLE001 — record bridge shutdown failure without masking cleanup.
            self.errors.append(f"bridge stop {type(exc).__name__}: {exc}")
        self.started = False


__all__ = ("AutonomousSchedulerCellLens0289",)
