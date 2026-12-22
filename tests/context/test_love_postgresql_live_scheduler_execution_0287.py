"""Opt-in live Scheduler launch/finish roundtrip through PostgreSQL CELL_MESSAGE.

Set AUTODOC_RUN_POSTGRESQL_INTEGRATION=1 to exercise the installed PostgreSQL
authority through the canonical Scheduler B and its existing cellular client.
The SQL rows seeded here are test fixtures; launch and completion mutations
under test are performed only through PostgreSqlCellClient.
"""
from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import uuid4

import pytest

from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
)
from context.love_manual_runtime_configuration_0287 import (
    load_manual_installed_runtime_settings,
)
from context.love_postgresql_authority_binding_0287 import (
    install_love_postgresql_schema,
    open_love_postgresql_authority,
)
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from contracts.lifecycle import ComponentState
from kernel.scheduler_handler_catalog import SchedulerHandlerCatalog
from kernel.scheduler_handler_contract import (
    HandlerExecutionPolicy,
    HandlerIdempotencyKind,
    HandlerInformation,
    HandlerLifecycleNotice,
    SchedulerHandler,
)
from kernel.scheduler_handler_execution import (
    SchedulerHandlerExecutionService,
    SchedulerHandlerFailureClassification,
    SchedulerHandlerResultProjection,
)
from kernel.scheduler_handler_instance_lifecycle import (
    ExplicitSchedulerHandlerFactory,
    SchedulerHandlerExecutionLease,
    SchedulerHandlerInstanceLifecycleService,
)
from kernel.scheduler_task_admission import (
    SchedulerAdmissionStatus,
    SchedulerBudgetCharge,
    SchedulerCommandExecutionBudget,
    SchedulerFairnessPolicy,
    SchedulerResourceInventoryItem,
    SchedulerResourceProfile,
    SchedulerResourceRequirement,
    SchedulerRetryPolicy,
    SchedulerTaskAdmissionCandidate,
    SchedulerTaskAdmissionPlanner,
    SchedulerTaskExecutionBudget,
)
from kernel.scheduler_task_launch_preparation import (
    SchedulerTaskLaunchPreparationService,
)
from kernel.scheduler_task_model import (
    SchedulerExecutionBoundary,
    SchedulerTask,
)

pytestmark = pytest.mark.skipif(
    os.environ.get("AUTODOC_RUN_POSTGRESQL_INTEGRATION") != "1",
    reason="set AUTODOC_RUN_POSTGRESQL_INTEGRATION=1 for the live PostgreSQL test",
)


@dataclass(frozen=True, slots=True)
class _LiveCellCommand:
    command_ref: str


@dataclass(frozen=True, slots=True)
class _LiveCellResult:
    value: str


class _LiveCellHandler(SchedulerHandler[_LiveCellCommand, _LiveCellResult]):
    ABSTRACT_HANDLER = False
    HANDLER_REF = "handler:live-postgresql-cell-roundtrip"
    CAPABILITY_REF = "capability:live-postgresql-cell-roundtrip"
    COMMAND_TYPE = _LiveCellCommand
    RESULT_TYPE = _LiveCellResult
    CONTRACT_VERSION = 1
    EXECUTION_POLICY = HandlerExecutionPolicy(
        idempotency=HandlerIdempotencyKind.DEDUPLICATED,
        timeout_policy_ref="timeout-policy:live-postgresql-cell-roundtrip",
        retry_policy_ref="retry-policy:live-postgresql-cell-roundtrip",
        resource_profile_ref="resource-profile:live-postgresql-cell-roundtrip",
        provider_ref="provider:live-postgresql-cell-roundtrip",
        execution_boundary=SchedulerExecutionBoundary.IN_PROCESS,
    )
    INFORMATION = HandlerInformation(
        title="Live PostgreSQL cell roundtrip",
        summary="Handler factice utilisé uniquement par le test d'intégration.",
    )

    async def execute(
        self,
        command: _LiveCellCommand,
        context: object,
    ) -> _LiveCellResult:
        return _LiveCellResult(value=command.command_ref)


