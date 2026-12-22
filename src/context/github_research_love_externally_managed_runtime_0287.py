"""Composition bornée du cycle de recherche dans le Scheduler externe.

Le service OpenRC possède le processus et le Scheduler canonique. Cette unité
ne démarre aucun thread, daemon, event loop ou second Scheduler. Elle réclame au
plus une commande SQL par tick, exécute un cycle borné déjà injecté et persiste
ensuite les notices de cycle de vie dans une table relationnelle dédiée.

Les notices sont tamponnées pendant l'exécution. Leur persistance intervient
après le commit métier du cycle et reste observation-only : une panne du store
d'observation est rapportée mais ne réécrit jamais l'issue durable des tâches.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from context.github_research_scheduler_command_claim_0287 import (
    RunningSchedulerView,
    SchedulerCommandClaimCellClient,
)
from context.server_scientific_framing_assessment_0287 import (
    build_server_scientific_framing_assessment,
)
from contracts.cell import CellState
from contracts.event import (
    SCHEDULER_CLOCK_TICK_SCHEMA,
    SCHEDULER_CLOCK_TICK_SOURCE,
    Event,
    EventType,
)
from contracts.server_component_state import ServerComponentStateSnapshot
from kernel.event_bus import EventBus
from kernel.scheduler_canonical_continuation import (
    SchedulerCanonicalBoundedCycle,
    SchedulerCanonicalCycleBound,
    SchedulerCanonicalCycleReport,
)
from kernel.scheduler_handler_contract import (
    HandlerInformationSink,
    HandlerLifecycleNotice,
)

EXTERNALLY_MANAGED_RUNTIME_SCHEMA = (
    "missipy.github.research_love_externally_managed_runtime.v1"
)
TEMPORAL_OBSERVATION_SCHEMA = (
    "missipy.scheduler.handler_temporal_observation.v1"
)
RUNTIME_TICK_SCHEMA = "missipy.scheduler.externally_managed_tick.v1"


class GitHubResearchLoveExternallyManagedRuntimeError(RuntimeError):
    """Erreur de composition ou de persistance passive du runtime installé."""


class FullGroupedSchedulerBootstrapView(Protocol):
    """Vue minimale en lecture seule du bootstrap complet des dix handlers."""

    @property
    def handler_refs(self) -> tuple[str, ...]: ...

    @property
    def capability_refs(self) -> tuple[str, ...]: ...

    @property
    def catalog(self) -> Any: ...

    @property
    def factory(self) -> Any: ...


@dataclass(frozen=True, slots=True)
class SchedulerTemporalObservation:
    schema: str
    observation_ref: str
    scheduler_ref: str
    handler_ref: str
    capability_ref: str
    phase: str
    level: str
    text: str
    occurred_at: str
    command_ref: str = ""
    task_ref: str = ""
    result_ref: str = ""
    attempt: int = 0

    def __post_init__(self) -> None:
        if self.schema != TEMPORAL_OBSERVATION_SCHEMA:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "schéma d'observation temporelle non pris en charge"
            )
        for name, value, prefix in (
            ("observation_ref", self.observation_ref, "scheduler-observation:"),
            ("scheduler_ref", self.scheduler_ref, "scheduler:"),
            ("handler_ref", self.handler_ref, "handler:"),
            ("capability_ref", self.capability_ref, "capability:"),
        ):
            if not value.startswith(prefix):
                raise GitHubResearchLoveExternallyManagedRuntimeError(
                    f"{name} doit commencer par {prefix}"
                )
        if "T" not in self.occurred_at or not self.occurred_at.endswith("Z"):
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "occurred_at doit être UTC et terminé par Z"
            )
        if self.attempt < 0:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "attempt ne peut pas être négatif"
            )


class ComponentStateSnapshotProvider(Protocol):
    """Existing component-owned snapshot source used by the assessment."""

    def collect_component_state_snapshots(
        self,
    ) -> Iterable[ServerComponentStateSnapshot | Mapping[str, Any]]: ...


class RuntimePassiveObserver(Protocol):
    """Observation passive owned by the application runtime, not its launcher."""

    async def start(self) -> None: ...

    async def stop(self) -> None: ...


class SchedulerTemporalObservationStore(Protocol):
    def initialize_schema(self) -> None: ...

    def append_many(
        self,
        observations: Sequence[SchedulerTemporalObservation],
    ) -> int: ...


class DbApiSchedulerTemporalObservationStore:
    """Projection relationnelle passive, sans JSON et sans choix Scheduler."""

    def __init__(self, connection: Any, *, paramstyle: str = "format") -> None:
        if paramstyle not in {"format", "qmark"}:
            raise ValueError("paramstyle doit être format ou qmark")
        self._connection = connection
        self._placeholder = "%s" if paramstyle == "format" else "?"

    def initialize_schema(self) -> None:
        cursor = self._connection.cursor()
        try:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS scheduler_handler_temporal_observations (
                    observation_ref TEXT PRIMARY KEY,
                    scheduler_ref TEXT NOT NULL,
                    command_ref TEXT NOT NULL,
                    task_ref TEXT NOT NULL,
                    handler_ref TEXT NOT NULL,
                    capability_ref TEXT NOT NULL,
                    phase TEXT NOT NULL,
                    level TEXT NOT NULL,
                    text_value TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    result_ref TEXT NOT NULL,
                    attempt INTEGER NOT NULL
                )
                """
            )
            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS
                scheduler_handler_temporal_observations_time_idx
                ON scheduler_handler_temporal_observations
                (occurred_at, handler_ref, phase)
                """
            )
        finally:
            cursor.close()
        self._connection.commit()

    def append_many(
        self,
        observations: Sequence[SchedulerTemporalObservation],
    ) -> int:
        if not observations:
            return 0
        cursor = self._connection.cursor()
        inserted = 0
        marks = ", ".join([self._placeholder] * 12)
        sql = (
            "INSERT INTO scheduler_handler_temporal_observations ("
            "observation_ref, scheduler_ref, command_ref, task_ref, handler_ref, "
            "capability_ref, phase, level, text_value, occurred_at, result_ref, attempt"
            f") VALUES ({marks}) ON CONFLICT(observation_ref) DO NOTHING"
        )
        try:
            for value in observations:
                before = getattr(cursor, "rowcount", -1)
                cursor.execute(
                    sql,
                    (
                        value.observation_ref,
                        value.scheduler_ref,
                        value.command_ref,
                        value.task_ref,
                        value.handler_ref,
                        value.capability_ref,
                        value.phase,
                        value.level,
                        value.text,
                        value.occurred_at,
                        value.result_ref,
                        value.attempt,
                    ),
                )
                after = getattr(cursor, "rowcount", -1)
                if after == 1 or (before == -1 and after == -1):
                    inserted += 1
        except Exception:
            self._connection.rollback()
            raise
        finally:
            cursor.close()
        self._connection.commit()
        return inserted


@dataclass(slots=True)
class BufferedPersistentHandlerInformationSink(HandlerInformationSink):
    """Tamponne les notices puis les projette après le commit métier."""

    scheduler_ref: str
    clock: Callable[[], str]
    downstream: HandlerInformationSink | None = None
    event_bus: EventBus | None = None
    _publication_tasks: set[asyncio.Task[None]] = field(default_factory=set, init=False, repr=False)
    _publication_errors: list[str] = field(default_factory=list, init=False, repr=False)
    _pending: list[SchedulerTemporalObservation] = field(
        default_factory=list,
        init=False,
        repr=False,
    )

    def publish(self, notice: HandlerLifecycleNotice) -> None:
        occurred_at = self.clock()
        attributes = notice.attributes
        command_ref = str(attributes.get("command_ref", ""))
        task_ref = str(attributes.get("task_ref", ""))
        result_ref = str(attributes.get("result_ref", ""))
        attempt_value = attributes.get("attempt", 0)
        attempt = _attempt_count(attempt_value)
        digest = _observation_digest(
            scheduler_ref=self.scheduler_ref,
            notice=notice,
            occurred_at=occurred_at,
            command_ref=command_ref,
            task_ref=task_ref,
            result_ref=result_ref,
            attempt=attempt,
        )
        self._pending.append(
            SchedulerTemporalObservation(
                schema=TEMPORAL_OBSERVATION_SCHEMA,
                observation_ref="scheduler-observation:" + digest[:24],
                scheduler_ref=self.scheduler_ref,
                handler_ref=notice.handler_ref,
                capability_ref=notice.capability_ref,
                phase=notice.phase.value,
                level=notice.level.value,
                text=notice.text,
                occurred_at=occurred_at,
                command_ref=command_ref,
                task_ref=task_ref,
                result_ref=result_ref,
                attempt=attempt,
            )
        )
        if self.downstream is not None:
            try:
                self.downstream.publish(notice)
            except Exception:  # noqa: BLE001, S110 - downstream is passive; its failure must not block the Scheduler notice.
                pass
        if self.event_bus is not None:
            try:
                loop = asyncio.get_running_loop()
                task = loop.create_task(
                    self._publish_cell_state(notice, occurred_at),
                    name=f"cell-lens-handler:{notice.handler_ref}:{notice.phase.value}",
                )
                self._publication_tasks.add(task)
                task.add_done_callback(self._publication_tasks.discard)
            except RuntimeError as exc:
                self._publication_errors.append(f"{type(exc).__name__}: {exc}")

    async def _publish_cell_state(
        self,
        notice: HandlerLifecycleNotice,
        observed_at: str,
    ) -> None:
        if self.event_bus is None:
            return
        attributes = notice.attributes
        task_ref = str(attributes.get("task_ref", ""))
        component_name = str(attributes.get("handler_title", notice.handler_ref))
        state = CellState(
            cell_id=(
                f"cell:task:{task_ref}"
                if task_ref
                else f"cell:handler:{notice.handler_ref}"
            ),
            component_id=notice.handler_ref,
            activity_type="scheduler.handler",
            observed_at=observed_at,
            activity={
                "status": notice.phase.value,
                "level": notice.level.value,
                "summary": notice.text,
                "task_ref": task_ref,
                "capability_ref": notice.capability_ref,
                "cell_lens": {
                    "component_name": component_name,
                },
            },
            load={"active_attempt": _attempt_count(attributes.get("attempt", 0))},
            capabilities=(notice.capability_ref,),
            interactions=(
                {"kind": "scheduler-ownership", "target": self.scheduler_ref},
            ),
            freshness={"status": "fresh", "observed_at": observed_at},
            provenance={
                "command_ref": str(attributes.get("command_ref", "")),
                "task_ref": task_ref,
                "result_ref": str(attributes.get("result_ref", "")),
                "observation_only": True,
            },
            task_id=task_ref,
            source_class="scheduler-handler",
        )
        try:
            await self.event_bus.publish(Event(
                EventType.CELL_MESSAGE,
                source=notice.handler_ref,
                dest="*",
                payload=state,
                correlation_id=task_ref or notice.handler_ref,
            ))
        except Exception as exc:  # noqa: BLE001 - publication is observation-only and must not alter the handler lifecycle.
            self._publication_errors.append(f"{type(exc).__name__}: {exc}")

    async def drain_publications(self) -> None:
        while self._publication_tasks:
            await asyncio.gather(*tuple(self._publication_tasks), return_exceptions=True)

    @property
    def publication_errors(self) -> tuple[str, ...]:
        return tuple(self._publication_errors)

    @property
    def pending_count(self) -> int:
        return len(self._pending)

    def flush(self, store: SchedulerTemporalObservationStore) -> tuple[int, str]:
        values = tuple(self._pending)
        if not values:
            return 0, ""
        try:
            inserted = store.append_many(values)
        except Exception as exc:  # noqa: BLE001 - observation-only : le métier reste commité
            return 0, type(exc).__name__
        self._pending.clear()
        return inserted, ""


@dataclass(frozen=True, slots=True)
class ExternallyManagedSchedulerTickReport:
    schema: str
    runtime_schema: str
    scheduler_ref: str
    status: str
    claimed_command_ref: str
    cycle_report: SchedulerCanonicalCycleReport | None
    observations_inserted: int
    observation_error_type: str

    def __post_init__(self) -> None:
        if self.schema != RUNTIME_TICK_SCHEMA:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "schéma de tick non pris en charge"
            )
        if self.runtime_schema != EXTERNALLY_MANAGED_RUNTIME_SCHEMA:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "runtime_schema incohérent"
            )
        if self.status not in {"idle", "cycle-executed"}:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "statut de tick non pris en charge"
            )
        if (self.cycle_report is None) != (self.status == "idle"):
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "cycle_report diverge du statut"
            )


@dataclass(slots=True)
class GitHubResearchLoveExternallyManagedRuntime:
    """Un tick explicite dans le Scheduler que le service possède déjà."""

    scheduler: RunningSchedulerView
    scheduler_ref: str
    actor_ref: str
    cause_ref: str
    cycle_bound: SchedulerCanonicalCycleBound
    command_store: SchedulerCommandClaimCellClient
    bootstrap: FullGroupedSchedulerBootstrapView
    cycle: SchedulerCanonicalBoundedCycle
    observation_sink: BufferedPersistentHandlerInformationSink
    observation_store: SchedulerTemporalObservationStore
    clock: Callable[[], str]
    component_state_provider: ComponentStateSnapshotProvider | None = None
    passive_observers: tuple[RuntimePassiveObserver, ...] = ()
    observer_errors: list[str] = field(default_factory=list, init=False)
    _started_observers: list[RuntimePassiveObserver] = field(default_factory=list, init=False, repr=False)
    _tick_count: int = field(default=0, init=False, repr=False)
    _idle_tick_count: int = field(default=0, init=False, repr=False)
    _executed_tick_count: int = field(default=0, init=False, repr=False)

    @property
    def tick_counts(self) -> tuple[int, int, int]:
        return self._tick_count, self._idle_tick_count, self._executed_tick_count

    async def start(self) -> None:
        """Start optional observation consumers as part of application runtime startup."""
        self.observer_errors.clear()
        self._started_observers.clear()
        self._tick_count = 0
        self._idle_tick_count = 0
        self._executed_tick_count = 0
        for observer in self.passive_observers:
            try:
                await observer.start()
                self._started_observers.append(observer)
            except Exception as exc:  # noqa: BLE001 - one passive observer must not prevent the others from starting.
                self.observer_errors.append(f"start:{type(exc).__name__}: {exc}")

    async def stop(self) -> None:
        """Stop runtime-owned observers after the Scheduler has stopped."""
        for observer in reversed(self._started_observers):
            try:
                await observer.stop()
            except Exception as exc:  # noqa: BLE001 - shutdown must continue for the remaining passive observers.
                self.observer_errors.append(f"stop:{type(exc).__name__}: {exc}")
        self._started_observers.clear()

    def __post_init__(self) -> None:
        if not self.scheduler_ref.startswith("scheduler:"):
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "scheduler_ref doit être typé"
            )
        if (
            not self.actor_ref.startswith("actor:")
            or not self.cause_ref.startswith("cause:")
        ):
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "actor_ref et cause_ref doivent être des références typées"
            )
        if not isinstance(self.cycle_bound, SchedulerCanonicalCycleBound):
            raise TypeError("cycle_bound doit être SchedulerCanonicalCycleBound")
        if len(self.bootstrap.handler_refs) != 10:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "le runtime exige le bootstrap complet des dix handlers"
            )
        if len(self.bootstrap.capability_refs) != 10:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "le runtime exige dix capacités"
            )
        if self.observation_sink.scheduler_ref != self.scheduler_ref:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "le sink d'observation appartient à un autre Scheduler"
            )

    async def _publish_persistence_cell_state(
        self, inserted: int, error_type: str
    ) -> None:
        """Expose the actual PostgreSQL observation-store outcome, not SQL authority decisions."""
        if inserted <= 0 and not error_type:
            return
        event_bus = self.observation_sink.event_bus
        if event_bus is None:
            return
        observed_at = self.clock()
        component_id = "postgresql:handler-observation-store"
        state = CellState(
            cell_id="cell:postgresql:handler-observation-store",
            component_id=component_id,
            activity_type="persistence.postgresql",
            observed_at=observed_at,
            activity={
                "status": "failed" if error_type else "completed",
                "inserted_observations": inserted,
                "error_type": error_type,
                "cell_lens": {
                    "component_name": "Persistance PostgreSQL des observations",
                },
            },
            load={"inserted_observations": inserted},
            capabilities=("postgresql.observation-persistence",),
            interactions=({"kind": "persists-handler-observations", "target": self.scheduler_ref},),
            freshness={"status": "fresh", "observed_at": observed_at},
            provenance={"store_kind": "scheduler_handler_temporal_observations", "observation_only": True},
            source_class="persistence",
        )
        try:
            await event_bus.publish(Event(EventType.CELL_MESSAGE, source=component_id, dest="*", payload=state))
        except Exception as exc:  # noqa: BLE001 - observation publication must not change the durable outcome.
            self.observer_errors.append(f"persistence publication:{type(exc).__name__}: {exc}")

    def build_scientific_framing_assessment(self) -> dict[str, Any]:
        """Collect component-owned snapshots through the injected installed provider."""
        provider = self.component_state_provider
        if provider is None:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "aucun fournisseur d'état des composants n'est injecté dans le runtime"
            )
        snapshots = provider.collect_component_state_snapshots()
        if asyncio.iscoroutine(snapshots) or hasattr(snapshots, "__await__"):
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "le fournisseur d'état doit être synchrone et non bloquant"
            )
        try:
            return build_server_scientific_framing_assessment(snapshots)
        except (TypeError, ValueError) as exc:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                f"état des composants invalide: {exc}"
            ) from exc

    async def handle(
        self,
        event: Event,
    ) -> ExternallyManagedSchedulerTickReport | Mapping[str, bool]:
        """Run one Love continuation tick as a normal Scheduler dispatch."""

        if event.type is not EventType.TICK:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "le runtime Love ne traite que les événements TICK"
            )
        if event.source != SCHEDULER_CLOCK_TICK_SOURCE:
            return {"ok": True, "ignored": True}
        reply = event.request.reply if event.request is not None else None
        if not event.correlation_id or reply is None:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "le tick de l'horloge Scheduler doit être corrélé"
            )
        if reply.cancelled():
            return {"ok": True, "ignored": True}
        if (
            event.dest != "scheduler"
            or event.payload != {"schema": SCHEDULER_CLOCK_TICK_SCHEMA}
        ):
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "le tick de l'horloge Scheduler est mal formé"
            )
        report = await self.run_tick(
            actor_ref=self.actor_ref,
            cause_ref=self.cause_ref,
            bound=self.cycle_bound,
        )
        self._tick_count += 1
        if report.status == "idle":
            self._idle_tick_count += 1
        elif report.status == "cycle-executed":
            self._executed_tick_count += 1
        else:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "le runtime Love a retourné un statut de tick inconnu"
            )
        return report

    async def run_tick(
        self,
        *,
        actor_ref: str,
        cause_ref: str,
        bound: SchedulerCanonicalCycleBound,
    ) -> ExternallyManagedSchedulerTickReport:
        claimed_at = self.clock()
        if not isinstance(self.scheduler, RunningSchedulerView):
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "scheduler doit exposer le cycle de vie canonique"
            )
        if self.scheduler.running is not True:
            raise GitHubResearchLoveExternallyManagedRuntimeError(
                "le Scheduler canonique doit être actif avant le claim SQL"
            )
        command_ref = await self.command_store.claim_or_resume_active(
            scheduler_ref=self.scheduler_ref,
            claimed_at=claimed_at,
        )
        if command_ref is None:
            inserted, error_type = self.observation_sink.flush(
                self.observation_store
            )
            await self._publish_persistence_cell_state(inserted, error_type)
            return ExternallyManagedSchedulerTickReport(
                schema=RUNTIME_TICK_SCHEMA,
                runtime_schema=EXTERNALLY_MANAGED_RUNTIME_SCHEMA,
                scheduler_ref=self.scheduler_ref,
                status="idle",
                claimed_command_ref="",
                cycle_report=None,
                observations_inserted=inserted,
                observation_error_type=error_type,
            )
        cycle_report = await self.cycle.run(
            command_ref=command_ref,
            scheduler_ref=self.scheduler_ref,
            actor_ref=actor_ref,
            cause_ref=cause_ref,
            bound=bound,
        )
        await self.observation_sink.drain_publications()
        inserted, error_type = self.observation_sink.flush(
            self.observation_store
        )
        await self._publish_persistence_cell_state(inserted, error_type)
        return ExternallyManagedSchedulerTickReport(
            schema=RUNTIME_TICK_SCHEMA,
            runtime_schema=EXTERNALLY_MANAGED_RUNTIME_SCHEMA,
            scheduler_ref=self.scheduler_ref,
            status="cycle-executed",
            claimed_command_ref=command_ref,
            cycle_report=cycle_report,
            observations_inserted=inserted,
            observation_error_type=error_type,
        )


def _attempt_count(value: object) -> int:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return 0


def _observation_digest(
    *,
    scheduler_ref: str,
    notice: HandlerLifecycleNotice,
    occurred_at: str,
    command_ref: str,
    task_ref: str,
    result_ref: str,
    attempt: int,
) -> str:
    values = (
        scheduler_ref,
        notice.handler_ref,
        notice.capability_ref,
        notice.phase.value,
        notice.level.value,
        notice.text,
        occurred_at,
        command_ref,
        task_ref,
        result_ref,
        str(attempt),
    )
    payload = "".join(f"{len(value)}:{value}" for value in values)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


__all__ = (
    "EXTERNALLY_MANAGED_RUNTIME_SCHEMA",
    "RUNTIME_TICK_SCHEMA",
    "TEMPORAL_OBSERVATION_SCHEMA",
    "BufferedPersistentHandlerInformationSink",
    "DbApiSchedulerTemporalObservationStore",
    "ExternallyManagedSchedulerTickReport",
    "FullGroupedSchedulerBootstrapView",
    "GitHubResearchLoveExternallyManagedRuntime",
    "GitHubResearchLoveExternallyManagedRuntimeError",
    "SchedulerTemporalObservation",
    "SchedulerTemporalObservationStore",
)
