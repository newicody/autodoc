from __future__ import annotations

import asyncio
import hashlib
import json
import sqlite3

import pytest

from context.context_revision_sql_authority_0287 import (
    SQLiteContextRevisionAuthorityStore,
)
from context.love_postgresql_shared_adapter_port_0287 import (
    LOVE_POSTGRESQL_SHARED_ADAPTER_PORT_SCHEMA,
    LovePostgreSqlSharedAdapterPort,
)
from context.research_project_durable_snapshot_0287 import (
    ResearchProjectDurabilityError,
    ResearchProjectSnapshot,
    build_research_project_authority_store,
    build_research_project_snapshot,
    load_research_project_snapshot,
    load_research_project_snapshot_cellular,
    persist_research_project_snapshot,
    persist_research_project_snapshot_cellular,
    research_project_snapshot_from_mapping,
)


def _snapshot(**overrides: object) -> ResearchProjectSnapshot:
    values: dict[str, object] = {
        "repository": "newicody/projects",
        "root_issue_ref": "github-frame:newicody/projects/issues/59",
        "project_id": "PVT_kwHOA3ouXM4Ba3Ar",
        "cycle_ref": "github-project-v2-cycle:0123456789abcdef",
        "cycle_ordinal": 1,
        "initial_artifact_ref": (
            "git-artifact:newicody/projects:"
            "autodoc/exchanges/issues/59/cycles/1/copilot-initial.json"
        ),
        "initial_artifact_digest": "a" * 64,
        "copilot_artifact_ref": (
            "git-artifact:newicody/projects:"
            "autodoc/exchanges/issues/59/cycles/1/copilot-server-plan.json"
        ),
        "copilot_response_digest": "b" * 64,
        "source_revision": "git-commit:" + "c" * 40,
        "created_at": "2026-12-12T12:00:00Z",
        "approval_state": "proposed",
        "proposal": {
            "objective": "Compare parallel open-source solvers",
            "solver_portfolio": ["solver:a", "solver:b"],
        },
    }
    values.update(overrides)
    return ResearchProjectSnapshot(**values)  # type: ignore[arg-type]


def test_project_snapshot_builds_advisory_context_revision() -> None:
    project_object, revision = build_research_project_snapshot(_snapshot())

    assert project_object.object_kind == "research_project_snapshot"
    assert project_object.object_ref.startswith("research-project-snapshot:")
    assert project_object.byte_count == len(project_object.body.encode("utf-8"))
    assert revision.context_ref == project_object.metadata["project_ref"]
    assert revision.context_ref.startswith("research-project:")
    assert revision.validation_status == "proposed"
    assert revision.metadata["execution_authorized"] is False
    assert revision.evidence_refs == (
        (
            "git-artifact:newicody/projects:"
            "autodoc/exchanges/issues/59/cycles/1/copilot-initial.json"
        ),
        (
            "git-artifact:newicody/projects:"
            "autodoc/exchanges/issues/59/cycles/1/copilot-server-plan.json"
        ),
    )


def test_project_snapshot_persists_and_replays_on_existing_sql_authority() -> None:
    store = SQLiteContextRevisionAuthorityStore()
    store.initialize_schema()
    try:
        snapshot = _snapshot()
        first = persist_research_project_snapshot(
            snapshot,
            authority_store=store,
        )
        replay = persist_research_project_snapshot(
            snapshot,
            authority_store=store,
        )

        assert first.object_inserted is True
        assert first.revision_inserted is True
        assert replay.object_inserted is False
        assert replay.revision_inserted is False
        assert replay.idempotent_replay is True
        assert replay.project_ref == first.project_ref
        assert replay.revision_ref == first.revision_ref
        loaded = load_research_project_snapshot(
            first.snapshot_ref,
            authority_store=store,
        )
        assert loaded == snapshot
    finally:
        store.close()


def test_approved_cycle_revision_links_to_previous_revision() -> None:
    proposed_object, proposed_revision = build_research_project_snapshot(
        _snapshot()
    )
    del proposed_object
    approved = _snapshot(
        approval_state="approved",
        approval_ref="approval:operator-2026-12-12-1",
        approval_actor_ref="actor:operator",
        parent_revision_ref=proposed_revision.revision_ref,
        created_at="2026-12-12T12:05:00Z",
    )
    approved_object, approved_revision = build_research_project_snapshot(
        approved
    )

    assert approved_revision.context_ref == proposed_revision.context_ref
    assert approved_revision.memberships[0].object_ref == approved_object.object_ref
    assert approved_revision.parent_revision_refs == (
        proposed_revision.revision_ref,
    )
    assert approved_revision.validation_status == "accepted"
    assert approved_object.object_ref != proposed_revision.context_ref
    assert approved_revision.metadata["execution_authorized"] is False


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("initial_artifact_digest", "not-a-digest"),
        ("copilot_response_digest", "A" * 64),
        ("created_at", "2026-12-12T12:00:00"),
        ("created_at", "2026-12-12T12:00:00+01:00"),
        ("approval_state", "executing"),
        ("approval_state", "approved"),
        ("root_issue_ref", "github-frame:newicody/autodoc/issues/59"),
        (
            "initial_artifact_ref",
            ("git-artifact:newicody/projects:autodoc/exchanges/issues/59/"
             "cycles/2/copilot-initial.json"),
        ),
        ("source_revision", "commit:abc"),
        ("cycle_ref", "github-project-v2-cycle:invalid"),
    ],
)
def test_project_snapshot_rejects_invalid_provenance(
    field: str,
    value: str,
) -> None:
    with pytest.raises(ResearchProjectDurabilityError):
        _snapshot(**{field: value})


