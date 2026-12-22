from __future__ import annotations

import pytest

from contracts.git_artifact_exchange import (
    GitArtifactExchangeError,
    artifact_path,
    build_git_exchange_artifact,
    classify_existing_path,
    validate_git_exchange_artifact,
    validate_git_exchange_chain,
)

REPOSITORY = "newicody/projects"
CREATED_AT = "2026-11-28T17:00:00Z"


def _chain():
    initial = build_git_exchange_artifact(
        repository=REPOSITORY,
        issue_number=42,
        cycle_ordinal=1,
        role="copilot_initial",
        payload={"objective": "Analyse", "representations": ["table", "curve"]},
        created_at=CREATED_AT,
    )
    initial_map = initial.to_mapping()
    response = build_git_exchange_artifact(
        repository=REPOSITORY,
        issue_number=42,
        cycle_ordinal=1,
        role="server_response",
        payload={"coherence": "partial", "supported": ["table", "curve"]},
        created_at=CREATED_AT,
        predecessor_ref=initial.artifact_ref,
        predecessor_digest=initial.payload_digest,
    )
    response_map = response.to_mapping()
    refined = build_git_exchange_artifact(
        repository=REPOSITORY,
        issue_number=42,
        cycle_ordinal=1,
        role="copilot_refined",
        payload={"objective": "Analyse les données disponibles", "criteria": ["sources"]},
        created_at=CREATED_AT,
        predecessor_ref=response.artifact_ref,
        predecessor_digest=response.payload_digest,
    )
    return initial_map, response_map, refined.to_mapping()


def test_paths_are_deterministic_and_scoped_to_issue_and_cycle():
    assert artifact_path(42, 1, "copilot_initial") == (
        "autodoc/exchanges/issues/42/cycles/1/copilot-initial.json"
    )
    assert artifact_path(42, 2, "server_response") != artifact_path(
        42, 1, "server_response"
    )


def test_valid_git_push_exchange_has_exact_three_artifacts():
    chain = _chain()
    result = validate_git_exchange_chain(chain)
    assert result["valid"] is True
    assert result["transport"] == "git_commit_push"
    assert result["exchange_count"] == 1
    assert result["recursive_clarification_allowed"] is False
    assert result["execution_authorized"] is False


def test_exchange_rejects_broken_predecessor_digest():
    initial, response, refined = _chain()
    response["predecessor_digest"] = "0" * 64
    with pytest.raises(GitArtifactExchangeError, match="does not bind"):
        validate_git_exchange_chain((initial, response, refined))


def test_exchange_rejects_wrong_repository_cycle_or_order():
    initial, response, refined = _chain()
    refined["repository"] = "attacker/other"
    with pytest.raises(GitArtifactExchangeError, match="artifact_ref mismatch|share one"):
        validate_git_exchange_chain((initial, response, refined))

    # Use a clean chain for the independent order-validation assertion.
    initial, response, refined = _chain()
    with pytest.raises(GitArtifactExchangeError, match="order"):
        validate_git_exchange_chain((response, initial, refined))


def test_artifact_payload_digest_is_verified():
    initial, _, _ = _chain()
    initial["payload"]["objective"] = "tampered"
    with pytest.raises(GitArtifactExchangeError, match="payload_digest"):
        validate_git_exchange_artifact(initial)


def test_same_path_is_replay_or_collision_never_overwrite():
    initial, _, _ = _chain()
    assert classify_existing_path(None, initial) == "create"
    assert classify_existing_path(initial, initial) == "replay"
    changed = dict(initial)
    changed["payload"] = {"objective": "different"}
    changed["payload_digest"] = "1" * 64
    with pytest.raises(GitArtifactExchangeError, match="payload_digest"):
        classify_existing_path(initial, changed)


def test_actions_artifacts_and_direct_calls_are_not_the_transport():
    initial, _, _ = _chain()
    assert initial["transport"] == "git_commit_push"
    assert initial["github_actions_artifact_is_transport"] is False
    assert initial["direct_copilot_server_call"] is False


def test_invalid_role_and_issue_path_are_rejected():
    with pytest.raises(GitArtifactExchangeError):
        artifact_path(0, 1, "copilot_initial")
    with pytest.raises(GitArtifactExchangeError):
        artifact_path(42, 1, "../server-response")



