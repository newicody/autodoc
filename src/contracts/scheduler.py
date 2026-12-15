from __future__ import annotations

from abc import ABC, abstractmethod

from .event import Event

# One canonical description feeds both the live runtime publication and the
# Cell Lens declaration layer. Presence in this tuple is declaration only;
# instantiation is still evidenced exclusively by a real published CellState.
SCHEDULER_RUNTIME_COMPONENT_SPECS: tuple[tuple[str, str, str, str, str], ...] = (
    ("component:dispatcher", "Dispatcher", "dispatcher", "scheduler_component", "scheduler-component"),
    ("component:eventbus", "EventBus", "event_bus", "scheduler_component", "scheduler-component"),
    ("component:priority-queue", "PriorityQueue", "queue", "scheduler_component", "scheduler-component"),
    ("component:registry", "Registry", "registry", "scheduler_component", "scheduler-component"),
    ("component:context-engine", "ContextEngine", "context_engine", "scheduler_component", "scheduler-component"),
    ("component:policy-engine", "PolicyEngine", "policy_engine", "scheduler_component", "scheduler-component"),
    ("component:scheduler-telemetry", "SchedulerTelemetry", "telemetry", "scheduler_component", "scheduler-component"),
    ("component:kernel-telemetry", "KernelTelemetry", "kernel_telemetry", "component", "component"),
    ("component:linux-hardware-collector", "LinuxHardwareCollector", "linux_hardware_collector", "component", "component"),
)


class SchedulerContract(ABC):
    """Surface minimale exposée aux ComponentProxy."""

    @abstractmethod
    async def emit(self, event: Event) -> None:
        """Réceptionne un événement émis par un proxy."""

        raise NotImplementedError

    @abstractmethod
    async def shutdown(self) -> None:
        """Demande un arrêt coopératif du kernel."""

        raise NotImplementedError

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Requête cellulaire imbriquée vers un composant du même Scheduler."""

        raise NotImplementedError(
            "le Scheduler doit exposer son transport cellulaire corrélé"
        )
