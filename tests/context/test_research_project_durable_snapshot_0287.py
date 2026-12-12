from __future__ import annotations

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
    persist_research_project_snapshot,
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
            "git-artifact:newicody/projects:autodoc/exchanges/issues/59/"
            "cycles/2/copilot-initial.json",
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


def test_snapshot_rehydration_rejects_execution_authority_claims() -> None:
    project_object, _ = build_research_project_snapshot(_snapshot())
    payload = __import__("json").loads(project_object.body)
    payload["execution_authorized"] = True

    from context.research_project_durable_snapshot_0287 import (
        research_project_snapshot_from_mapping,
    )

    with pytest.raises(
        ResearchProjectDurabilityError,
        match="cannot claim execution",
    ):
        research_project_snapshot_from_mapping(payload)
