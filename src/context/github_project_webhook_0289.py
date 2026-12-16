"""Authenticated GitHub webhook delivery envelope.

This is the request-validation boundary used by the Git Exchange component.
Webhook deliveries only wake reconciliation; they never authorize execution.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    ContextAuthorityObject,
)

_ALLOWED_EVENTS = frozenset({"issues", "projects_v2_item"})
_SIGNATURE_RE = re.compile(r"^sha256=[0-9a-f]{64}$")
_DELIVERY_RE = re.compile(r"^[A-Za-z0-9-]{1,128}$")
_MAX_BODY_BYTES = 1_000_000
_WEBHOOK_CONTENT_SCHEMA = "missipy.github.webhook_delivery_content.v1"


class GitHubWebhookPostgreSqlCellClient(Protocol):
    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, object],
    ) -> dict[str, object]: ...


class GitHubWebhookValidationError(ValueError):
    """Raised when a webhook request fails authentication or shape checks."""


@dataclass(frozen=True, slots=True)
class GitHubWebhookDelivery:
    event_name: str
    delivery_id: str
    repository: str
    action: str
    body_digest: str
    payload: Mapping[str, object]

    def __post_init__(self) -> None:
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))


def verify_github_webhook_delivery(
    *,
    secret: str,
    signature: str,
    event_name: str,
    delivery_id: str,
    expected_repository: str,
    body: bytes,
) -> GitHubWebhookDelivery:
    """Authenticate and normalize one GitHub webhook without performing IO."""
    if not isinstance(secret, str) or not secret:
        raise GitHubWebhookValidationError("webhook secret must be configured")
    if not isinstance(body, bytes) or not body:
        raise GitHubWebhookValidationError("webhook body must be non-empty bytes")
    if len(body) > _MAX_BODY_BYTES:
        raise GitHubWebhookValidationError("webhook body exceeds the size limit")
    if not isinstance(signature, str) or not _SIGNATURE_RE.fullmatch(signature):
        raise GitHubWebhookValidationError("X-Hub-Signature-256 is invalid")
    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"), body, hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise GitHubWebhookValidationError("webhook signature verification failed")
    if event_name not in _ALLOWED_EVENTS:
        raise GitHubWebhookValidationError("unsupported GitHub webhook event")
    if not isinstance(delivery_id, str) or not _DELIVERY_RE.fullmatch(delivery_id):
        raise GitHubWebhookValidationError("X-GitHub-Delivery is invalid")
    try:
        payload = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GitHubWebhookValidationError("webhook body is not valid JSON") from exc
    if not isinstance(payload, Mapping):
        raise GitHubWebhookValidationError("webhook payload must be a JSON object")
    repository = payload.get("repository")
    if not isinstance(repository, Mapping):
        raise GitHubWebhookValidationError("webhook payload has no repository")
    full_name = repository.get("full_name")
    if not isinstance(full_name, str) or not re.fullmatch(
        r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", full_name,
    ):
        raise GitHubWebhookValidationError("webhook repository identity is invalid")
    if full_name != expected_repository:
        raise GitHubWebhookValidationError(
            "webhook repository does not match configuration"
        )
    action = payload.get("action")
    if not isinstance(action, str) or not action.strip():
        raise GitHubWebhookValidationError("webhook action must be non-empty")
    return GitHubWebhookDelivery(
        event_name=event_name,
        delivery_id=delivery_id,
        repository=full_name,
        action=action,
        body_digest=hashlib.sha256(body).hexdigest(),
        payload=payload,
    )


async def persist_github_webhook_delivery_cellular(
    delivery: GitHubWebhookDelivery,
    *,
    postgresql_client: GitHubWebhookPostgreSqlCellClient,
) -> str:
    """Persist one authenticated delivery under its immutable GitHub delivery ID."""
    if not isinstance(delivery, GitHubWebhookDelivery):
        raise TypeError("delivery must be an authenticated GitHub webhook")
    payload = {
        "schema": "missipy.github.webhook_delivery.v1",
        "event_name": delivery.event_name,
        "delivery_id": delivery.delivery_id,
        "repository": delivery.repository,
        "action": delivery.action,
        "body_digest": delivery.body_digest,
        "payload": dict(delivery.payload),
        "execution_authorized": False,
        "scheduler_admission_performed": False,
    }
    body = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
    )
    digest = hashlib.sha256(body.encode('utf-8')).hexdigest()
    object_ref = "github-webhook-delivery:" + delivery.delivery_id
    item = ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=object_ref,
        object_kind="github_webhook_delivery",
        content_schema_ref=_WEBHOOK_CONTENT_SCHEMA,
        content_digest="sha256:" + digest,
        title="GitHub webhook " + delivery.event_name + "/" + delivery.action,
        body=body,
        byte_count=len(body.encode('utf-8')),
        metadata={
            "repository": delivery.repository,
            "event_name": delivery.event_name,
            "delivery_id": delivery.delivery_id,
            "body_digest": delivery.body_digest,
            "execution_authorized": False,
        },
    )
    existing = (
        await postgresql_client.execute(
            "context.object.get", {"object_ref": object_ref},
        )
    ).get("object")
    if existing is not None and existing != item.to_mapping():
        raise GitHubWebhookValidationError(
            "GitHub delivery ID was replayed with different content"
        )
    if existing is None:
        receipt = await postgresql_client.execute(
            "context.object.put", item.to_mapping(),
        )
        if (
            receipt.get("entity_ref") != object_ref
            or not isinstance(receipt.get("inserted"), bool)
            or not isinstance(receipt.get("idempotent_replay"), bool)
        ):
            raise GitHubWebhookValidationError(
                "PostgreSQL returned an invalid webhook persistence receipt"
            )
    verified = (
        await postgresql_client.execute(
            "context.object.get", {"object_ref": object_ref},
        )
    ).get("object")
    if verified != item.to_mapping():
        raise GitHubWebhookValidationError(
            "GitHub webhook delivery SQL readback mismatch"
        )
    return object_ref


__all__ = (
    "GitHubWebhookDelivery",
    "GitHubWebhookValidationError",
    "GitHubWebhookPostgreSqlCellClient",
    "persist_github_webhook_delivery_cellular",
    "verify_github_webhook_delivery",
)
