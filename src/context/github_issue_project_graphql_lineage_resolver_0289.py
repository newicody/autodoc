"""Read-only GraphQL resolution of parent-linked GitHub Issue projects."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Protocol

from context.git_exchange_artifact_watcher import GitExchangeServerPlanArtifactContext
from context.github_issue_project_lineage_0288 import (
    GitHubIssueProjectLineage,
    ProjectV2ControlBinding,
    issue_ref,
    project_ref,
)
from contracts.git_artifact_exchange import validate_git_exchange_artifact

ISSUE_PARENT_QUERY = """
query MissiPyIssueParent($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    nameWithOwner
    issue(number: $number) {
      number
      repository { nameWithOwner }
      parent {
        number
        repository { nameWithOwner }
      }
    }
  }
}
""".strip()


class GitHubIssueGraphQLLineageError(ValueError):
    """Raised when GitHub cannot prove a complete Issue parent chain."""


class GitHubGraphQLQuery(Protocol):
    def __call__(
        self,
        query: str,
        variables: Mapping[str, object],
    ) -> Mapping[str, Any]: ...


ParentRevisionLookup = Callable[[str, int], str]
ControlBoardLookup = Callable[[str, int], ProjectV2ControlBinding | None]


class GitHubIssueProjectGraphQLLineageResolver:
    """Resolve source/result Issues to one root using GitHub parent relations.

    The injected GraphQL callable is the only network boundary. Each Issue is
    fetched one level at a time so parent traversal has no arbitrary GraphQL
    nesting depth. Missing Issues, cross-repository parents, cycles and depth
    exhaustion fail closed.
    """

    def __init__(
        self,
        *,
        repository: str,
        graphql_query: GitHubGraphQLQuery,
        parent_revision_lookup: ParentRevisionLookup | None = None,
        control_board_lookup: ControlBoardLookup | None = None,
        max_parent_depth: int = 64,
    ) -> None:
        if not isinstance(repository, str) or "/" not in repository:
            raise ValueError("repository must use owner/name form")
        if not callable(graphql_query):
            raise TypeError("graphql_query must be callable")
        if parent_revision_lookup is not None and not callable(parent_revision_lookup):
            raise TypeError("parent_revision_lookup must be callable")
        if control_board_lookup is not None and not callable(control_board_lookup):
            raise TypeError("control_board_lookup must be callable")
        if (
            isinstance(max_parent_depth, bool)
            or not isinstance(max_parent_depth, int)
            or max_parent_depth <= 0
        ):
            raise ValueError("max_parent_depth must be positive")
        self.repository = repository.strip()
        self.graphql_query = graphql_query
        self.parent_revision_lookup = parent_revision_lookup
        self.control_board_lookup = control_board_lookup
        self.max_parent_depth = max_parent_depth

    def __call__(
        self,
        context: GitExchangeServerPlanArtifactContext,
    ) -> GitHubIssueProjectLineage:
        if not isinstance(context, GitExchangeServerPlanArtifactContext):
            raise TypeError("context must carry Git exchange provenance")
        artifact = validate_git_exchange_artifact(context.artifact)
        initial = validate_git_exchange_artifact(context.initial_artifact)
        if artifact["repository"] != self.repository:
            raise GitHubIssueGraphQLLineageError("artifact repository mismatch")
        if (
            artifact["role"] != "copilot_server_plan"
            or initial["role"] != "copilot_initial"
            or artifact["issue_number"] != initial["issue_number"]
            or artifact["cycle_ordinal"] != initial["cycle_ordinal"]
            or artifact["predecessor_digest"] != initial["payload_digest"]
        ):
            raise GitHubIssueGraphQLLineageError(
                "server plan and initial artifact provenance do not match"
            )
        payload = artifact["payload"]
        source_number = int(artifact["issue_number"])
        result_number = payload.get("server_issue_number")
        if (
            isinstance(result_number, bool)
            or not isinstance(result_number, int)
            or result_number <= 0
        ):
            raise GitHubIssueGraphQLLineageError(
                "server plan must identify its result Issue number"
            )
        source_chain = self._parent_chain(source_number)
        result_chain = self._parent_chain(result_number)
        source_root = source_chain[-1]
        result_root = result_chain[-1]
        if source_root != result_root:
            raise GitHubIssueGraphQLLineageError(
                "source and result Issues do not share the same root Issue"
            )
        if source_number not in result_chain:
            raise GitHubIssueGraphQLLineageError(
                "result Issue is not a descendant of its source Issue"
            )
        verified_refs = tuple(
            issue_ref(self.repository, number)
            for number in dict.fromkeys((*source_chain, *result_chain))
        )
        ordinal = int(artifact["cycle_ordinal"])
        root_ref = issue_ref(self.repository, source_root)
        parent_revision_ref = ""
        if ordinal > 1:
            if self.parent_revision_lookup is None:
                raise GitHubIssueGraphQLLineageError(
                    "later cycles require a durable parent revision lookup"
                )
            parent_revision_ref = self.parent_revision_lookup(
                project_ref(self.repository, root_ref),
                ordinal - 1,
            )
            if (
                not isinstance(parent_revision_ref, str)
                or not parent_revision_ref.startswith("context-revision:")
            ):
                raise GitHubIssueGraphQLLineageError(
                    "parent revision lookup did not return a context revision"
                )
        control_board = None
        if self.control_board_lookup is not None:
            control_board = self.control_board_lookup(root_ref, ordinal)
        return GitHubIssueProjectLineage(
            repository=self.repository,
            root_issue_ref=root_ref,
            cycle_ordinal=ordinal,
            source_issue_ref=issue_ref(self.repository, source_number),
            result_issue_ref=issue_ref(self.repository, result_number),
            verified_issue_refs=verified_refs,
            parent_revision_ref=parent_revision_ref,
            control_board=control_board,
            metadata=(
                ("lineage_source", "github_graphql_issue_parent"),
                ("parent_chain_issue_count", str(len(verified_refs))),
            ),
        )

    def resolve_issue_root(
        self,
        issue_number: int,
    ) -> tuple[int, tuple[int, ...]]:
        """Resolve one Issue to its verified root and ordered parent chain."""
        if (
            isinstance(issue_number, bool)
            or not isinstance(issue_number, int)
            or issue_number <= 0
        ):
            raise ValueError("issue_number must be positive")
        chain = self._parent_chain(issue_number)
        return chain[-1], chain

    def _parent_chain(self, issue_number: int) -> tuple[int, ...]:
        chain: list[int] = []
        visited: set[int] = set()
        current = issue_number
        for _ in range(self.max_parent_depth):
            if current in visited:
                raise GitHubIssueGraphQLLineageError(
                    "GitHub Issue parent relation contains a cycle"
                )
            visited.add(current)
            chain.append(current)
            parent = self._read_parent(current)
            if parent is None:
                return tuple(chain)
            current = parent
        raise GitHubIssueGraphQLLineageError(
            "GitHub Issue parent chain exceeds max_parent_depth"
        )

    def _read_parent(self, issue_number: int) -> int | None:
        owner, name = self.repository.split("/", 1)
        try:
            response = self.graphql_query(
                ISSUE_PARENT_QUERY,
                {"owner": owner, "name": name, "number": issue_number},
            )
        except Exception as exc:
            raise GitHubIssueGraphQLLineageError(
                f"GitHub GraphQL Issue read failed: {type(exc).__name__}"
            ) from exc
        data = _mapping(response.get("data"))
        repository = _mapping(data.get("repository"))
        if repository.get("nameWithOwner") != self.repository:
            raise GitHubIssueGraphQLLineageError(
                "GitHub GraphQL returned another repository"
            )
        issue = _mapping(repository.get("issue"))
        if int(issue.get("number", 0) or 0) != issue_number:
            raise GitHubIssueGraphQLLineageError(
                f"Issue #{issue_number} is absent or mismatched"
            )
        issue_repository = _mapping(issue.get("repository"))
        if issue_repository.get("nameWithOwner") != self.repository:
            raise GitHubIssueGraphQLLineageError(
                "Issue belongs to another repository"
            )
        parent = issue.get("parent")
        if parent is None:
            return None
        parent_map = _mapping(parent)
        parent_repository = _mapping(parent_map.get("repository"))
        if parent_repository.get("nameWithOwner") != self.repository:
            raise GitHubIssueGraphQLLineageError(
                "Issue parent belongs to another repository"
            )
        number = parent_map.get("number")
        if (
            isinstance(number, bool)
            or not isinstance(number, int)
            or number <= 0
        ):
            raise GitHubIssueGraphQLLineageError(
                "GitHub returned an invalid parent Issue number"
            )
        return number


def _mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


__all__ = (
    "ISSUE_PARENT_QUERY",
    "GitHubIssueGraphQLLineageError",
    "GitHubIssueProjectGraphQLLineageResolver",
)
