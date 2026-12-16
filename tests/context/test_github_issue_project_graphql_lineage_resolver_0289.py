from __future__ import annotations

import pytest

from context.git_exchange_artifact_watcher import GitExchangeServerPlanArtifactContext
from context.github_issue_project_graphql_lineage_resolver_0289 import (
    ISSUE_PARENT_QUERY,
    GitHubIssueGraphQLLineageError,
    GitHubIssueProjectGraphQLLineageResolver,
)
from contracts.git_artifact_exchange import build_git_exchange_artifact


def _context(*, cycle_ordinal: int = 1) -> GitExchangeServerPlanArtifactContext:
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=cycle_ordinal,
        role="copilot_initial",
        payload={"objective": "Resolve Issue ancestry"},
        created_at="2026-12-01T10:00:00Z",
    ).to_mapping()
    payload = {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": 108,
        "server_issue_url": "https://github.com/newicody/projects/issues/108",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 42,
        "cycle_ordinal": cycle_ordinal,
        "initial_artifact_digest": initial["payload_digest"],
        "research_proposal": {
            "objective": "Resolve Issue ancestry",
            "expected_result": "One verified root",
            "resource_requirements": [],
            "candidate_components": [],
            "data_sources": ["GitHub Issue parent relation"],
            "methods": ["walk parent links"],
            "proposed_steps": ["resolve source", "resolve result"],
            "success_criteria": ["same root"],
        },
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    artifact = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=cycle_ordinal,
        role="copilot_server_plan",
        payload=payload,
        created_at="2026-12-01T10:05:00Z",
        predecessor_ref=initial["artifact_ref"],
        predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    return GitExchangeServerPlanArtifactContext(
        artifact=artifact,
        initial_artifact=initial,
        source_revision="git-commit:" + "a" * 40,
    )


def _response(number: int, parent: int | None):
    return {
        "data": {
            "repository": {
                "nameWithOwner": "newicody/projects",
                "issue": {
                    "number": number,
                    "repository": {"nameWithOwner": "newicody/projects"},
                    "parent": (
                        None
                        if parent is None
                        else {
                            "number": parent,
                            "repository": {"nameWithOwner": "newicody/projects"},
                        }
                    ),
                },
            }
        }
    }


def test_resolves_root_from_source_and_result_parent_chains():
    parents = {42: 41, 108: 42, 41: None}
    calls = []

    def graphql(query, variables):
        calls.append((query, variables))
        return _response(variables["number"], parents[variables["number"]])

    resolver = GitHubIssueProjectGraphQLLineageResolver(
        repository="newicody/projects",
        graphql_query=graphql,
    )
    lineage = resolver(_context())

    assert lineage.root_issue_ref == "github-frame:newicody/projects/issues/41"
    assert lineage.source_issue_ref == "github-frame:newicody/projects/issues/42"
    assert lineage.result_issue_ref == "github-frame:newicody/projects/issues/108"
    assert set(lineage.verified_issue_refs) == {
        "github-frame:newicody/projects/issues/41",
        "github-frame:newicody/projects/issues/42",
        "github-frame:newicody/projects/issues/108",
    }
    assert len(calls) == 5
    assert all(query == ISSUE_PARENT_QUERY for query, _ in calls)


def test_rejects_source_and_result_with_different_roots():
    parents = {42: 41, 108: 99, 41: None, 99: None}

    def graphql(_query, variables):
        return _response(variables["number"], parents[variables["number"]])

    resolver = GitHubIssueProjectGraphQLLineageResolver(
        repository="newicody/projects",
        graphql_query=graphql,
    )
    with pytest.raises(GitHubIssueGraphQLLineageError, match="same root"):
        resolver(_context())


def test_rejects_result_issue_that_is_only_a_sibling_of_source():
    parents = {42: 41, 108: 41, 41: None}

    def graphql(_query, variables):
        return _response(variables["number"], parents[variables["number"]])

    resolver = GitHubIssueProjectGraphQLLineageResolver(
        repository="newicody/projects",
        graphql_query=graphql,
    )
    with pytest.raises(GitHubIssueGraphQLLineageError, match="descendant"):
        resolver(_context())


def test_rejects_parent_cycle_and_depth_exhaustion():
    parents = {42: 42, 108: None}

    def graphql(_query, variables):
        return _response(variables["number"], parents[variables["number"]])

    resolver = GitHubIssueProjectGraphQLLineageResolver(
        repository="newicody/projects",
        graphql_query=graphql,
    )
    with pytest.raises(GitHubIssueGraphQLLineageError, match="cycle"):
        resolver(_context())


def test_later_cycle_requires_and_resolves_previous_durable_revision():
    parents = {42: 41, 108: 42, 41: None}
    lookups = []

    def graphql(_query, variables):
        return _response(variables["number"], parents[variables["number"]])

    def parent_revision(project_reference, ordinal):
        lookups.append((project_reference, ordinal))
        return "context-revision:" + "f" * 64

    resolver = GitHubIssueProjectGraphQLLineageResolver(
        repository="newicody/projects",
        graphql_query=graphql,
        parent_revision_lookup=parent_revision,
    )
    lineage = resolver(_context(cycle_ordinal=2))

    assert lineage.parent_revision_ref == "context-revision:" + "f" * 64
    assert lookups == [(lineage.project_ref, 1)]


def test_rejects_incomplete_or_cross_repository_graphql_payload():
    def graphql(_query, _variables):
        return {
            "data": {
                "repository": {
                    "nameWithOwner": "newicody/projects",
                    "issue": {
                        "number": 42,
                        "repository": {"nameWithOwner": "newicody/projects"},
                        "parent": {
                            "number": 41,
                            "repository": {"nameWithOwner": "someone/else"},
                        },
                    },
                }
            }
        }

    resolver = GitHubIssueProjectGraphQLLineageResolver(
        repository="newicody/projects",
        graphql_query=graphql,
    )
    with pytest.raises(GitHubIssueGraphQLLineageError, match="another repository"):
        resolver(_context())



def test_resolve_issue_root_exposes_verified_parent_chain_for_webhook_intake():
    parents = {59: 58, 58: 57, 57: None}

    def graphql(_query, variables):
        return _response(variables["number"], parents[variables["number"]])

    resolver = GitHubIssueProjectGraphQLLineageResolver(
        repository="newicody/projects",
        graphql_query=graphql,
    )

    root, chain = resolver.resolve_issue_root(59)

    assert root == 57
    assert chain == (59, 58, 57)