def test_copilot_server_plan_binds_project_result_issue_and_initial_digest():
    initial = build_git_exchange_artifact(
        repository=REPOSITORY,
        issue_number=42,
        cycle_ordinal=3,
        role="copilot_initial",
        payload={"objective": "Prepare research", "expected_result": "Research plan", "resource_requirements": [], "candidate_components": [], "data_sources": ["server Issue"], "methods": ["review"], "proposed_steps": ["inspect sources"], "success_criteria": ["traceable evidence"]},
        created_at=CREATED_AT,
    ).to_mapping()
    payload = {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": 108,
        "server_issue_url": "https://github.com/newicody/projects/issues/108",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 42,
        "cycle_ordinal": 3,
        "initial_artifact_digest": initial["payload_digest"],
        "research_proposal": {"objective": "Prepare research", "expected_result": "Evidence report", "resource_requirements": [], "candidate_components": [], "data_sources": ["repository"], "methods": ["review"], "proposed_steps": ["inspect sources"], "success_criteria": ["traceable evidence"]},
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    plan = build_git_exchange_artifact(
        repository=REPOSITORY,
        issue_number=42,
        cycle_ordinal=3,
        role="copilot_server_plan",
        payload=payload,
        created_at=CREATED_AT,
        predecessor_ref=initial["artifact_ref"],
        predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    assert plan["artifact_path"].endswith("copilot-server-plan.json")
    assert validate_git_exchange_artifact(plan)["role"] == "copilot_server_plan"


def test_copilot_server_plan_rejects_mismatched_issue_or_digest():
    initial = build_git_exchange_artifact(
        repository=REPOSITORY,
        issue_number=42,
        cycle_ordinal=3,
        role="copilot_initial",
        payload={"objective": "Prepare research", "expected_result": "Research plan", "resource_requirements": [], "candidate_components": [], "data_sources": ["server Issue"], "methods": ["review"], "proposed_steps": ["inspect sources"], "success_criteria": ["traceable evidence"]},
        created_at=CREATED_AT,
    ).to_mapping()
    payload = {
        "server_issue_number": 108,
        "server_issue_url": "https://github.com/newicody/projects/issues/108",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 42,
        "cycle_ordinal": 3,
        "initial_artifact_digest": "0" * 64,
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    plan = build_git_exchange_artifact(
        repository=REPOSITORY,
        issue_number=42,
        cycle_ordinal=3,
        role="copilot_server_plan",
        payload=payload,
        created_at=CREATED_AT,
        predecessor_ref=initial["artifact_ref"],
        predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    with pytest.raises(GitArtifactExchangeError, match="initial artifact digest"):
        validate_git_exchange_artifact(plan)


ROOT_REF = "github-frame:newicody/projects/issues/42"
SOURCE_REF = "github-frame:newicody/projects/issues/45"
RESULT_REF = "github-frame:newicody/projects/issues/108"


def _lineage_proof():
    return {
        "schema": "missipy.github.issue_lineage_proof.v1",
        "verified_at": CREATED_AT,
        "source_ancestry": [
            {
                "parent_issue_ref": ROOT_REF,
                "child_issue_ref": SOURCE_REF,
                "verification_endpoint": "/repos/newicody/projects/issues/45/parent",
                "observed_at": CREATED_AT,
            }
        ],
        "result_parent": {
            "parent_issue_ref": ROOT_REF,
            "child_issue_ref": RESULT_REF,
            "verification_endpoint": "/repos/newicody/projects/issues/108/parent",
            "observed_at": CREATED_AT,
        },
    }


def _build_v2():
    from contracts.git_artifact_exchange import build_git_exchange_artifact_v2

    return build_git_exchange_artifact_v2(
        repository=REPOSITORY,
        root_issue_ref=ROOT_REF,
        source_issue_ref=SOURCE_REF,
        result_issue_ref=RESULT_REF,
        cycle_ordinal=2,
        role="server_context",
        payload={"context": "verified server state"},
        created_at=CREATED_AT,
        lineage_proof=_lineage_proof(),
    ).to_mapping()


def test_v2_artifact_uses_root_scoped_path_and_explicit_issue_identity():
    from contracts.git_artifact_exchange import (
        artifact_path_v2,
        validate_git_exchange_artifact_v2,
    )

    artifact = _build_v2()
    assert artifact_path_v2(42, 2, 45, "server_context") == (
        "autodoc/exchanges/issues/42/cycles/2/sources/45/server-context.json"
    )
    assert artifact["root_issue_ref"] == ROOT_REF
    assert artifact["source_issue_ref"] == SOURCE_REF
    assert artifact["result_issue_ref"] == RESULT_REF
    assert "issue_number" not in artifact
    assert validate_git_exchange_artifact_v2(artifact)["role"] == "server_context"


def test_v2_pipeline_roles_bind_each_predecessor_and_reject_v1_roles():
    from contracts.git_artifact_exchange import (
        GitArtifactExchangeError,
        artifact_path_v2,
        build_git_exchange_artifact_v2,
        validate_git_exchange_artifact_v2,
    )

    previous = _build_v2()
    previous_path = artifact_path_v2(42, 2, 45, "server_context")
    previous_ref = f"git-artifact:{REPOSITORY}:{previous_path}"
    orientation = build_git_exchange_artifact_v2(
        repository=REPOSITORY,
        root_issue_ref=ROOT_REF,
        source_issue_ref=SOURCE_REF,
        result_issue_ref=RESULT_REF,
        cycle_ordinal=2,
        role="copilot_orientation",
        payload={"orientation": "solution framing"},
        created_at=CREATED_AT,
        lineage_proof=_lineage_proof(),
        predecessor_ref=previous_ref,
        predecessor_digest=previous["payload_digest"],
    ).to_mapping()
    assert validate_git_exchange_artifact_v2(orientation)["producer"] == "copilot"
    with pytest.raises(GitArtifactExchangeError, match="unsupported"):
        artifact_path_v2(42, 2, 45, "copilot_initial")


def test_v2_rejects_noncanonical_issue_refs_and_incomplete_lineage():
    from contracts.git_artifact_exchange import (
        GitArtifactExchangeError,
        build_git_exchange_artifact_v2,
        validate_git_exchange_artifact_v2,
    )

    with pytest.raises(GitArtifactExchangeError, match="canonical Issue ref"):
        build_git_exchange_artifact_v2(
            repository=REPOSITORY,
            root_issue_ref="https://github.com/newicody/projects/issues/42",
            source_issue_ref=SOURCE_REF,
            result_issue_ref=RESULT_REF,
            cycle_ordinal=2,
            role="server_context",
            payload={},
            created_at=CREATED_AT,
            lineage_proof=_lineage_proof(),
        )
    artifact = _build_v2()
    artifact["lineage_proof"]["source_ancestry"] = []
    with pytest.raises(GitArtifactExchangeError, match="does not terminate"):
        validate_git_exchange_artifact_v2(artifact)


def test_v2_requires_result_to_be_direct_child_of_root_and_utc_proof():
    from contracts.git_artifact_exchange import (
        GitArtifactExchangeError,
        validate_git_exchange_artifact_v2,
    )

    artifact = _build_v2()
    artifact["lineage_proof"]["result_parent"]["parent_issue_ref"] = SOURCE_REF
    with pytest.raises(GitArtifactExchangeError, match="direct child of root"):
        validate_git_exchange_artifact_v2(artifact)
    artifact = _build_v2()
    artifact["lineage_proof"]["verified_at"] = "2026-11-28T18:00:00+01:00"
    with pytest.raises(GitArtifactExchangeError, match="must be UTC"):
        validate_git_exchange_artifact_v2(artifact)


def test_v2_root_source_same_issue_has_empty_ancestry_and_no_result():
    from contracts.git_artifact_exchange import (
        build_git_exchange_artifact_v2,
        validate_git_exchange_artifact_v2,
    )

    proof = {
        "schema": "missipy.github.issue_lineage_proof.v1",
        "verified_at": CREATED_AT,
        "source_ancestry": [],
        "result_parent": None,
    }
    artifact = build_git_exchange_artifact_v2(
        repository=REPOSITORY,
        root_issue_ref=ROOT_REF,
        source_issue_ref=ROOT_REF,
        result_issue_ref=None,
        cycle_ordinal=1,
        role="server_context",
        payload={"context": "root issue"},
        created_at=CREATED_AT,
        lineage_proof=proof,
    ).to_mapping()
    assert validate_git_exchange_artifact_v2(artifact)["result_issue_ref"] is None



def test_v2_validates_full_pipeline_and_exact_predecessor_digests():
    from contracts.git_artifact_exchange import (
        build_git_exchange_artifact_v2,
        validate_git_exchange_chain_v2,
    )

    roles = (
        "server_context",
        "copilot_orientation",
        "copilot_detailed_plan",
        "server_adjudication",
    )
    chain = []
    previous = None
    for role in roles:
        kwargs = {}
        if previous is not None:
            kwargs = {
                "predecessor_ref": previous["artifact_ref"],
                "predecessor_digest": previous["payload_digest"],
            }
        current = build_git_exchange_artifact_v2(
            repository=REPOSITORY,
            root_issue_ref=ROOT_REF,
            source_issue_ref=SOURCE_REF,
            result_issue_ref=RESULT_REF,
            cycle_ordinal=2,
            role=role,
            payload={"role": role},
            created_at=CREATED_AT,
            lineage_proof=_lineage_proof(),
            **kwargs,
        ).to_mapping()
        chain.append(current)
        previous = current
    assert validate_git_exchange_chain_v2(chain)["valid"] is True
    chain[-1]["predecessor_digest"] = "0" * 64
    with pytest.raises(GitArtifactExchangeError, match="exact predecessor"):
        validate_git_exchange_chain_v2(chain)


def test_v2_rejects_non_boolean_transport_flags_and_non_mapping_proof():
    from contracts.git_artifact_exchange import (
        GitArtifactExchangeError,
        build_git_exchange_artifact_v2,
        validate_git_exchange_artifact_v2,
    )

    artifact = _build_v2()
    artifact["append_only"] = 1
    with pytest.raises(GitArtifactExchangeError, match="append_only"):
        validate_git_exchange_artifact_v2(artifact)
    with pytest.raises(GitArtifactExchangeError, match="lineage_proof must be an object"):
        build_git_exchange_artifact_v2(
            repository=REPOSITORY,
            root_issue_ref=ROOT_REF,
            source_issue_ref=SOURCE_REF,
            result_issue_ref=RESULT_REF,
            cycle_ordinal=2,
            role="server_context",
            payload={},
            created_at=CREATED_AT,
            lineage_proof=[],
        )
