from __future__ import annotations

import sqlite3
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from context.github_research_scheduler_command_0287 import (
    ResearchExecutionBudget,
    build_typed_github_research_scheduler_command,
    decode_github_research_scheduler_command,
)
from context.github_research_scheduler_command_sql_authority_0287 import (
    DbApiGitHubResearchSchedulerCommandStore,
    GitHubResearchSchedulerCommandSqlAuthorityError,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient


def _intake() -> dict[str, object]:
    repository = "newicody/projects"
    run_id = "29673341210"
    issue_number = 54
    repository_key = "newicody-projects"
    policy_decision_id = (
        "policy-decision:github-research-auto:bc375aafe1206a60e39b1e9e"
    )
    route_id = (
        "route-github-research-laboratory-a681c7356d4ea43e433a7cb5"
    )
    task_id = "task-github-research-a681c7356d4ea43e433a7cb5"
    requested_at = "2026-07-19T06:11:32Z"
    candidate = {
        "schema": "missipy.github.research_laboratory_route_candidate.v1",
        "admissibility_digest": (
            "a681c7356d4ea43e433a7cb50ffa581532091cd29a628d8e18492b7cc4dfd1de"
        ),
        "context_generation": 0,
        "context_refs": [
            f"github-actions-ready-run:{repository_key}:{run_id}"
        ],
        "conversation_ref": (
            f"github-research-conversation:{repository_key}:"
            f"{issue_number}:{run_id}"
        ),
        "evidence_refs": [
            f"github-actions-artifact:{repository_key}:{run_id}:8438033314",
            f"github-actions-artifact:{repository_key}:{run_id}:8438033380",
            f"github-actions-artifact:{repository_key}:{run_id}:8438033437",
        ],
        "issue_number": issue_number,
        "parent_event_ref": "",
        "repository": repository,
        "request_mode": "initial",
        "requested_status": "Recherche",
        "return_route_ref": (
            f"github-issue-return:{repository_key}:{issue_number}"
        ),
        "route_candidate_ref": (
            "research-route-candidate:a681c7356d4ea43e433a7cb5"
        ),
        "run_id": run_id,
        "work_package_ref": "research-work-package:b30f73efd0284f04a27882f9",
    }
    route_request = {
        "schema": "missipy.scheduler.route_adapter_request.v1",
        "request_id": (
            "request-scheduler-candidate-github-research-"
            "a681c7356d4ea43e433a7cb5"
        ),
        "route_id": route_id,
        "task_id": task_id,
        "holder": "scheduler",
        "scope": "route.write",
        "authorized": True,
        "policy_decision_id": policy_decision_id,
        "ttl_seconds": 300,
        "activate": True,
        "requested_at": requested_at,
    }
    intake_candidate = {
        "schema": "missipy.github_artifact.scheduler_intake_candidate.v1",
        "repository": repository,
        "run_id": run_id,
        "policy_decision_id": policy_decision_id,
        "dataset_root_ref": candidate["work_package_ref"],
        "observation_ref": candidate["route_candidate_ref"],
        "route_id": route_id,
        "task_id": task_id,
        "requested_at": requested_at,
        "authorized": True,
        "scheduler_route_request_ready": True,
        "status": "planned",
        "priority": 60,
    }
    return {
        "schema": "missipy.github.research_scheduler_intake_report.v1",
        "valid": True,
        "status": "scheduler-requests-ready",
        "results": [
            {
                "schema": "missipy.github.research_scheduler_intake.v1",
                "valid": True,
                "authorized": True,
                "status": "scheduler-request-ready",
                "scheduler_dispatch_started": False,
                "laboratory_execution_started": False,
                "research_route_candidate": candidate,
                "policy_decision": {
                    "schema": (
                        "missipy.github."
                        "research_automatic_scheduler_policy_decision.v1"
                    ),
                    "policy_decision_id": policy_decision_id,
                    "policy_ref": "policy:github-research:auto-scheduler:r16-r8",
                    "decision_digest": (
                        "bc375aafe1206a60e39b1e9e4053d8dc"
                        "1de63b570788e7c6f47cbf8f0c1e981f"
                    ),
                    "decision": "approve",
                    "automatic": True,
                },
                "scheduler_route_request": route_request,
                "scheduler_intake_plan": {
                    "schema": "missipy.github_artifact.scheduler_intake_plan.v1",
                    "authorized": True,
                    "calls_handle_scheduler_route_request": False,
                    "candidate": intake_candidate,
                },
            }
        ],
    }


def _command(*, max_steps: int = 16):
    result = build_typed_github_research_scheduler_command(
        scheduler_intake_report=_intake(),
        execution_budget=ResearchExecutionBudget(
            max_scheduler_steps=max_steps,
            max_specialist_visits=2,
            max_wall_time_s=1800,
        ),
    )
    assert result.valid is True
    assert result.command is not None
    return result.command


def _store():
    connection = sqlite3.connect(":memory:")
    store = DbApiGitHubResearchSchedulerCommandStore(cast(Any, connection))
    store.initialize_schema()
    return connection, store


def test_round_trip_reconstructs_same_typed_command() -> None:
    _connection, store = _store()
    command = _command()
    result = store.put_command(command)
    assert result.inserted is True
    assert result.idempotent_replay is False
    assert store.get_command(command.command_ref) == command
    state = store.get_state(command.command_ref)
    assert state is not None
    assert state.state == "pending"
    assert state.state_version == 1
    assert store.list_pending_command_refs() == (command.command_ref,)


def test_command_hydration_uses_three_bounded_selects() -> None:
    raw_connection, store = _store()
    command = _command()
    store.put_command(command)
    probe = _CountingConnection(raw_connection)
    store._connection = cast(Any, probe)

    assert store.get_command(command.command_ref) == command
    assert probe.select_count == 3

    raw_connection.close()


def test_typed_claim_hydrates_command_with_five_bounded_selects() -> None:
    raw_connection, store = _store()
    command = _command()
    store.put_command(command)
    probe = _CountingConnection(raw_connection)
    store._connection = cast(Any, probe)

    claim = store.claim_next_pending(
        scheduler_ref="scheduler:canonical",
        claimed_at="2026-07-19T07:00:00Z",
    )

    assert claim is not None
    assert claim.command == command
    assert claim.state.command_ref == command.command_ref
    assert probe.select_count == 5

    raw_connection.close()


def test_command_hydration_fails_closed_when_required_relation_is_missing() -> None:
    connection, store = _store()
    command = _command()
    store.put_command(command)
    connection.execute(
        "DELETE FROM scheduler_command_authorizations WHERE command_ref = ?",
        (command.command_ref,),
    )

    with pytest.raises(
        GitHubResearchSchedulerCommandSqlAuthorityError,
        match="missing authorization",
    ):
        store.get_command(command.command_ref)


def test_typed_command_codec_revalidates_the_complete_digest() -> None:
    command = _command()

    assert decode_github_research_scheduler_command(command.to_mapping()) == command

    tampered = command.to_mapping()
    tampered["priority"] = command.priority - 1
    with pytest.raises(ValueError, match="digest mismatch"):
        decode_github_research_scheduler_command(tampered)


@pytest.mark.asyncio
async def test_postgresql_cell_client_reads_typed_command_asynchronously() -> None:
    command = _command()

    class _SchedulerCellAccess:
        async def request_cell(
            self,
            destination,
            payload,
            *,
            timeout=5.0,
            metadata=None,
        ):
            self.destination = destination
            self.payload = payload
            self.metadata = metadata
            return {
                "ok": True,
                "kind": "postgresql.result",
                "schema": "missipy.postgresql.result-envelope.v1",
                "operation": "scheduler.command.get",
                "result": {"command": command.to_mapping()},
            }

    access = _SchedulerCellAccess()
    client = PostgreSqlCellClient(access)
    loaded = await client.get_command(command.command_ref)

    assert loaded == command
    assert access.destination == "component:love-postgresql-authority"
    assert access.payload["operation"] == "scheduler.command.get"
    assert access.payload["arguments"] == {
        "schema": "missipy.scheduler.command_get.v1",
        "command_ref": command.command_ref,
    }
    assert access.metadata["operation"] == "scheduler.command.get"


class _CountingCursor:
    def __init__(
        self,
        cursor: sqlite3.Cursor,
        connection: _CountingConnection,
    ) -> None:
        self._cursor = cursor
        self._connection = connection

    def execute(
        self,
        statement: str,
        parameters: Sequence[object] = (),
    ) -> sqlite3.Cursor:
        if statement.lstrip().upper().startswith(("SELECT", "WITH")):
            self._connection.select_count += 1
        return self._cursor.execute(statement, parameters)

    def fetchone(self) -> tuple[Any, ...] | None:
        return self._cursor.fetchone()

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self._cursor.fetchall()

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    def close(self) -> None:
        self._cursor.close()


class _CountingConnection:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.commits = 0
        self.select_count = 0

    def cursor(self) -> _CountingCursor:
        return _CountingCursor(self.connection.cursor(), self)

    def commit(self) -> None:
        self.commits += 1
        self.connection.commit()

    def rollback(self) -> None:
        self.connection.rollback()


def test_standalone_command_read_commits_while_claim_uses_one_transaction() -> None:
    raw_connection = sqlite3.connect(":memory:")
    connection = _CountingConnection(raw_connection)
    store = DbApiGitHubResearchSchedulerCommandStore(cast(Any, connection))
    store.initialize_schema()
    command = _command()
    store.put_command(command)

    commits_before_replay = connection.commits
    replay = store.put_command(command)
    assert replay.idempotent_replay is True
    assert connection.commits == commits_before_replay + 1

    commits_before_read = connection.commits
    assert store.get_command(command.command_ref) == command
    assert connection.commits == commits_before_read + 1

    commits_before_claim = connection.commits
    claimed = store.claim_next_pending(
        scheduler_ref="scheduler:canonical",
        claimed_at="2026-07-19T07:00:00Z",
    )
    assert claimed is not None
    assert claimed.command == command
    assert connection.commits == commits_before_claim + 1

    raw_connection.close()


def test_exact_replay_is_idempotent() -> None:
    _connection, store = _store()
    command = _command()
    store.put_command(command)
    replay = store.put_command(command)
    assert replay.inserted is False
    assert replay.idempotent_replay is True


def test_second_command_for_same_github_run_rolls_back() -> None:
    connection, store = _store()
    first = _command(max_steps=16)
    second = _command(max_steps=17)
    store.put_command(first)
    with pytest.raises(
        GitHubResearchSchedulerCommandSqlAuthorityError,
        match="SQL insertion failed",
    ):
        store.put_command(second)
    assert store.get_command(second.command_ref) is None
    count = connection.execute("SELECT COUNT(*) FROM scheduler_commands").fetchone()
    assert count == (1,)


def test_schema_contains_no_json_authority_column() -> None:
    connection, _store_instance = _store()
    rows = connection.execute(
        "SELECT name, sql FROM sqlite_master "
        "WHERE type = 'table' AND name LIKE 'scheduler_command%'"
    ).fetchall()
    assert rows
    ddl = "\n".join(str(row[1]).lower() for row in rows)
    assert "json" not in ddl
    assert "payload_json" not in ddl
    assert "metadata_json" not in ddl


def test_pending_order_uses_priority_then_issued_time() -> None:
    _connection, store = _store()
    command = _command()
    store.put_command(command)
    assert store.list_pending_command_refs(limit=1) == (command.command_ref,)


def test_claim_or_resume_returns_only_the_command_ref_with_bounded_reads() -> None:
    raw_connection, store = _store()
    command = _command()
    store.put_command(command)
    probe = _CountingConnection(raw_connection)
    store._connection = cast(Any, probe)

    claimed = store.claim_or_resume_active(
        scheduler_ref="scheduler:canonical",
        claimed_at="2026-07-19T07:00:00Z",
    )
    assert claimed == command.command_ref
    assert probe.select_count == 2
    assert probe.commits == 1
    first_state = store.get_state(command.command_ref)
    assert first_state is not None
    assert first_state.state == "claimed"

    probe.select_count = 0
    probe.commits = 0
    resumed = store.claim_or_resume_active(
        scheduler_ref="scheduler:canonical",
        claimed_at="2026-07-19T07:05:00Z",
    )
    assert resumed == command.command_ref
    assert probe.select_count == 1
    assert probe.commits == 1
    assert store.get_state(command.command_ref) == first_state
    assert store.list_pending_command_refs() == ()

    raw_connection.close()


@pytest.mark.parametrize(
    ("statement", "reader", "message"),
    [
        (
            "UPDATE scheduler_commands SET priority = ? WHERE command_ref = ?",
            "command",
            "valeur SQL entière invalide pour priority",
        ),
        (
            "UPDATE scheduler_command_github_correlations SET issue_number = ? WHERE command_ref = ?",
            "command",
            "valeur SQL entière invalide pour issue_number",
        ),
        (
            "UPDATE scheduler_command_research_payloads SET context_generation = ? WHERE command_ref = ?",
            "command",
            "valeur SQL entière invalide pour context_generation",
        ),
        (
            "UPDATE scheduler_command_execution_budgets SET max_scheduler_steps = ? WHERE command_ref = ?",
            "command",
            "valeur SQL entière invalide pour max_scheduler_steps",
        ),
        (
            "UPDATE scheduler_command_execution_budgets SET max_specialist_visits = ? WHERE command_ref = ?",
            "command",
            "valeur SQL entière invalide pour max_specialist_visits",
        ),
        (
            "UPDATE scheduler_command_execution_budgets SET max_wall_time_s = ? WHERE command_ref = ?",
            "command",
            "valeur SQL numérique invalide pour max_wall_time_s",
        ),
        (
            "UPDATE scheduler_command_route_requests SET ttl_seconds = ? WHERE command_ref = ?",
            "command",
            "valeur SQL entière invalide pour ttl_seconds",
        ),
        (
            "UPDATE scheduler_command_states SET state_version = ? WHERE command_ref = ?",
            "state",
            "valeur SQL entière invalide pour state_version",
        ),
    ],
)
def test_sql_reconstruction_rejects_malformed_numeric_values(
    statement: str,
    reader: str,
    message: str,
) -> None:
    connection, store = _store()
    command = _command()
    store.put_command(command)
    connection.execute(statement, ("not-a-number", command.command_ref))

    with pytest.raises(GitHubResearchSchedulerCommandSqlAuthorityError, match=message):
        if reader == "state":
            store.get_state(command.command_ref)
        else:
            store.get_command(command.command_ref)