class _LiveCellResultProjector:
    def project(
        self,
        *,
        result: _LiveCellResult,
        lease: SchedulerHandlerExecutionLease[Any],
    ) -> SchedulerHandlerResultProjection:
        assert result.value == lease.context.command_ref
        return SchedulerHandlerResultProjection(
            result_type_ref="result-type:live-postgresql-cell-roundtrip",
            evidence_refs=("evidence:live-postgresql-cell-roundtrip",),
        )


class _LiveCellFailureClassifier:
    def classify(
        self,
        *,
        error: BaseException,
        lease: SchedulerHandlerExecutionLease[Any],
    ) -> SchedulerHandlerFailureClassification:
        return SchedulerHandlerFailureClassification(
            error_type=type(error).__name__,
            message=str(error) or "live integration handler failed",
            retryable=False,
        )


class _LiveCellCloser:
    async def close(
        self,
        *,
        handler: SchedulerHandler[Any, Any],
        lease: SchedulerHandlerExecutionLease[Any],
    ) -> None:
        return None


class _LiveCellInformationSink:
    def publish(self, notice: HandlerLifecycleNotice) -> None:
        return None


def _utc_stamp(base: datetime, offset_seconds: int) -> str:
    return (base + timedelta(seconds=offset_seconds)).isoformat().replace(
        "+00:00", "Z"
    )