def test_shared_sql_adapter_uses_the_owned_connection_and_paramstyle() -> None:
    connection = sqlite3.connect(":memory:")
    port = LovePostgreSqlSharedAdapterPort(
        schema=LOVE_POSTGRESQL_SHARED_ADAPTER_PORT_SCHEMA,
        sql_authority_ref="sql-authority:test",
        paramstyle="qmark",
        _connection=connection,
    )
    try:
        store = build_research_project_authority_store(port)
        receipt = persist_research_project_snapshot(
            _snapshot(),
            authority_store=store,
        )

        assert receipt.object_inserted is True
        assert receipt.revision_inserted is True
        assert store.get_object(receipt.snapshot_ref) is not None
        assert store.get_revision(receipt.revision_ref) is not None
    finally:
        connection.close()


def test_snapshot_freezes_nested_proposal_values() -> None:
    steps = ["compare solver A", "compare solver B"]
    proposal = {"steps": steps, "details": {"parallel": True}}
    snapshot = _snapshot(proposal=proposal)

    steps.append("mutated after validation")
    proposal["details"]["parallel"] = False

    project_object, _ = build_research_project_snapshot(snapshot)
    assert '"compare solver A"' in project_object.body
    assert '"compare solver B"' in project_object.body
    assert "mutated after validation" not in project_object.body
    assert '"parallel":true' in project_object.body


def test_project_identity_is_stable_across_cycle_snapshots() -> None:
    first_object, first_revision = build_research_project_snapshot(_snapshot())
    second_object, second_revision = build_research_project_snapshot(
        _snapshot(
            cycle_ordinal=2,
            cycle_ref="github-project-v2-cycle:fedcba9876543210",
            initial_artifact_ref=(
                "git-artifact:newicody/projects:"
                "autodoc/exchanges/issues/59/cycles/2/copilot-initial.json"
            ),
            copilot_artifact_ref=(
                "git-artifact:newicody/projects:"
                "autodoc/exchanges/issues/59/cycles/2/copilot-server-plan.json"
            ),
            created_at="2026-12-12T13:00:00Z",
        )
    )

    assert first_revision.context_ref == second_revision.context_ref
    assert first_object.object_ref != second_object.object_ref



def test_project_identity_is_independent_of_optional_control_board() -> None:
    without_board = _snapshot(project_id=None, cycle_ref=None)
    with_first_board = _snapshot(project_id="PVT_first", cycle_ref=None)
    with_second_board = _snapshot(project_id="PVT_second", cycle_ref=None)

    _, first_revision = build_research_project_snapshot(without_board)
    _, second_revision = build_research_project_snapshot(with_first_board)
    _, third_revision = build_research_project_snapshot(with_second_board)

    assert first_revision.context_ref == second_revision.context_ref
    assert second_revision.context_ref == third_revision.context_ref
    assert first_revision.context_ref == (
        "research-project:"
        + hashlib.sha256(
            chr(0).join(
                (
                    "newicody/projects",
                    "github-frame:newicody/projects/issues/59",
                )
            ).encode("utf-8")
        ).hexdigest()
    )


def test_issue_first_snapshot_round_trips_without_project_v2() -> None:
    snapshot = _snapshot(project_id=None, cycle_ref=None)
    project_object, revision = build_research_project_snapshot(snapshot)
    payload = json.loads(project_object.body)

    assert payload["schema"].endswith(".v3")
    assert payload["project_id"] is None
    assert payload["cycle_ref"] is None
    assert revision.context_ref.startswith("research-project:")
    assert research_project_snapshot_from_mapping(payload) == snapshot


def test_snapshot_tracks_root_source_and_result_issues_separately() -> None:
    snapshot = _snapshot(
        root_issue_ref="github-frame:newicody/projects/issues/41",
        source_issue_ref="github-frame:newicody/projects/issues/42",
        result_issue_ref="github-frame:newicody/projects/issues/108",
        initial_artifact_ref=(
            "git-artifact:newicody/projects:"
            "autodoc/exchanges/issues/42/cycles/1/copilot-initial.json"
        ),
        copilot_artifact_ref=(
            "git-artifact:newicody/projects:"
            "autodoc/exchanges/issues/42/cycles/1/copilot-server-plan.json"
        ),
    )
    project_object, _ = build_research_project_snapshot(snapshot)
    payload = json.loads(project_object.body)

    assert payload["root_issue_ref"].endswith("/41")
    assert payload["source_issue_ref"].endswith("/42")
    assert payload["result_issue_ref"].endswith("/108")
    assert "/issues/42/cycles/1/copilot-initial.json" in snapshot.initial_artifact_ref


