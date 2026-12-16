"""Git Exchange as a cooperative component of the canonical Scheduler B."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import subprocess
from collections.abc import AsyncGenerator, Callable, Mapping
from typing import Any

from context.git_exchange_artifact_watcher import GitExchangeArtifactWatcher
from context.git_exchange_refined_artifact_receiver import (
    GitExchangeRefinedArtifactReceiver,
)
from context.git_exchange_server_plan_project_cellular_intake_0289 import (
    GitExchangeServerPlanProjectCellularIntake,
)
from context.git_exchange_server_processor import GitExchangeServerProcessor
from context.github_issue_project_activity_publisher_0289 import (
    GitHubIssueProjectActivityPublisher,
)
from context.github_issue_project_activity_view_0288 import (
    ProjectActivityItem,
    ProjectActivityView,
)
from context.github_issue_project_graphql_lineage_resolver_0289 import (
    GitHubIssueProjectGraphQLLineageResolver,
)
from context.github_issue_project_lineage_0288 import (
    GitHubIssueProjectLineage,
    ProjectV2ControlBinding,
    issue_ref,
)
from context.github_issue_project_trigger_0288 import (
    GitHubIssueProjectTriggerObservation,
    GitHubIssueProjectTriggerPolicy,
    build_github_issue_project_trigger,
)
from context.github_issue_project_trigger_durable_0289 import (
    persist_github_issue_project_trigger_cellular,
)
from context.github_project_v2_status_observation_durable_0289 import (
    persist_github_project_v2_status_observation_cellular,
)
from context.github_project_webhook_0289 import (
    GitHubWebhookDelivery,
    GitHubWebhookValidationError,
    persist_github_webhook_delivery_cellular,
    verify_github_webhook_delivery,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from contracts.component import Component
from contracts.event import Event, EventType

_LOG = logging.getLogger("missipy.git_exchange")
_MAX_WEBHOOK_BODY_BYTES = 1_000_000


def _latest_status_revision(
    revisions: list[Mapping[str, Any]],
    *,
    project_id: str,
    item_ref: str,
    status_field_ref: str,
) -> Mapping[str, Any] | None:
    matching = []
    for revision in revisions:
        metadata = revision.get("metadata")
        if (
            isinstance(metadata, Mapping)
            and metadata.get("project_v2_id") == project_id
            and metadata.get("item_ref") == item_ref
            and metadata.get("status_field_ref") == status_field_ref
            and isinstance(metadata.get("current_status"), str)
            and isinstance(revision.get("created_at"), str)
        ):
            matching.append(revision)
    return max(
        matching,
        key=lambda revision: str(revision.get("created_at", "")),
        default=None,
    )


def _status_value(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, Mapping):
        name = value.get("name", value.get("value"))
        return name.strip() if isinstance(name, str) else ""
    return ""


class GitExchangeComponent(Component):
    """Own Git artifact intake, authenticated webhook ingress and processing."""

    name = "component:git-exchange"

    def __init__(
        self,
        *,
        scheduler: Any,
        repository: str,
        branch: str,
        interval_seconds: float = 30.0,
        run_process: Callable[..., Any] = subprocess.run,
        webhook_host: str = "127.0.0.1",
        webhook_port: int | None = None,
        webhook_secret: str | None = None,
        project_v2_id: str | None = None,
        project_v2_status_field_id: str | None = None,
        project_status_strategies: tuple[tuple[str, str], ...] = (),
    ) -> None:
        if not callable(getattr(scheduler, "emit", None)):
            raise TypeError("scheduler must expose emit(Event)")
        if (webhook_port is None) != (webhook_secret is None):
            raise ValueError(
                "webhook_port and webhook_secret must be configured together"
            )
        if webhook_port is not None and (
            isinstance(webhook_port, bool)
            or not isinstance(webhook_port, int)
            or not 0 < webhook_port < 65536
        ):
            raise ValueError("webhook_port must be a valid TCP port")
        if webhook_secret is not None and not webhook_secret:
            raise ValueError("webhook_secret must be non-empty")
        if not webhook_host.strip():
            raise ValueError("webhook_host must be non-empty")
        if project_v2_id is not None and not project_v2_id.startswith("PVT_"):
            raise ValueError("project_v2_id must be a ProjectV2 node ID")
        if (
            project_v2_status_field_id is not None
            and not project_v2_status_field_id.startswith("PVTSSF_")
        ):
            raise ValueError(
                "project_v2_status_field_id must identify a single-select field"
            )
        if len({
            bool(project_v2_id),
            bool(project_v2_status_field_id),
            bool(project_status_strategies),
        }) != 1:
            raise ValueError(
                "ProjectV2 ID, Status field ID and status strategies "
                "must be configured together"
            )
        self.project_v2_id = project_v2_id
        self.project_v2_status_field_id = project_v2_status_field_id
        self.project_status_strategies = project_status_strategies
        self.scheduler = scheduler
        self.repository = repository
        self.branch = branch
        self.interval_seconds = interval_seconds
        self.webhook_host = webhook_host
        self.webhook_port = webhook_port
        self.webhook_secret = webhook_secret
        self._webhook_server: asyncio.Server | None = None
        self._webhook_delivery_count = 0
        self._last_webhook_delivery_ref: str | None = None
        self._status = "created"
        self._scan_count = 0
        self._last_scan: Mapping[str, Any] | None = None
        self._errors: list[str] = []
        self._run_process = run_process
        self.processor = GitExchangeServerProcessor(
            scheduler=scheduler,
            repository=repository,
            branch=branch,
            run_process=run_process,
        )
        self.server_plan_lineage_resolver = (
            GitHubIssueProjectGraphQLLineageResolver(
                repository=repository,
                graphql_query=self._graphql_query,
            )
        )
        self.server_plan_intake = GitExchangeServerPlanProjectCellularIntake(
            repository=repository,
            scheduler=scheduler,
            lineage_resolver=self.server_plan_lineage_resolver,
            project_id=project_v2_id,
        )
        receiver = GitExchangeRefinedArtifactReceiver(
            repository=repository,
            scheduler=scheduler,
        )
        self.watcher = GitExchangeArtifactWatcher(
            repository=repository,
            branch=branch,
            on_initial_artifact=self.processor,
            on_refined_artifact=receiver,
            on_server_plan_context=self._handle_server_plan_context,
            on_copilot_orientation_candidate=self.processor.on_orientation_candidate,
            interval_seconds=interval_seconds,
            run_process=run_process,
            on_error=self._record_error,
            on_scan=self._record_scan,
        )

    async def initialize(self) -> None:
        if self.webhook_port is not None:
            self._webhook_server = await asyncio.start_server(
                self._handle_webhook_request,
                self.webhook_host,
                self.webhook_port,
            )
        self._status = "ready"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        self._status = "running"
        while True:
            try:
                await self.watcher.scan_once()
            except Exception as exc:  # noqa: BLE001 - a transient Git failure must not stop Scheduler siblings
                self._record_error(exc)
            if self.project_v2_id is not None:
                try:
                    await self._reconcile_project_v2_statuses()
                except Exception as exc:  # noqa: BLE001 - reconciliation must not stop Scheduler siblings
                    self._record_error(exc)
            self._scan_count += 1
            await asyncio.sleep(self.interval_seconds)

    async def finalize(self) -> None:
        if self._webhook_server is not None:
            self._webhook_server.close()
            await self._webhook_server.wait_closed()
            self._webhook_server = None
        self._status = "stopped"

    async def context(self) -> dict[str, Any]:
        return {
            "schema": "missipy.git_exchange_component_context.v1",
            "component_ref": self.name,
            "status": self._status,
            "repository": self.repository,
            "branch": self.branch,
            "interval_seconds": self.interval_seconds,
            "scan_count": self._scan_count,
            "last_scan": dict(self._last_scan) if self._last_scan is not None else None,
            "project_v2_reconciliation": {
                "enabled": self.project_v2_id is not None,
                "project_id": self.project_v2_id,
                "status_field_id": self.project_v2_status_field_id,
                "interval_seconds": self.interval_seconds,
            },
            "webhook_ingress": {
                "enabled": self._webhook_server is not None,
                "host": self.webhook_host if self._webhook_server else None,
                "port": self.webhook_port if self._webhook_server else None,
                "delivery_count": self._webhook_delivery_count,
                "last_delivery_ref": self._last_webhook_delivery_ref,
            },
            "errors": tuple(self._errors[-8:]),
            "observation_errors": tuple(self.processor.observation_errors[-8:]),
            "capabilities": (
                "git.artifact.observe",
                "git.server_context.collect",
                "git.server_context.publish",
                "git.copilot_orientation.verify",
                "git.copilot_proposal.receive",
                "github.webhook.authenticate",
                "github.webhook.persist",
                "github.issue_project.initialize",
                "github.project_v2.status.observe",
            ),
        }

    async def _handle_webhook_request(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        status = "400 Bad Request"
        response_payload: dict[str, object] = {"ok": False}
        try:
            header_block = await reader.readuntil(b"\r\n\r\n")
            if len(header_block) > 16_384:
                raise GitHubWebhookValidationError("webhook headers exceed the size limit")
            lines = header_block.decode("iso-8859-1").split("\r\n")
            request_line = lines[0].split()
            if request_line != ["POST", "/github/webhook", "HTTP/1.1"]:
                status = "404 Not Found"
                raise GitHubWebhookValidationError("unknown webhook endpoint")
            headers: dict[str, str] = {}
            for line in lines[1:]:
                if not line:
                    continue
                if ":" not in line:
                    raise GitHubWebhookValidationError("malformed HTTP header")
                key, value = line.split(":", 1)
                headers[key.strip().lower()] = value.strip()
            if "transfer-encoding" in headers:
                raise GitHubWebhookValidationError("chunked webhook bodies are not supported")
            try:
                content_length = int(headers.get("content-length", ""))
            except ValueError as exc:
                raise GitHubWebhookValidationError("Content-Length is required") from exc
            if content_length <= 0 or content_length > _MAX_WEBHOOK_BODY_BYTES:
                status = "413 Payload Too Large"
                raise GitHubWebhookValidationError("webhook body size is invalid")
            body = await reader.readexactly(content_length)
            if self.webhook_secret is None:
                status = "503 Service Unavailable"
                raise GitHubWebhookValidationError("webhook ingress is disabled")
            delivery = verify_github_webhook_delivery(
                secret=self.webhook_secret,
                signature=headers.get("x-hub-signature-256", ""),
                event_name=headers.get("x-github-event", ""),
                delivery_id=headers.get("x-github-delivery", ""),
                expected_repository=self.repository,
                body=body,
            )
            delivery_ref = await self._persist_and_process_delivery(delivery)
            self._last_webhook_delivery_ref = delivery_ref
            self._webhook_delivery_count += 1
            status = "202 Accepted"
            response_payload = {"ok": True, "delivery_ref": delivery_ref}
        except GitHubWebhookValidationError as exc:
            response_payload = {"ok": False, "error": str(exc)}
            if status == "400 Bad Request" and "signature" in str(exc):
                status = "401 Unauthorized"
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            response_payload = {"ok": False, "error": "incomplete or oversized request"}
        except Exception as exc:  # noqa: BLE001 - return failure and keep the component alive
            self._record_error(exc)
            status = "500 Internal Server Error"
            response_payload = {"ok": False, "error": "webhook processing failed"}
        finally:
            raw = json.dumps(response_payload, separators=(",", ":")).encode("utf-8")
            writer.write(
                (
                    f"HTTP/1.1 {status}\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(raw)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode("ascii") + raw
            )
            try:
                await writer.drain()
            finally:
                writer.close()
                await writer.wait_closed()

    async def _handle_server_plan_context(self, context: object) -> None:
        await self.server_plan_intake(context)
        receipt = self.server_plan_intake.last_persistence_receipt
        project_identity = getattr(receipt, "project_ref", None)
        if isinstance(project_identity, str):
            try:
                await self._publish_project_activity_from_sql(
                    PostgreSqlCellClient(self.scheduler),
                    project_identity,
                )
            except Exception as exc:  # noqa: BLE001 - projection is retryable
                self._record_error(exc)

    async def _submit_trigger_to_scheduler(
        self,
        trigger: object,
        lineage: GitHubIssueProjectLineage,
        revision_ref: str,
    ) -> None:
        trigger_mapping = trigger.to_mapping()
        await self.scheduler.emit(Event(
            EventType.SCHEDULER_ROUTE_REQUEST,
            source="git-exchange.github-issue-project-trigger",
            dest="scheduler",
            payload=dict(trigger_mapping),
            correlation_id=str(trigger_mapping["trigger_ref"]),
            metadata={
                "schema": "missipy.github.issue_project_scheduler_route.v1",
                "trigger_ref": trigger_mapping["trigger_ref"],
                "durable_project_ref": lineage.project_ref,
                "durable_trigger_revision_ref": revision_ref,
                "root_issue_ref": lineage.root_issue_ref,
                "trigger_kind": trigger_mapping["kind"],
                "strategy_ref": trigger_mapping.get("strategy_ref"),
                "proposal_only": True,
                "execution_authorized": False,
                "scheduler_admission_performed": False,
            },
        ))

    async def _publish_project_activity_from_sql(
        self,
        client: PostgreSqlCellClient,
        project_identity: str,
    ) -> None:
        result = await client.execute(
            "context.revision.list",
            {"context_ref": project_identity},
        )
        revisions = result.get("revisions")
        if not isinstance(revisions, list):
            raise RuntimeError("PostgreSQL returned an invalid project activity history")
        await self._publish_project_activity(
            [revision for revision in revisions if isinstance(revision, Mapping)]
        )

    async def _persist_and_process_delivery(
        self,
        delivery: GitHubWebhookDelivery,
    ) -> str:
        client = PostgreSqlCellClient(self.scheduler)
        delivery_ref = await persist_github_webhook_delivery_cellular(
            delivery,
            postgresql_client=client,
        )
        if delivery.event_name == "issues" and delivery.action == "opened":
            issue = delivery.payload.get("issue")
            if not isinstance(issue, Mapping):
                return delivery_ref
            issue_number = issue.get("number")
            created_at = issue.get("created_at")
            if (
                isinstance(issue_number, bool)
                or not isinstance(issue_number, int)
                or issue_number <= 0
                or not isinstance(created_at, str)
            ):
                return delivery_ref
            resolver = GitHubIssueProjectGraphQLLineageResolver(
                repository=self.repository,
                graphql_query=self._graphql_query,
            )
            root_number, chain = await asyncio.to_thread(
                resolver.resolve_issue_root,
                issue_number,
            )
            if root_number != issue_number:
                return delivery_ref
            root_ref = issue_ref(self.repository, root_number)
            lineage = GitHubIssueProjectLineage(
                repository=self.repository,
                root_issue_ref=root_ref,
                cycle_ordinal=1,
                source_issue_ref=root_ref,
                result_issue_ref=root_ref,
                verified_issue_refs=tuple(
                    issue_ref(self.repository, number) for number in chain
                ),
                metadata=(("lineage_source", "github_graphql_issue_parent"),),
            )
            observation = GitHubIssueProjectTriggerObservation(
                kind="issue.created",
                repository=self.repository,
                root_issue_ref=root_ref,
                issue_ref=root_ref,
                source_ref=delivery_ref,
                occurred_at=created_at,
                verified_root=True,
            )
            trigger = build_github_issue_project_trigger(
                observation,
                lineage=lineage,
                policy=GitHubIssueProjectTriggerPolicy(),
            )
            if trigger.valid:
                revision_ref = await persist_github_issue_project_trigger_cellular(
                    trigger,
                    lineage,
                    postgresql_client=client,
                )
                await self._submit_trigger_to_scheduler(
                    trigger,
                    lineage,
                    revision_ref,
                )
                await self._publish_project_activity_from_sql(
                    client,
                    lineage.project_ref,
                )
        if delivery.event_name == "projects_v2_item":
            await self._process_project_v2_item_delivery(delivery, client)
        return delivery_ref

    async def _process_project_v2_item_delivery(
        self,
        delivery: GitHubWebhookDelivery,
        client: PostgreSqlCellClient,
    ) -> None:
        if self.project_v2_id is None or delivery.action != "edited":
            return
        item = delivery.payload.get("projects_v2_item")
        changes = delivery.payload.get("changes")
        if not isinstance(item, Mapping) or not isinstance(changes, Mapping):
            return
        project_id = item.get("project_node_id")
        item_node_id = item.get("node_id")
        content_node_id = item.get("content_node_id")
        field_change = changes.get("field_value")
        if not isinstance(field_change, Mapping):
            return
        field_node_id = field_change.get("field_node_id")
        previous_status = _status_value(field_change.get("from"))
        current_status = _status_value(field_change.get("to"))
        updated_at = item.get("updated_at")
        if (
            project_id != self.project_v2_id
            or not isinstance(item_node_id, str)
            or not item_node_id
            or not isinstance(content_node_id, str)
            or not content_node_id
            or not isinstance(field_node_id, str)
            or field_node_id != self.project_v2_status_field_id
            or not previous_status
            or not current_status
            or previous_status == current_status
            or not isinstance(updated_at, str)
        ):
            return
        item_response = self._graphql_query(
            """
            query MissiPyProjectItemStatus($id: ID!) {
              node(id: $id) {
                ... on ProjectV2Item {
                  id
                  project { id }
                  content {
                    ... on Issue {
                      id
                      number
                      repository { nameWithOwner }
                    }
                  }
                  fieldValues(first: 50) {
                    nodes {
                      ... on ProjectV2ItemFieldSingleSelectValue {
                        name
                        field {
                          ... on ProjectV2SingleSelectField { id }
                        }
                      }
                    }
                  }
                }
              }
            }
            """.strip(),
            {"id": item_node_id},
        )
        data = item_response.get("data")
        node = data.get("node") if isinstance(data, Mapping) else None
        if not isinstance(node, Mapping) or node.get("id") != item_node_id:
            return
        project = node.get("project")
        content = node.get("content")
        field_values = node.get("fieldValues")
        if (
            not isinstance(project, Mapping)
            or project.get("id") != self.project_v2_id
            or not isinstance(content, Mapping)
            or content.get("id") != content_node_id
            or not isinstance(field_values, Mapping)
            or not isinstance(field_values.get("nodes"), list)
        ):
            return
        issue_repository = content.get("repository")
        if (
            not isinstance(issue_repository, Mapping)
            or issue_repository.get("nameWithOwner") != self.repository
        ):
            return
        issue_number = content.get("number")
        current_values = [
            value
            for value in field_values["nodes"]
            if isinstance(value, Mapping)
            and isinstance(value.get("field"), Mapping)
            and value["field"].get("id") == self.project_v2_status_field_id
        ]
        if (
            len(current_values) != 1
            or _status_value(current_values[0].get("name")) != current_status
        ):
            return
        if isinstance(issue_number, bool) or not isinstance(issue_number, int):
            return
        resolver = GitHubIssueProjectGraphQLLineageResolver(
            repository=self.repository,
            graphql_query=self._graphql_query,
        )
        root_number, chain = await asyncio.to_thread(
            resolver.resolve_issue_root,
            issue_number,
        )
        if root_number != issue_number:
            return
        root_ref = issue_ref(self.repository, root_number)
        item_ref = "github-project-v2-item:" + item_node_id
        field_ref = "github-project-v2-field:" + field_node_id
        binding = ProjectV2ControlBinding(
            project_id=self.project_v2_id,
            item_ref=item_ref,
            status_field_ref=field_ref,
            status_option=current_status,
        )
        lineage = GitHubIssueProjectLineage(
            repository=self.repository,
            root_issue_ref=root_ref,
            cycle_ordinal=1,
            source_issue_ref=root_ref,
            result_issue_ref=root_ref,
            verified_issue_refs=tuple(
                issue_ref(self.repository, number) for number in chain
            ),
            control_board=binding,
            metadata=(("lineage_source", "github_graphql_issue_parent"),),
        )
        revision_result = await client.execute(
            "context.revision.list",
            {"context_ref": lineage.project_ref},
        )
        revisions = revision_result.get("revisions")
        if not isinstance(revisions, list):
            raise RuntimeError("PostgreSQL returned an invalid project revision list")
        prior_status_revisions = []
        for revision in revisions:
            if not isinstance(revision, Mapping):
                continue
            metadata = revision.get("metadata")
            if (
                isinstance(metadata, Mapping)
                and metadata.get("project_v2_id") == self.project_v2_id
                and metadata.get("item_ref") == item_ref
                and metadata.get("status_field_ref") == field_ref
                and isinstance(metadata.get("current_status"), str)
                and isinstance(revision.get("created_at"), str)
            ):
                prior_status_revisions.append(revision)
        if prior_status_revisions:
            latest = max(
                prior_status_revisions,
                key=lambda revision: str(revision.get("created_at", "")),
            )
            latest_metadata = latest.get("metadata")
            if (
                not isinstance(latest_metadata, Mapping)
                or latest_metadata.get("current_status") != previous_status
                or str(latest.get("created_at", "")) >= updated_at
            ):
                return
        status_digest = hashlib.sha256(
            "\0".join((
                delivery.repository,
                self.project_v2_id,
                item_node_id,
                field_node_id,
                previous_status,
                current_status,
                updated_at,
            )).encode("utf-8")
        ).hexdigest()
        observation = GitHubIssueProjectTriggerObservation(
            kind="project_v2.status_changed",
            repository=self.repository,
            root_issue_ref=root_ref,
            issue_ref=root_ref,
            source_ref="github-webhook-delivery:" + delivery.delivery_id,
            occurred_at=updated_at,
            verified_root=True,
            project_id=self.project_v2_id,
            item_ref=item_ref,
            status_field_ref=field_ref,
            previous_status=previous_status,
            current_status=current_status,
            status_revision_ref="github-project-v2-status-revision:" + status_digest,
        )
        trigger = build_github_issue_project_trigger(
            observation,
            lineage=lineage,
            policy=GitHubIssueProjectTriggerPolicy(
                status_strategies=self.project_status_strategies,
            ),
        )
        if trigger.valid:
            await persist_github_issue_project_trigger_cellular(
                trigger,
                lineage,
                postgresql_client=client,
            )
            await self._publish_project_activity_from_sql(
                client,
                lineage.project_ref,
            )

    async def _reconcile_project_v2_statuses(self) -> None:
        """Poll the configured board and append every observed root-issue transition."""
        if (
            self.project_v2_id is None
            or self.project_v2_status_field_id is None
        ):
            return
        client = PostgreSqlCellClient(self.scheduler)
        resolver = GitHubIssueProjectGraphQLLineageResolver(
            repository=self.repository,
            graphql_query=self._graphql_query,
        )
        query = """
        query MissiPyProjectV2Reconciliation($id: ID!, $cursor: String) {
          node(id: $id) {
            ... on ProjectV2 {
              id
              items(first: 100, after: $cursor) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  id
                  updatedAt
                  project { id }
                  content {
                    ... on Issue {
                      id
                      number
                      repository { nameWithOwner }
                    }
                  }
                  fieldValues(first: 50) {
                    nodes {
                      ... on ProjectV2ItemFieldSingleSelectValue {
                        name
                        field {
                          ... on ProjectV2SingleSelectField { id }
                        }
                      }
                    }
                  }
                }
              }
            }
          }
        }
        """.strip()
        cursor: str | None = None
        root_cache: dict[int, tuple[int, tuple[int, ...]]] = {}
        revision_cache: dict[str, list[Mapping[str, Any]]] = {}
        for _page in range(100):
            variables: dict[str, object] = {"id": self.project_v2_id}
            if cursor is not None:
                variables["cursor"] = cursor
            response = self._graphql_query(query, variables)
            data = response.get("data")
            project = data.get("node") if isinstance(data, Mapping) else None
            if (
                not isinstance(project, Mapping)
                or project.get("id") != self.project_v2_id
            ):
                raise RuntimeError(
                    "GitHub GraphQL did not return the configured ProjectV2"
                )
            connection = project.get("items")
            if not isinstance(connection, Mapping):
                raise RuntimeError(
                    "GitHub GraphQL ProjectV2 items connection is invalid"
                )
            items = connection.get("nodes")
            page_info = connection.get("pageInfo")
            if not isinstance(items, list) or not isinstance(page_info, Mapping):
                raise RuntimeError("GitHub GraphQL ProjectV2 page is incomplete")
            for item in items:
                await self._reconcile_project_v2_item(
                    item,
                    client=client,
                    resolver=resolver,
                    root_cache=root_cache,
                    revision_cache=revision_cache,
                )
            if page_info.get("hasNextPage") is not True:
                break
            next_cursor = page_info.get("endCursor")
            if not isinstance(next_cursor, str) or not next_cursor:
                raise RuntimeError(
                    "GitHub GraphQL ProjectV2 page has no continuation cursor"
                )
            cursor = next_cursor
        else:
            raise RuntimeError("ProjectV2 reconciliation exceeded 100 pages")
        for revisions in revision_cache.values():
            await self._publish_project_activity(revisions)

    async def _publish_project_activity(
        self,
        revisions: list[Mapping[str, Any]],
    ) -> None:
        project_revisions = []
        for revision in revisions:
            metadata = revision.get("metadata")
            if (
                isinstance(metadata, Mapping)
                and metadata.get("repository") == self.repository
                and isinstance(metadata.get("root_issue_ref"), str)
                and isinstance(revision.get("created_at"), str)
            ):
                project_revisions.append(revision)
        if not project_revisions:
            return
        latest = max(
            project_revisions,
            key=lambda revision: str(revision.get("created_at", "")),
        )
        latest_metadata = latest.get("metadata")
        if not isinstance(latest_metadata, Mapping):
            return
        root_issue_ref = latest_metadata.get("root_issue_ref")
        if not isinstance(root_issue_ref, str):
            return
        prefix = f"github-frame:{self.repository}/issues/"
        if not root_issue_ref.startswith(prefix):
            return
        issue_number_text = root_issue_ref.removeprefix(prefix)
        if not issue_number_text.isdigit():
            return
        issue_number = int(issue_number_text)
        root_issue_url = (
            f"https://github.com/{self.repository}/issues/{issue_number}"
        )
        activity_items = []
        status_revisions = []
        for revision in sorted(
            project_revisions,
            key=lambda item: str(item.get("created_at", "")),
        ):
            metadata = revision.get("metadata")
            if not isinstance(metadata, Mapping):
                continue
            activity_at = revision.get("created_at")
            if not isinstance(activity_at, str):
                continue
            category = ""
            title = ""
            state = ""
            item_url = root_issue_url
            source_ref = metadata.get("source_ref")
            if isinstance(metadata.get("snapshot_digest"), str):
                category = "Propositions Copilot"
                ordinal = metadata.get("cycle_ordinal")
                objective = metadata.get("proposal_objective")
                title = (
                    f"Cycle {ordinal} — {objective}"
                    if isinstance(ordinal, int) and isinstance(objective, str)
                    and objective
                    else f"Proposition Copilot — cycle {ordinal}"
                )
                state = str(metadata.get("approval_state", "proposée"))
                source_issue_ref = metadata.get("source_issue_ref")
                if isinstance(source_issue_ref, str):
                    source_prefix = f"github-frame:{self.repository}/issues/"
                    if source_issue_ref.startswith(source_prefix):
                        source_number = source_issue_ref.removeprefix(source_prefix)
                        if source_number.isdigit():
                            item_url = (
                                f"https://github.com/{self.repository}/issues/"
                                f"{source_number}"
                            )
                source_ref = metadata.get("copilot_artifact_ref", source_ref)
            elif metadata.get("trigger_kind") == "project_v2.status_changed":
                category = "Transitions ProjectV2"
                previous = metadata.get("previous_status")
                current = metadata.get("current_status")
                if isinstance(previous, str) and isinstance(current, str):
                    title = f"{previous} → {current}"
                    state = str(metadata.get("strategy_ref") or current)
            elif metadata.get("status_observation") is True:
                category = "Observations ProjectV2"
                current = metadata.get("current_status")
                if isinstance(current, str):
                    title = f"État observé : {current}"
                    state = current
            elif isinstance(metadata.get("trigger_kind"), str):
                category = "Déclencheurs serveur"
                title = "Projet initialisé depuis l'Issue racine"
                state = str(metadata.get("trigger_kind"))
            if not category or not title or not state:
                continue
            if not isinstance(source_ref, str) or not source_ref:
                evidence_refs = revision.get("evidence_refs")
                source_ref = (
                    evidence_refs[0]
                    if isinstance(evidence_refs, list)
                    and evidence_refs
                    and isinstance(evidence_refs[0], str)
                    else str(revision.get("revision_ref", "context-revision:unknown"))
                )
            activity_items.append(ProjectActivityItem(
                category=category,
                title=title,
                activity_at=activity_at,
                state=state,
                url=item_url,
                source_ref=source_ref,
            ))
            if isinstance(metadata.get("current_status"), str):
                status_revisions.append(revision)
        if not activity_items:
            return
        latest_status = max(
            status_revisions,
            key=lambda revision: str(revision.get("created_at", "")),
            default=None,
        )
        project_state = "non rattaché à ProjectV2"
        if latest_status is not None:
            status_metadata = latest_status.get("metadata")
            if isinstance(status_metadata, Mapping):
                project_state = str(status_metadata.get("current_status", project_state))
        latest_state = (
            latest_metadata.get("strategy_ref")
            or latest_metadata.get("approval_state")
            or latest_metadata.get("trigger_kind")
            or "activité enregistrée"
        )
        view = ProjectActivityView(
            repository=self.repository,
            root_issue_number=issue_number,
            project_state=project_state,
            server_state=str(latest_state),
            last_activity_at=str(latest.get("created_at", "")),
            items=tuple(activity_items),
        )

        def read_issue(repository: str, number: int) -> Mapping[str, object]:
            result = self._run_process(
                ["gh", "api", f"repos/{repository}/issues/{number}"],
                text=True,
                capture_output=True,
                check=False,
                timeout=10,
            )
            if result.returncode:
                raise RuntimeError("GitHub root Issue read failed")
            value = json.loads(result.stdout)
            if not isinstance(value, Mapping):
                raise RuntimeError("GitHub root Issue response must be an object")
            return value

        def update_issue(
            repository: str,
            number: int,
            body: str,
        ) -> Mapping[str, object]:
            result = self._run_process(
                [
                    "gh", "api", "--method", "PATCH",
                    f"repos/{repository}/issues/{number}",
                    "-f", "body=" + body,
                ],
                text=True,
                capture_output=True,
                check=False,
                timeout=10,
            )
            if result.returncode:
                raise RuntimeError("GitHub root Issue activity update failed")
            value = json.loads(result.stdout)
            if not isinstance(value, Mapping):
                raise RuntimeError("GitHub Issue update response must be an object")
            return value

        publisher = GitHubIssueProjectActivityPublisher(
            repository=self.repository,
            read_issue=read_issue,
            update_issue=update_issue,
        )
        await asyncio.to_thread(publisher.publish, view)

    async def _reconcile_project_v2_item(
        self,
        item: object,
        *,
        client: PostgreSqlCellClient,
        resolver: GitHubIssueProjectGraphQLLineageResolver,
        root_cache: dict[int, tuple[int, tuple[int, ...]]],
        revision_cache: dict[str, list[Mapping[str, Any]]],
    ) -> None:
        if not isinstance(item, Mapping):
            return
        item_id = item.get("id")
        updated_at = item.get("updatedAt")
        project = item.get("project")
        content = item.get("content")
        values = item.get("fieldValues")
        if (
            not isinstance(item_id, str)
            or not isinstance(updated_at, str)
            or not isinstance(project, Mapping)
            or project.get("id") != self.project_v2_id
            or not isinstance(content, Mapping)
            or not isinstance(values, Mapping)
            or not isinstance(values.get("nodes"), list)
        ):
            return
        repository = content.get("repository")
        issue_number = content.get("number")
        if (
            not isinstance(repository, Mapping)
            or repository.get("nameWithOwner") != self.repository
            or isinstance(issue_number, bool)
            or not isinstance(issue_number, int)
            or issue_number <= 0
        ):
            return
        selected = [
            value
            for value in values["nodes"]
            if isinstance(value, Mapping)
            and isinstance(value.get("field"), Mapping)
            and value["field"].get("id") == self.project_v2_status_field_id
        ]
        if len(selected) != 1:
            return
        current_status = _status_value(selected[0].get("name"))
        if not current_status:
            return
        if issue_number not in root_cache:
            root_cache[issue_number] = await asyncio.to_thread(
                resolver.resolve_issue_root,
                issue_number,
            )
        root_number, chain = root_cache[issue_number]
        if root_number != issue_number:
            return
        root_ref = issue_ref(self.repository, root_number)
        project_identity = GitHubIssueProjectLineage(
            repository=self.repository,
            root_issue_ref=root_ref,
            cycle_ordinal=1,
            source_issue_ref=root_ref,
            result_issue_ref=root_ref,
            verified_issue_refs=tuple(
                issue_ref(self.repository, number) for number in chain
            ),
        ).project_ref
        item_ref = "github-project-v2-item:" + item_id
        field_ref = "github-project-v2-field:" + self.project_v2_status_field_id
        if project_identity not in revision_cache:
            result = await client.execute(
                "context.revision.list",
                {"context_ref": project_identity},
            )
            revisions = result.get("revisions")
            if not isinstance(revisions, list):
                raise RuntimeError(
                    "PostgreSQL returned an invalid project revision list"
                )
            revision_cache[project_identity] = [
                revision for revision in revisions
                if isinstance(revision, Mapping)
            ]
        latest = _latest_status_revision(
            revision_cache[project_identity],
            project_id=self.project_v2_id or "",
            item_ref=item_ref,
            status_field_ref=field_ref,
        )
        source_digest = hashlib.sha256(
            json.dumps(
                [project_identity, item_id, updated_at, current_status],
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        source_ref = "github-project-v2-reconciliation:" + source_digest
        if latest is None:
            await persist_github_project_v2_status_observation_cellular(
                project_ref=project_identity,
                repository=self.repository,
                root_issue_ref=root_ref,
                project_id=self.project_v2_id or "",
                item_ref=item_ref,
                status_field_ref=field_ref,
                current_status=current_status,
                source_ref=source_ref,
                observed_at=updated_at,
                postgresql_client=client,
            )
            revision_cache[project_identity].append({
                "created_at": updated_at,
                "metadata": {
                    "repository": self.repository,
                    "root_issue_ref": root_ref,
                    "project_v2_id": self.project_v2_id,
                    "item_ref": item_ref,
                    "status_field_ref": field_ref,
                    "current_status": current_status,
                    "status_observation": True,
                    "source_ref": source_ref,
                },
            })
            return
        latest_metadata = latest.get("metadata")
        if not isinstance(latest_metadata, Mapping):
            return
        previous_status = latest_metadata.get("current_status")
        previous_at = latest.get("created_at")
        if not isinstance(previous_status, str) or not isinstance(previous_at, str):
            return
        if previous_status == current_status or previous_at >= updated_at:
            return
        binding = ProjectV2ControlBinding(
            project_id=self.project_v2_id or "",
            item_ref=item_ref,
            status_field_ref=field_ref,
            status_option=current_status,
        )
        lineage = GitHubIssueProjectLineage(
            repository=self.repository,
            root_issue_ref=root_ref,
            cycle_ordinal=1,
            source_issue_ref=root_ref,
            result_issue_ref=root_ref,
            verified_issue_refs=tuple(
                issue_ref(self.repository, number) for number in chain
            ),
            control_board=binding,
        )
        transition_digest = hashlib.sha256(
            json.dumps(
                [
                    project_identity,
                    item_id,
                    field_ref,
                    previous_status,
                    current_status,
                    updated_at,
                ],
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        observation = GitHubIssueProjectTriggerObservation(
            kind="project_v2.status_changed",
            repository=self.repository,
            root_issue_ref=root_ref,
            issue_ref=root_ref,
            source_ref=source_ref,
            occurred_at=updated_at,
            verified_root=True,
            project_id=self.project_v2_id or "",
            item_ref=item_ref,
            status_field_ref=field_ref,
            previous_status=previous_status,
            current_status=current_status,
            status_revision_ref=(
                "github-project-v2-status-revision:" + transition_digest
            ),
        )
        trigger = build_github_issue_project_trigger(
            observation,
            lineage=lineage,
            policy=GitHubIssueProjectTriggerPolicy(
                status_strategies=self.project_status_strategies,
            ),
        )
        if trigger.valid:
            revision_ref = await persist_github_issue_project_trigger_cellular(
                trigger,
                lineage,
                postgresql_client=client,
            )
            await self._submit_trigger_to_scheduler(
                trigger,
                lineage,
                revision_ref,
            )
            revision_cache[project_identity].append({
                "created_at": updated_at,
                "metadata": {
                    "repository": self.repository,
                    "root_issue_ref": root_ref,
                    "project_v2_id": self.project_v2_id,
                    "item_ref": item_ref,
                    "status_field_ref": field_ref,
                    "trigger_kind": "project_v2.status_changed",
                    "previous_status": previous_status,
                    "current_status": current_status,
                    "strategy_ref": trigger.strategy_ref,
                    "source_ref": source_ref,
                },
            })
        else:
            await persist_github_project_v2_status_observation_cellular(
                project_ref=project_identity,
                repository=self.repository,
                root_issue_ref=root_ref,
                project_id=self.project_v2_id or "",
                item_ref=item_ref,
                status_field_ref=field_ref,
                current_status=current_status,
                source_ref=source_ref,
                observed_at=updated_at,
                postgresql_client=client,
            )
            revision_cache[project_identity].append({
                "created_at": updated_at,
                "metadata": {
                    "repository": self.repository,
                    "root_issue_ref": root_ref,
                    "project_v2_id": self.project_v2_id,
                    "item_ref": item_ref,
                    "status_field_ref": field_ref,
                    "previous_status": previous_status,
                    "current_status": current_status,
                    "status_observation": True,
                    "source_ref": source_ref,
                },
            })

    def _graphql_query(
        self,
        query: str,
        variables: Mapping[str, object],
    ) -> Mapping[str, Any]:
        command = [
            "gh",
            "api",
            "graphql",
            "-H",
            "GraphQL-Features: sub_issues",
            "-f",
            "query=" + query,
        ]
        for key, value in variables.items():
            command.extend(("-F", f"{key}={value}"))
        result = self._run_process(
            command,
            text=True,
            capture_output=True,
            check=False,
            timeout=10,
        )
        if result.returncode:
            raise RuntimeError("GitHub GraphQL Issue parent query failed")
        value = json.loads(result.stdout)
        if not isinstance(value, Mapping):
            raise RuntimeError("GitHub GraphQL response must be an object")
        return value

    def _record_error(self, error: Exception) -> None:
        detail = f"{type(error).__name__}: {error}"
        self._errors.append(detail)
        if len(self._errors) > 64:
            del self._errors[:-64]
        _LOG.exception(
            "Échec de lecture/traitement GitHub (%s@%s): %s",
            self.repository,
            self.branch,
            error,
        )

    def _record_scan(self, receipt: Mapping[str, Any]) -> None:
        self._last_scan = dict(receipt)
        if receipt.get("candidate_count") or receipt.get("dispatched_count"):
            _LOG.info(
                "Artefacts Git détectés: dépôt=%s branche=%s commit=%s chemins=%s candidats=%s distribués=%s",
                receipt.get("repository"),
                receipt.get("branch"),
                receipt.get("commit_sha"),
                receipt.get("tree_path_count"),
                receipt.get("candidate_count"),
                receipt.get("dispatched_count"),
            )