@pytest.mark.asyncio
async def test_live_scheduler_launch_and_finish_use_postgresql_cellular_authority() -> None:
    """Commit launch, execute one dummy handler and commit completion over CELL_MESSAGE."""
    settings = load_manual_installed_runtime_settings()
    install_love_postgresql_schema(settings)
    binding = open_love_postgresql_authority(settings)
    postgresql_component = LovePostgreSqlAuthorityComponent(lambda: binding)
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component
    )
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task: asyncio.Task[Any] | None = None

    token = uuid4().hex
    command_ref = f"scheduler-command:live-cell-{token}"
    scheduler_ref = "scheduler:main"
    resource_ref = f"resource:live-cell-{token}"
    budget_ref = f"scheduler-command-budget:live-cell-{token}"
    base = datetime.now(UTC).replace(microsecond=0)
    def stamp(offset_seconds: int) -> str:
        return _utc_stamp(base, offset_seconds)

    try:
        # Seed only the pre-existing claimed command and resource inventory.
        # The task launch and handler completion themselves must cross CELL_MESSAGE.
        connection = cast(Any, binding.shared_adapter_port._connection)
        cursor = connection.cursor()
        try:
            cursor.execute(
                "INSERT INTO scheduler_command_execution_budgets "
                "(command_ref, max_scheduler_steps, max_specialist_visits, "
                "max_wall_time_s) VALUES (%s, %s, %s, %s)",
                (command_ref, 4, 0, 1800.0),
            )
            cursor.execute(
                "INSERT INTO scheduler_command_states "
                "(command_ref, state_schema, state, state_version, updated_at, "
                "claimed_by, claimed_at, started_at, completed_at, failed_at, "
                "last_error_code) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    command_ref,
                    "missipy.scheduler.command_sql_state.v1",
                    "claimed",
                    2,
                    stamp(-1),
                    scheduler_ref,
                    stamp(-1),
                    "",
                    "",
                    "",
                    "",
                ),
            )
        finally:
            cursor.close()
        connection.commit()

        launch_store = binding.scheduler_task_launch_transaction
        assert launch_store is not None
        launch_store.put_resource_inventory_item(
            resource_ref=resource_ref,
            capacity=1,
            reserved=0,
            state_version=1,
            updated_at=stamp(-1),
        )

        service_task = asyncio.create_task(service.run(stop_event))
        for _ in range(256):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        assert scheduler.running
        postgresql_proxy = scheduler.registry.get(
            "component:love-postgresql-authority"
        )
        assert postgresql_proxy is not None
        for _ in range(500):
            if postgresql_proxy.state in {
                ComponentState.STARTED,
                ComponentState.RUNNING,
                ComponentState.ERROR,
            }:
                break
            await asyncio.sleep(0.01)
        assert postgresql_proxy.state in {
            ComponentState.STARTED,
            ComponentState.RUNNING,
        }, (
            f"PostgreSQL component did not start: {postgresql_proxy.last_error!r}"
        )

        task = SchedulerTask.plan(
            task_ref=f"scheduler-task:live-cell-{token}",
            command_ref=command_ref,
            task_kind_ref="task-kind:live-postgresql-cell-roundtrip",
            capability_ref=_LiveCellHandler.CAPABILITY_REF,
            contract_version=1,
            priority=40,
            max_attempts=1,
            created_at=stamp(-2),
        ).mark_ready(
            dependency_states={},
            occurred_at=stamp(-1),
            actor_ref=scheduler_ref,
            cause_ref=command_ref,
        ).task
        profile = SchedulerResourceProfile(
            profile_ref="resource-profile:live-postgresql-cell-roundtrip",
            requirements=(SchedulerResourceRequirement(resource_ref, 1),),
        )
        candidate = SchedulerTaskAdmissionCandidate(
            task=task,
            command_budget=SchedulerCommandExecutionBudget(
                budget_ref=budget_ref,
                command_ref=command_ref,
                max_scheduler_steps=4,
                consumed_scheduler_steps=0,
                max_specialist_visits=0,
                consumed_specialist_visits=0,
                started_at=stamp(-2),
                deadline_at=stamp(1800),
            ),
            task_budget=SchedulerTaskExecutionBudget(
                budget_ref=f"scheduler-task-budget:live-cell-{token}",
                task_ref=task.task_ref,
                max_attempts=1,
                timeout_seconds=300,
            ),
            budget_charge=SchedulerBudgetCharge(
                scheduler_steps=1,
                specialist_visits=0,
            ),
            resource_profile=profile,
            fairness_policy=SchedulerFairnessPolicy(
                policy_ref="fairness-policy:live-postgresql-cell-roundtrip",
                aging_interval_seconds=900,
                aging_priority_points=2,
            ),
            retry_policy=SchedulerRetryPolicy(
                policy_ref=_LiveCellHandler.EXECUTION_POLICY.retry_policy_ref,
                base_delay_seconds=1,
                multiplier=2,
                max_delay_seconds=8,
            ),
        )
        plan = SchedulerTaskAdmissionPlanner().plan(
            candidates=(candidate,),
            inventory=(
                SchedulerResourceInventoryItem(
                    resource_ref=resource_ref,
                    capacity=1,
                    reserved=0,
                ),
            ),
            now=stamp(0),
            max_admissions=1,
        )
        assert plan.decisions[0].status is SchedulerAdmissionStatus.ADMITTED

        client = PostgreSqlCellClient(scheduler)
        ticket = await SchedulerTaskLaunchPreparationService().apply_async(
            scheduler_ref=scheduler_ref,
            command=_LiveCellCommand(command_ref),
            candidate=candidate,
            plan=plan,
            catalog=SchedulerHandlerCatalog((_LiveCellHandler,)),
            transaction=client,
            applied_at=stamp(1),
        )
        assert ticket.launch_commit.transaction_ref.startswith(
            "scheduler-launch-transaction:"
        )

        running_attempts = await client.scan_running_attempts(
            scheduler_ref=scheduler_ref,
            limit=256,
        )
        matching_attempts = tuple(
            item
            for item in running_attempts
            if item.attempt_ref == ticket.attempt.attempt_ref
        )
        assert len(matching_attempts) == 1
        running_attempt = matching_attempts[0]
        assert (
            running_attempt.launch_transaction_ref
            == ticket.launch_commit.transaction_ref
        )
        assert running_attempt.task_ref == task.task_ref
        assert running_attempt.reservation_ref == ticket.reservation.reservation_ref
        assert running_attempt.provider_ref == _LiveCellHandler.EXECUTION_POLICY.provider_ref
        assert running_attempt.execution_boundary == "in_process"
        assert running_attempt.task_state == "running"
        assert running_attempt.reservation_status == "active"

        information_sink = _LiveCellInformationSink()
        lifecycle = SchedulerHandlerInstanceLifecycleService()
        created = lifecycle.create(
            ticket=ticket,
            factory=ExplicitSchedulerHandlerFactory(
                {
                    _LiveCellHandler.HANDLER_REF: (
                        lambda _binding_value, _ticket_value: _LiveCellHandler()
                    )
                }
            ),
            information_sink=information_sink,
            created_at=stamp(2),
        )
        lease = lifecycle.start(
            created=created,
            information_sink=information_sink,
            started_at=stamp(3),
        )
        execution_times = [stamp(4), stamp(5)]

        def utc_now() -> str:
            return execution_times.pop(0)

        outcome = await SchedulerHandlerExecutionService().execute(
            lease=lease,
            result_projector=_LiveCellResultProjector(),
            failure_classifier=_LiveCellFailureClassifier(),
            closer=_LiveCellCloser(),
            information_sink=information_sink,
            utc_now=utc_now,
        )
        assert outcome.status.value == "succeeded"
        assert outcome.completion is not None

        receipt = await client.commit_outcome(
            outcome=outcome,
            released_at=stamp(6),
        )
        replay = await client.commit_outcome(
            outcome=outcome,
            released_at=stamp(7),
        )
        assert replay == receipt
        assert replay.released_at == stamp(6)

        remaining_running_attempts = await client.scan_running_attempts(
            scheduler_ref=scheduler_ref,
            limit=256,
        )
        assert all(
            item.attempt_ref != ticket.attempt.attempt_ref
            for item in remaining_running_attempts
        )

        cursor = connection.cursor()
        try:
            cursor.execute(
                "SELECT state, state_version FROM scheduler_tasks WHERE task_ref = %s",
                (task.task_ref,),
            )
            assert cursor.fetchone() == ("completed", 4)
            cursor.execute(
                "SELECT state, result_ref, provider_ref, execution_boundary "
                "FROM scheduler_task_attempts WHERE attempt_ref = %s",
                (ticket.attempt.attempt_ref,),
            )
            (
                attempt_state,
                result_ref,
                provider_ref,
                execution_boundary,
            ) = cursor.fetchone()
            assert attempt_state == "succeeded"
            assert result_ref == outcome.completion.result.result_ref
            assert provider_ref == "provider:live-postgresql-cell-roundtrip"
            assert execution_boundary == "in_process"
            cursor.execute(
                "SELECT provider_ref, execution_boundary, close_execution_ref, "
                "provider_proof_ref, provider_proof_digest, close_succeeded, "
                "close_error_type, close_error_message "
                "FROM scheduler_handler_execution_closure_receipts "
                "WHERE attempt_ref = %s",
                (ticket.attempt.attempt_ref,),
            )
            assert cursor.fetchone() == (
                "provider:live-postgresql-cell-roundtrip",
                "in_process",
                outcome.close_receipt.execution_ref,
                "",
                "",
                True,
                "",
                "",
            )
            cursor.execute(
                "SELECT status FROM scheduler_resource_reservations "
                "WHERE reservation_ref = %s",
                (ticket.reservation.reservation_ref,),
            )
            assert cursor.fetchone() == ("released",)
            cursor.execute(
                "SELECT reserved FROM scheduler_resource_inventory "
                "WHERE resource_ref = %s",
                (resource_ref,),
            )
            assert cursor.fetchone() == (0,)
            cursor.execute(
                "SELECT consumed_scheduler_steps, consumed_specialist_visits "
                "FROM scheduler_command_budget_states WHERE command_ref = %s",
                (command_ref,),
            )
            assert cursor.fetchone() == (1, 0)
            cursor.execute(
                "SELECT COUNT(*) FROM scheduler_task_results WHERE attempt_ref = %s",
                (ticket.attempt.attempt_ref,),
            )
            assert cursor.fetchone() == (1,)
            cursor.execute(
                "SELECT COUNT(*) FROM scheduler_handler_execution_transactions "
                "WHERE attempt_ref = %s",
                (ticket.attempt.attempt_ref,),
            )
            assert cursor.fetchone() == (1,)
        finally:
            cursor.close()
        connection.commit()
    finally:
        if service_task is None:
            binding.close()
        else:
            stop_event.set()
            await asyncio.wait_for(service_task, timeout=5)