def test_previous_v2_snapshot_rehydrates_with_root_issue_defaults() -> None:
    project_object, _ = build_research_project_snapshot(_snapshot())
    payload = json.loads(project_object.body)
    payload["schema"] = "missipy.research.project_snapshot_content.v2"
    payload["project_schema"] = "missipy.research.project_snapshot.v2"
    payload.pop("source_issue_ref")
    payload.pop("result_issue_ref")

    restored = research_project_snapshot_from_mapping(payload)

    assert restored.source_issue_ref == restored.root_issue_ref
    assert restored.result_issue_ref == restored.root_issue_ref


def test_snapshot_rehydration_rejects_execution_authority_claims() -> None:
    project_object, _ = build_research_project_snapshot(_snapshot())
    payload = json.loads(project_object.body)
    payload["execution_authorized"] = True

    with pytest.raises(
        ResearchProjectDurabilityError,
        match="cannot claim execution",
    ):
        research_project_snapshot_from_mapping(payload)


class _FakePostgreSqlCellClient:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}
        self.operations: list[str] = []

    async def execute(
        self,
        operation: str,
        arguments: dict[str, object],
    ) -> dict[str, object]:
        self.operations.append(operation)
        if operation == "context.object.get":
            return {"object": self.objects.get(str(arguments["object_ref"]))}
        if operation == "context.revision.get":
            return {"revision": self.revisions.get(str(arguments["revision_ref"]))}
        if operation == "context.object.put":
            object_ref = str(arguments["object_ref"])
            existing = self.objects.get(object_ref)
            if existing is not None and existing != arguments:
                raise ValueError("immutable object collision")
            inserted = existing is None
            self.objects[object_ref] = dict(arguments)
            return {
                "entity_ref": object_ref,
                "inserted": inserted,
                "idempotent_replay": not inserted,
            }
        if operation == "context.revision.put":
            revision_ref = str(arguments["revision_ref"])
            for parent_ref in arguments["parent_revision_refs"]:
                if parent_ref not in self.revisions:
                    raise ValueError("missing parent revision")
            for membership in arguments["memberships"]:
                if membership["object_ref"] not in self.objects:
                    raise ValueError("missing revision member")
            existing = self.revisions.get(revision_ref)
            if existing is not None and existing != arguments:
                raise ValueError("immutable revision collision")
            inserted = existing is None
            self.revisions[revision_ref] = dict(arguments)
            return {
                "entity_ref": revision_ref,
                "inserted": inserted,
                "idempotent_replay": not inserted,
            }
        raise AssertionError(f"unexpected PostgreSQL operation: {operation}")


def test_project_snapshot_persists_and_replays_through_cellular_client() -> None:
    client = _FakePostgreSqlCellClient()
    snapshot = _snapshot()

    first = asyncio.run(
        persist_research_project_snapshot_cellular(
            snapshot,
            postgresql_client=client,
        )
    )
    replay = asyncio.run(
        persist_research_project_snapshot_cellular(
            snapshot,
            postgresql_client=client,
        )
    )

    assert first.object_inserted is True
    assert first.revision_inserted is True
    assert replay.object_inserted is False
    assert replay.revision_inserted is False
    assert replay.idempotent_replay is True
    assert first.snapshot_ref in client.objects
    assert first.revision_ref in client.revisions
    assert client.operations.index("context.object.put") < client.operations.index(
        "context.revision.put"
    )


def test_project_snapshot_loads_through_cellular_client() -> None:
    client = _FakePostgreSqlCellClient()
    snapshot = _snapshot()
    receipt = asyncio.run(
        persist_research_project_snapshot_cellular(
            snapshot,
            postgresql_client=client,
        )
    )

    loaded = asyncio.run(
        load_research_project_snapshot_cellular(
            receipt.snapshot_ref,
            postgresql_client=client,
        )
    )

    assert loaded == snapshot


def test_project_snapshot_cellular_persistence_rejects_immutable_collision() -> None:
    client = _FakePostgreSqlCellClient()
    project_object, _ = build_research_project_snapshot(_snapshot())
    client.objects[project_object.object_ref] = {
        **project_object.to_mapping(),
        "title": "conflicting immutable title",
    }

    with pytest.raises(
        ResearchProjectDurabilityError,
        match="immutable project snapshot object collision",
    ):
        asyncio.run(
            persist_research_project_snapshot_cellular(
                _snapshot(),
                postgresql_client=client,
            )
        )

    assert "context.object.put" not in client.operations
    assert "context.revision.put" not in client.operations
