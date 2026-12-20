"""Relational SQL authority for typed GitHub research Scheduler commands.

The command object graph remains the in-process authority.  This adapter stores
that graph in normalized SQL tables and reconstructs the same classes on read.
It accepts an injected DB-API connection, opens no driver, creates no Scheduler,
uses no filesystem queue, and stores no JSON document or JSON column.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from context.github_research_scheduler_command_0287 import (
    COMMAND_WRITE_RESULT_SCHEMA,
    GitHubResearchCorrelation,
    GitHubResearchPayload,
    GitHubResearchSchedulerCommand,
    GitHubResearchSchedulerCommandStore,
    ResearchExecutionBudget,
    SchedulerAuthorization,
    SchedulerCommandSqlWriteResult,
)
from context.sql_context_store import SqlContextStorePolicy
from runtime.scheduler_route_adapter import SchedulerRouteRequest

SCHEDULER_COMMAND_SQL_AUTHORITY_VERSION = "0287.r16.r25"
SCHEDULER_COMMAND_SQL_CLAIM_VERSION = "0287.r16.r26-restored-r16-r48-r49-r1"
SCHEDULER_COMMAND_STATE_SCHEMA = "missipy.scheduler.command_sql_state.v1"
SCHEDULER_COMMAND_CLAIM_SCHEMA = "missipy.scheduler.command_sql_claim.v1"
DEFAULT_SCHEDULER_COMMAND_AUTHORITY_REF = (
    "sql-authority:github-research-scheduler-commands"
)

_ALLOWED_STATES = frozenset(
    {"pending", "claimed", "running", "completed", "failed", "cancelled"}
)


class GitHubResearchSchedulerCommandSqlAuthorityError(RuntimeError):
    """Raised when relational command persistence cannot fail closed."""


class _Cursor(Protocol):
    def execute(
        self,
        sql: str,
        parameters: Sequence[object] = (),
    ) -> object: ...

    def fetchone(self) -> Sequence[object] | None: ...

    def fetchall(self) -> Sequence[Sequence[object]]: ...

    def close(self) -> object: ...


class _Connection(Protocol):
    def cursor(self) -> _Cursor: ...

    def commit(self) -> object: ...

    def rollback(self) -> object: ...


@dataclass(frozen=True, slots=True)
class SchedulerCommandSqlState:
    """Durable lifecycle state for one Scheduler command."""

    schema: str
    command_ref: str
    state: str
    state_version: int
    updated_at: str
    claimed_by: str
    claimed_at: str
    started_at: str
    completed_at: str
    failed_at: str
    last_error_code: str

    def __post_init__(self) -> None:
        if self.schema != SCHEDULER_COMMAND_STATE_SCHEMA:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "unsupported Scheduler command state schema"
            )
        if self.state not in _ALLOWED_STATES:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "unsupported Scheduler command state"
            )
        if self.state_version < 1:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "state_version must be positive"
            )


@dataclass(frozen=True, slots=True)
class SchedulerCommandSqlClaim:
    """Atomic SQL claim returned only to the running canonical Scheduler."""

    schema: str
    scheduler_ref: str
    claimed_at: str
    command: GitHubResearchSchedulerCommand
    state: SchedulerCommandSqlState

    def __post_init__(self) -> None:
        if self.schema != SCHEDULER_COMMAND_CLAIM_SCHEMA:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "unsupported Scheduler command claim schema"
            )
        _require_scheduler_ref(self.scheduler_ref)
        _require_utc("claimed_at", self.claimed_at)
        if self.state.command_ref != self.command.command_ref:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "claim command and state references differ"
            )
        if self.state.state != "claimed":
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "claim state must be claimed"
            )
        if self.state.claimed_by != self.scheduler_ref:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "claim owner mismatch"
            )
        if self.state.claimed_at != self.claimed_at:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "claim timestamp mismatch"
            )


class DbApiGitHubResearchSchedulerCommandStore(
    GitHubResearchSchedulerCommandStore
):
    """Normalized DB-API store for immutable typed research commands."""

    def __init__(
        self,
        connection: _Connection,
        policy: SqlContextStorePolicy | None = None,
        *,
        authority_ref: str = DEFAULT_SCHEDULER_COMMAND_AUTHORITY_REF,
    ) -> None:
        if not authority_ref.startswith("sql-authority:"):
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "authority_ref must start with sql-authority:"
            )
        self._connection = connection
        self._policy = policy or SqlContextStorePolicy()
        self._authority_ref = authority_ref

    @property
    def authority_ref(self) -> str:
        return self._authority_ref

    def initialize_schema(self) -> None:
        """Create the normalized command authority schema idempotently."""

        statements = (
            """
            CREATE TABLE IF NOT EXISTS scheduler_commands (
                command_ref TEXT PRIMARY KEY,
                command_schema TEXT NOT NULL,
                command_kind TEXT NOT NULL,
                command_digest TEXT NOT NULL UNIQUE,
                issued_at TEXT NOT NULL,
                priority INTEGER NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_command_authorizations (
                command_ref TEXT PRIMARY KEY,
                authorization_schema TEXT NOT NULL,
                policy_decision_id TEXT NOT NULL UNIQUE,
                policy_ref TEXT NOT NULL,
                decision_digest TEXT NOT NULL,
                decision TEXT NOT NULL,
                automatic BOOLEAN NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_command_github_correlations (
                command_ref TEXT PRIMARY KEY,
                repository TEXT NOT NULL,
                issue_number INTEGER NOT NULL,
                run_id TEXT NOT NULL,
                conversation_ref TEXT NOT NULL,
                return_route_ref TEXT NOT NULL,
                UNIQUE (repository, issue_number, run_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_command_research_payloads (
                command_ref TEXT PRIMARY KEY,
                work_package_ref TEXT NOT NULL,
                route_candidate_ref TEXT NOT NULL,
                requested_status TEXT NOT NULL,
                request_mode TEXT NOT NULL,
                parent_event_ref TEXT NOT NULL,
                context_generation INTEGER NOT NULL,
                admissibility_digest TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_command_context_refs (
                command_ref TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                context_ref TEXT NOT NULL,
                PRIMARY KEY (command_ref, ordinal),
                UNIQUE (command_ref, context_ref)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_command_evidence_refs (
                command_ref TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                evidence_ref TEXT NOT NULL,
                PRIMARY KEY (command_ref, ordinal),
                UNIQUE (command_ref, evidence_ref)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_command_execution_budgets (
                command_ref TEXT PRIMARY KEY,
                max_scheduler_steps INTEGER NOT NULL,
                max_specialist_visits INTEGER NOT NULL,
                max_wall_time_s DOUBLE PRECISION NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_command_route_requests (
                command_ref TEXT PRIMARY KEY,
                route_request_schema TEXT NOT NULL,
                request_id TEXT NOT NULL UNIQUE,
                route_id TEXT NOT NULL,
                task_id TEXT NOT NULL UNIQUE,
                holder TEXT NOT NULL,
                scope TEXT NOT NULL,
                authorized BOOLEAN NOT NULL,
                policy_decision_id TEXT NOT NULL,
                ttl_seconds INTEGER NOT NULL,
                activate BOOLEAN NOT NULL,
                requested_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_command_states (
                command_ref TEXT PRIMARY KEY,
                state_schema TEXT NOT NULL,
                state TEXT NOT NULL,
                state_version INTEGER NOT NULL,
                updated_at TEXT NOT NULL,
                claimed_by TEXT NOT NULL,
                claimed_at TEXT NOT NULL,
                started_at TEXT NOT NULL,
                completed_at TEXT NOT NULL,
                failed_at TEXT NOT NULL,
                last_error_code TEXT NOT NULL
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_scheduler_commands_priority
            ON scheduler_commands(priority, issued_at, command_ref)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_scheduler_command_states_pending
            ON scheduler_command_states(state, updated_at, command_ref)
            """,
        )
        for statement in statements:
            self._execute(statement)
        self._commit_if_needed()

    def put_command(
        self,
        command: GitHubResearchSchedulerCommand,
    ) -> SchedulerCommandSqlWriteResult:
        """Insert one immutable command or acknowledge an exact replay."""

        if not isinstance(command, GitHubResearchSchedulerCommand):
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "command must be a GitHubResearchSchedulerCommand"
            )
        existing = self._load_command(command.command_ref)
        if existing is not None:
            try:
                replay = self._replay_or_collision(existing, command)
                self._commit_if_needed()
                return replay
            except Exception:
                self._rollback_if_possible()
                raise

        try:
            self._insert_command_graph(command)
            self._commit_if_needed()
        except Exception as exc:  # noqa: BLE001 — hiérarchies DB-API variables selon le pilote.
            self._rollback_if_possible()
            try:
                concurrent = self.get_command(command.command_ref)
            except Exception:  # noqa: BLE001 - preserve sanitized failure
                concurrent = None
            if concurrent is not None:
                return self._replay_or_collision(concurrent, command)
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "Scheduler command SQL insertion failed "
                f"({type(exc).__name__})"
            ) from None

        return SchedulerCommandSqlWriteResult(
            schema=COMMAND_WRITE_RESULT_SCHEMA,
            command_ref=command.command_ref,
            command_digest=command.command_digest,
            authority_ref=self._authority_ref,
            inserted=True,
            idempotent_replay=False,
        )

    def get_command(
        self,
        command_ref: str,
    ) -> GitHubResearchSchedulerCommand | None:
        """Read one command and close the standalone DB-API transaction."""
        try:
            command = self._load_command(command_ref)
            self._commit_if_needed()
            return command
        except Exception:
            self._rollback_if_possible()
            raise

    def _load_command(
        self,
        command_ref: str,
    ) -> GitHubResearchSchedulerCommand | None:
        """Reconstruct one command with three bounded relational reads."""
        p = self._placeholder
        row = self._fetchone(
            "SELECT "
            "c.command_schema, c.command_ref, c.command_digest, c.issued_at, "
            "c.priority, "
            "a.command_ref, a.authorization_schema, a.policy_decision_id, "
            "a.policy_ref, a.decision_digest, a.decision, a.automatic, "
            "g.command_ref, g.repository, g.issue_number, g.run_id, "
            "g.conversation_ref, g.return_route_ref, "
            "r.command_ref, r.work_package_ref, r.route_candidate_ref, "
            "r.requested_status, r.request_mode, r.parent_event_ref, "
            "r.context_generation, r.admissibility_digest, "
            "b.command_ref, b.max_scheduler_steps, b.max_specialist_visits, "
            "b.max_wall_time_s, "
            "q.command_ref, q.route_request_schema, q.request_id, q.route_id, "
            "q.task_id, q.holder, q.scope, q.authorized, "
            "q.policy_decision_id, q.ttl_seconds, q.activate, q.requested_at "
            "FROM scheduler_commands c "
            "LEFT JOIN scheduler_command_authorizations a "
            "ON a.command_ref = c.command_ref "
            "LEFT JOIN scheduler_command_github_correlations g "
            "ON g.command_ref = c.command_ref "
            "LEFT JOIN scheduler_command_research_payloads r "
            "ON r.command_ref = c.command_ref "
            "LEFT JOIN scheduler_command_execution_budgets b "
            "ON b.command_ref = c.command_ref "
            "LEFT JOIN scheduler_command_route_requests q "
            "ON q.command_ref = c.command_ref "
            f"WHERE c.command_ref = {p}",
            (command_ref,),
        )
        if row is None:
            return None

        for index, label in (
            (5, "authorization"),
            (12, "GitHub correlation"),
            (18, "research payload"),
            (26, "execution budget"),
            (30, "route request"),
        ):
            if row[index] is None:
                raise GitHubResearchSchedulerCommandSqlAuthorityError(
                    "incomplete Scheduler command authority: missing " + label
                )

        root = row[0:5]
        authorization = row[6:12]
        correlation = row[13:18]
        research = row[19:26]
        budget = row[27:30]
        route = row[31:42]
        context_refs = tuple(
            str(item[0])
            for item in self._fetchall(
                "SELECT context_ref FROM scheduler_command_context_refs "
                f"WHERE command_ref = {p} ORDER BY ordinal",
                (command_ref,),
            )
        )
        evidence_refs = tuple(
            str(item[0])
            for item in self._fetchall(
                "SELECT evidence_ref FROM scheduler_command_evidence_refs "
                f"WHERE command_ref = {p} ORDER BY ordinal",
                (command_ref,),
            )
        )

        return GitHubResearchSchedulerCommand(
            schema=str(root[0]),
            command_ref=str(root[1]),
            command_digest=str(root[2]),
            issued_at=str(root[3]),
            priority=self._sql_integer(root[4], "priority"),
            authorization=SchedulerAuthorization(
                schema=str(authorization[0]),
                policy_decision_id=str(authorization[1]),
                policy_ref=str(authorization[2]),
                decision_digest=str(authorization[3]),
                decision=str(authorization[4]),
                automatic=bool(authorization[5]),
            ),
            correlation=GitHubResearchCorrelation(
                repository=str(correlation[0]),
                issue_number=self._sql_integer(correlation[1], "issue_number"),
                run_id=str(correlation[2]),
                conversation_ref=str(correlation[3]),
                return_route_ref=str(correlation[4]),
            ),
            research=GitHubResearchPayload(
                work_package_ref=str(research[0]),
                route_candidate_ref=str(research[1]),
                requested_status=str(research[2]),
                request_mode=str(research[3]),
                parent_event_ref=str(research[4]),
                context_generation=self._sql_integer(research[5], "context_generation"),
                context_refs=context_refs,
                evidence_refs=evidence_refs,
                admissibility_digest=str(research[6]),
            ),
            execution_budget=ResearchExecutionBudget(
                max_scheduler_steps=self._sql_integer(budget[0], "max_scheduler_steps"),
                max_specialist_visits=self._sql_integer(budget[1], "max_specialist_visits"),
                max_wall_time_s=self._sql_float(budget[2], "max_wall_time_s"),
            ),
            route_request=SchedulerRouteRequest(
                schema=str(route[0]),
                request_id=str(route[1]),
                route_id=str(route[2]),
                task_id=str(route[3]),
                holder=str(route[4]),
                scope=str(route[5]),
                authorized=bool(route[6]),
                policy_decision_id=str(route[7]),
                ttl_seconds=self._sql_integer(route[8], "ttl_seconds"),
                activate=bool(route[9]),
                requested_at=str(route[10]),
            ),
        )

    def get_state(self, command_ref: str) -> SchedulerCommandSqlState | None:
        """Read one command state and close the standalone DB-API transaction."""
        try:
            state = self._load_state(command_ref)
            self._commit_if_needed()
            return state
        except Exception:
            self._rollback_if_possible()
            raise

    def _load_state(self, command_ref: str) -> SchedulerCommandSqlState | None:
        p = self._placeholder
        row = self._fetchone(
            "SELECT state_schema, command_ref, state, state_version, "
            "updated_at, claimed_by, claimed_at, started_at, completed_at, "
            "failed_at, last_error_code FROM scheduler_command_states "
            f"WHERE command_ref = {p}",
            (command_ref,),
        )
        if row is None:
            return None
        return SchedulerCommandSqlState(
            schema=str(row[0]),
            command_ref=str(row[1]),
            state=str(row[2]),
            state_version=self._sql_integer(row[3], "state_version"),
            updated_at=str(row[4]),
            claimed_by=str(row[5]),
            claimed_at=str(row[6]),
            started_at=str(row[7]),
            completed_at=str(row[8]),
            failed_at=str(row[9]),
            last_error_code=str(row[10]),
        )

    def claim_or_resume_active(
        self,
        *,
        scheduler_ref: str,
        claimed_at: str,
    ) -> str | None:
        """Resume this Scheduler's active command before claiming another one.

        A lost cellular reply or process restart must not consume a second
        pending command while the first command remains claimed/running.
        The canonical Scheduler serializes these requests through its own
        EventBus; the existing claim CTE remains the atomic pending transition.
        """
        _require_scheduler_ref(scheduler_ref)
        _require_utc("claimed_at", claimed_at)
        try:
            active = self._fetchone(
                "SELECT command_ref FROM scheduler_command_states "
                "WHERE claimed_by = " + self._placeholder
                + " AND state IN (" + self._placeholder + ", "
                + self._placeholder + ") "
                "ORDER BY claimed_at, command_ref LIMIT 1",
                (scheduler_ref, "claimed", "running"),
            )
            if active is not None:
                command_ref = active[0]
                if not isinstance(command_ref, str) or not command_ref:
                    raise GitHubResearchSchedulerCommandSqlAuthorityError(
                        "active Scheduler command reference is malformed"
                    )
                self._commit_if_needed()
                return command_ref
            command_ref = self._claim_next_pending_reference(
                scheduler_ref=scheduler_ref,
                claimed_at=claimed_at,
            )
            self._commit_if_needed()
            return command_ref
        except GitHubResearchSchedulerCommandSqlAuthorityError:
            self._rollback_if_possible()
            raise
        except Exception as exc:  # noqa: BLE001 — pilote DB-API variable.
            self._rollback_if_possible()
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "Scheduler command claim/resume failed "
                f"({type(exc).__name__})"
            ) from None

    def claim_next_pending(
        self,
        *,
        scheduler_ref: str,
        claimed_at: str,
    ) -> SchedulerCommandSqlClaim | None:
        """Atomically claim the highest-priority pending command."""

        _require_scheduler_ref(scheduler_ref)
        _require_utc("claimed_at", claimed_at)
        try:
            row = (
                self._claim_next_pending_qmark(
                    scheduler_ref=scheduler_ref,
                    claimed_at=claimed_at,
                )
                if self._policy.paramstyle == "qmark"
                else self._claim_next_pending_postgresql(
                    scheduler_ref=scheduler_ref,
                    claimed_at=claimed_at,
                )
            )
            if row is None:
                self._commit_if_needed()
                return None
            command_ref = str(row[0])
            command = self._load_command(command_ref)
            state = self._load_state(command_ref)
            if command is None or state is None:
                raise GitHubResearchSchedulerCommandSqlAuthorityError(
                    "claimed Scheduler command could not be reconstructed"
                )
            claim = SchedulerCommandSqlClaim(
                schema=SCHEDULER_COMMAND_CLAIM_SCHEMA,
                scheduler_ref=scheduler_ref,
                claimed_at=claimed_at,
                command=command,
                state=state,
            )
            self._commit_if_needed()
            return claim
        except GitHubResearchSchedulerCommandSqlAuthorityError:
            self._rollback_if_possible()
            raise
        except Exception as exc:  # noqa: BLE001 — hiérarchies DB-API variables selon le pilote.
            self._rollback_if_possible()
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "Scheduler command SQL claim failed "
                f"({type(exc).__name__})"
            ) from None

    def _claim_next_pending_postgresql(
        self,
        *,
        scheduler_ref: str,
        claimed_at: str,
    ) -> Sequence[object] | None:
        return self._fetchone(
            "WITH candidate AS ("
            "SELECT c.command_ref FROM scheduler_commands c "
            "JOIN scheduler_command_states s "
            "ON s.command_ref = c.command_ref "
            "WHERE s.state = %s "
            "ORDER BY c.priority DESC, c.issued_at, c.command_ref "
            "FOR UPDATE OF s SKIP LOCKED LIMIT 1"
            ") "
            "UPDATE scheduler_command_states s SET "
            "state = %s, state_version = s.state_version + 1, "
            "updated_at = %s, claimed_by = %s, claimed_at = %s "
            "FROM candidate "
            "WHERE s.command_ref = candidate.command_ref "
            "AND s.state = %s "
            "RETURNING s.command_ref, s.state_version",
            (
                "pending",
                "claimed",
                claimed_at,
                scheduler_ref,
                claimed_at,
                "pending",
            ),
        )

    def _claim_next_pending_qmark(
        self,
        *,
        scheduler_ref: str,
        claimed_at: str,
    ) -> Sequence[object] | None:
        return self._fetchone(
            "WITH candidate AS ("
            "SELECT c.command_ref FROM scheduler_commands c "
            "JOIN scheduler_command_states s "
            "ON s.command_ref = c.command_ref "
            "WHERE s.state = ? "
            "ORDER BY c.priority DESC, c.issued_at, c.command_ref "
            "LIMIT 1"
            ") "
            "UPDATE scheduler_command_states SET "
            "state = ?, state_version = state_version + 1, "
            "updated_at = ?, claimed_by = ?, claimed_at = ? "
            "WHERE command_ref = (SELECT command_ref FROM candidate) "
            "AND state = ? "
            "RETURNING command_ref, state_version",
            (
                "pending",
                "claimed",
                claimed_at,
                scheduler_ref,
                claimed_at,
                "pending",
            ),
        )

    def _claim_next_pending_reference(
        self,
        *,
        scheduler_ref: str,
        claimed_at: str,
    ) -> str | None:
        """Atomically claim a pending command and return only its reference."""
        row = (
            self._claim_next_pending_qmark(
                scheduler_ref=scheduler_ref,
                claimed_at=claimed_at,
            )
            if self._policy.paramstyle == "qmark"
            else self._claim_next_pending_postgresql(
                scheduler_ref=scheduler_ref,
                claimed_at=claimed_at,
            )
        )
        if row is None:
            return None
        if len(row) != 2:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "claimed Scheduler command reference row is malformed"
            )
        command_ref = row[0]
        if (
            not isinstance(command_ref, str)
            or not command_ref.startswith("scheduler-command:")
            or not command_ref[len("scheduler-command:") :].strip()
        ):
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "claimed Scheduler command reference is malformed"
            )
        self._sql_integer(row[1], "state_version")
        return command_ref

    def list_pending_command_refs(self, *, limit: int = 100) -> tuple[str, ...]:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "limit must be a positive integer"
            )
        p = self._placeholder
        try:
            rows = self._fetchall(
                "SELECT c.command_ref FROM scheduler_commands c "
                "JOIN scheduler_command_states s "
                "ON s.command_ref = c.command_ref "
                f"WHERE s.state = {p} "
                "ORDER BY c.priority DESC, c.issued_at, c.command_ref "
                f"LIMIT {p}",
                ("pending", limit),
            )
            result = tuple(str(row[0]) for row in rows)
            self._commit_if_needed()
            return result
        except Exception:
            self._rollback_if_possible()
            raise

    def _insert_command_graph(
        self,
        command: GitHubResearchSchedulerCommand,
    ) -> None:
        self._insert(
            "scheduler_commands",
            (
                "command_ref",
                "command_schema",
                "command_kind",
                "command_digest",
                "issued_at",
                "priority",
            ),
            (
                command.command_ref,
                command.schema,
                "github-research",
                command.command_digest,
                command.issued_at,
                command.priority,
            ),
        )
        authorization = command.authorization
        self._insert(
            "scheduler_command_authorizations",
            (
                "command_ref",
                "authorization_schema",
                "policy_decision_id",
                "policy_ref",
                "decision_digest",
                "decision",
                "automatic",
            ),
            (
                command.command_ref,
                authorization.schema,
                authorization.policy_decision_id,
                authorization.policy_ref,
                authorization.decision_digest,
                authorization.decision,
                authorization.automatic,
            ),
        )
        correlation = command.correlation
        self._insert(
            "scheduler_command_github_correlations",
            (
                "command_ref",
                "repository",
                "issue_number",
                "run_id",
                "conversation_ref",
                "return_route_ref",
            ),
            (
                command.command_ref,
                correlation.repository,
                correlation.issue_number,
                correlation.run_id,
                correlation.conversation_ref,
                correlation.return_route_ref,
            ),
        )
        research = command.research
        self._insert(
            "scheduler_command_research_payloads",
            (
                "command_ref",
                "work_package_ref",
                "route_candidate_ref",
                "requested_status",
                "request_mode",
                "parent_event_ref",
                "context_generation",
                "admissibility_digest",
            ),
            (
                command.command_ref,
                research.work_package_ref,
                research.route_candidate_ref,
                research.requested_status,
                research.request_mode,
                research.parent_event_ref,
                research.context_generation,
                research.admissibility_digest,
            ),
        )
        for ordinal, context_ref in enumerate(research.context_refs):
            self._insert(
                "scheduler_command_context_refs",
                ("command_ref", "ordinal", "context_ref"),
                (command.command_ref, ordinal, context_ref),
            )
        for ordinal, evidence_ref in enumerate(research.evidence_refs):
            self._insert(
                "scheduler_command_evidence_refs",
                ("command_ref", "ordinal", "evidence_ref"),
                (command.command_ref, ordinal, evidence_ref),
            )
        budget = command.execution_budget
        self._insert(
            "scheduler_command_execution_budgets",
            (
                "command_ref",
                "max_scheduler_steps",
                "max_specialist_visits",
                "max_wall_time_s",
            ),
            (
                command.command_ref,
                budget.max_scheduler_steps,
                budget.max_specialist_visits,
                float(budget.max_wall_time_s),
            ),
        )
        route = command.route_request
        self._insert(
            "scheduler_command_route_requests",
            (
                "command_ref",
                "route_request_schema",
                "request_id",
                "route_id",
                "task_id",
                "holder",
                "scope",
                "authorized",
                "policy_decision_id",
                "ttl_seconds",
                "activate",
                "requested_at",
            ),
            (
                command.command_ref,
                route.schema,
                route.request_id,
                route.route_id,
                route.task_id,
                route.holder,
                route.scope,
                route.authorized,
                route.policy_decision_id,
                route.ttl_seconds,
                route.activate,
                route.requested_at,
            ),
        )
        self._insert(
            "scheduler_command_states",
            (
                "command_ref",
                "state_schema",
                "state",
                "state_version",
                "updated_at",
                "claimed_by",
                "claimed_at",
                "started_at",
                "completed_at",
                "failed_at",
                "last_error_code",
            ),
            (
                command.command_ref,
                SCHEDULER_COMMAND_STATE_SCHEMA,
                "pending",
                1,
                command.issued_at,
                "",
                "",
                "",
                "",
                "",
                "",
            ),
        )

    def _replay_or_collision(
        self,
        existing: GitHubResearchSchedulerCommand,
        command: GitHubResearchSchedulerCommand,
    ) -> SchedulerCommandSqlWriteResult:
        if existing != command:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                "immutable Scheduler command collision"
            )
        return SchedulerCommandSqlWriteResult(
            schema=COMMAND_WRITE_RESULT_SCHEMA,
            command_ref=command.command_ref,
            command_digest=command.command_digest,
            authority_ref=self._authority_ref,
            inserted=False,
            idempotent_replay=True,
        )

    @property
    def _placeholder(self) -> str:
        return "?" if self._policy.paramstyle == "qmark" else "%s"

    def _insert(
        self,
        table: str,
        columns: tuple[str, ...],
        values: tuple[object, ...],
    ) -> None:
        placeholders = ", ".join(self._placeholder for _ in columns)
        names = ", ".join(columns)
        self._execute(
            f"INSERT INTO {table} ({names}) VALUES ({placeholders})",
            values,
        )

    def _execute(
        self,
        sql: str,
        parameters: Sequence[object] = (),
    ) -> None:
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, parameters)
        finally:
            cursor.close()

    def _fetchone(
        self,
        sql: str,
        parameters: Sequence[object],
    ) -> Sequence[object] | None:
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, parameters)
            return cursor.fetchone()
        finally:
            cursor.close()

    def _fetchall(
        self,
        sql: str,
        parameters: Sequence[object],
    ) -> Sequence[Sequence[object]]:
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, parameters)
            return cursor.fetchall()
        finally:
            cursor.close()

    def _required_row(
        self,
        sql: str,
        parameters: Sequence[object],
        label: str,
    ) -> Sequence[object]:
        row = self._fetchone(sql, parameters)
        if row is None:
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                f"incomplete Scheduler command authority: missing {label}"
            )
        return row

    def _commit_if_needed(self) -> None:
        if self._policy.auto_commit:
            self._connection.commit()

    @staticmethod
    def _sql_integer(value: object, field: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                f"valeur SQL entière invalide pour {field}: {type(value).__name__}"
            )
        return value

    @staticmethod
    def _sql_float(value: object, field: str) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                f"valeur SQL numérique invalide pour {field}: {type(value).__name__}"
            )
        result = float(value)
        if not math.isfinite(result):
            raise GitHubResearchSchedulerCommandSqlAuthorityError(
                f"valeur SQL numérique non finie pour {field}"
            )
        return result

    def _rollback_if_possible(self) -> None:
        rollback = getattr(self._connection, "rollback", None)
        if callable(rollback):
            rollback()


_SCHEDULER_REF_RE = re.compile(r"^scheduler:[^\s]+$")


def _require_scheduler_ref(value: str) -> None:
    if not isinstance(value, str) or not _SCHEDULER_REF_RE.fullmatch(value):
        raise GitHubResearchSchedulerCommandSqlAuthorityError(
            "scheduler_ref must be a typed scheduler: reference"
        )


def _require_utc(name: str, value: str) -> None:
    if not isinstance(value, str) or "T" not in value or not value.endswith("Z"):
        raise GitHubResearchSchedulerCommandSqlAuthorityError(
            f"{name} must be a UTC timestamp ending with Z"
        )


__all__ = (
    "DEFAULT_SCHEDULER_COMMAND_AUTHORITY_REF",
    "SCHEDULER_COMMAND_CLAIM_SCHEMA",
    "SCHEDULER_COMMAND_SQL_AUTHORITY_VERSION",
    "SCHEDULER_COMMAND_SQL_CLAIM_VERSION",
    "SCHEDULER_COMMAND_STATE_SCHEMA",
    "DbApiGitHubResearchSchedulerCommandStore",
    "GitHubResearchSchedulerCommandSqlAuthorityError",
    "SchedulerCommandSqlClaim",
    "SchedulerCommandSqlState",
)
