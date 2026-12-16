from __future__ import annotations

import asyncio
import hashlib
import hmac
import json

import pytest

from context.github_project_webhook_0289 import (
    GitHubWebhookValidationError,
    persist_github_webhook_delivery_cellular,
    verify_github_webhook_delivery,
)


def _request(*, action: str = "opened"):
    body = json.dumps({
        "action": action,
        "repository": {"full_name": "newicody/autodoc"},
        "issue": {"number": 59},
    }).encode()
    signature = "sha256=" + hmac.new(
        b"test-secret", body, hashlib.sha256,
    ).hexdigest()
    return body, signature


def test_webhook_delivery_authenticates_and_preserves_delivery_identity() -> None:
    body, signature = _request()
    delivery = verify_github_webhook_delivery(
        secret="test-secret",
        signature=signature,
        event_name="issues",
        expected_repository="newicody/autodoc",
        delivery_id="f4c8b3c0-7c5e-11ef-a4b3-0242ac120002",
        body=body,
    )
    assert delivery.repository == "newicody/autodoc"
    assert delivery.event_name == "issues"
    assert delivery.action == "opened"
    assert delivery.body_digest == hashlib.sha256(body).hexdigest()


def test_webhook_rejects_invalid_signature_before_parsing() -> None:
    body, _signature = _request()
    with pytest.raises(GitHubWebhookValidationError, match="signature"):
        verify_github_webhook_delivery(
            secret="test-secret",
            signature="sha256=" + "0" * 64,
            event_name="issues",
            expected_repository="newicody/autodoc",
            delivery_id="delivery-1",
            body=body,
        )


@pytest.mark.parametrize(
    ("event_name", "delivery_id"),
    (("push", "delivery-1"), ("issues", "invalid delivery id")),
)
def test_webhook_rejects_unsupported_event_and_invalid_delivery(
    event_name: str,
    delivery_id: str,
) -> None:
    body, signature = _request()
    with pytest.raises(GitHubWebhookValidationError):
        verify_github_webhook_delivery(
            secret="test-secret",
            signature=signature,
            event_name=event_name,
            expected_repository="newicody/autodoc",
            delivery_id=delivery_id,
            body=body,
        )


def test_webhook_rejects_cross_repository_identity() -> None:
    body = json.dumps({
        "action": "opened",
        "repository": {"full_name": "someone/else"},
    }).encode()
    signature = "sha256=" + hmac.new(
        b"test-secret", body, hashlib.sha256,
    ).hexdigest()
    with pytest.raises(GitHubWebhookValidationError, match="repository"):
        verify_github_webhook_delivery(
            secret="test-secret",
            signature=signature,
            event_name="issues",
            expected_repository="newicody/autodoc",
            delivery_id="delivery-2",
            body=body,
        )


class _PostgreSqlCell:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}

    async def execute(
        self,
        operation: str,
        arguments: dict[str, object],
    ) -> dict[str, object]:
        object_ref = str(arguments.get("object_ref", ""))
        if operation == "context.object.get":
            return {"object": self.objects.get(object_ref)}
        existing = self.objects.get(object_ref)
        candidate = dict(arguments)
        if existing is not None and existing != candidate:
            raise AssertionError("immutable webhook collision")
        self.objects.setdefault(object_ref, candidate)
        return {
            "entity_ref": object_ref,
            "inserted": existing is None,
            "idempotent_replay": existing is not None,
        }


def test_authenticated_webhook_delivery_is_persisted_idempotently() -> None:
    body, signature = _request()
    delivery = verify_github_webhook_delivery(
        secret="test-secret",
        signature=signature,
        event_name="issues",
        expected_repository="newicody/autodoc",
        delivery_id="delivery-persist-1",
        body=body,
    )
    cell = _PostgreSqlCell()

    first = asyncio.run(
        persist_github_webhook_delivery_cellular(
            delivery, postgresql_client=cell,
        )
    )
    replay = asyncio.run(
        persist_github_webhook_delivery_cellular(
            delivery, postgresql_client=cell,
        )
    )

    assert first == replay == "github-webhook-delivery:delivery-persist-1"
    assert len(cell.objects) == 1
