#!/usr/bin/env python3
"""Run the explicit externally-managed GitHub research Scheduler service."""

from __future__ import annotations

import argparse
import asyncio
import inspect
import json
import os
import signal
import sys
from collections.abc import Callable, Mapping
from importlib import import_module
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = ROOT / "src"
for _path in (str(SRC_ROOT), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from context.application_configuration_0293 import ApplicationConfiguration
from context.autonomous_scheduler_openrc_service_0289 import (
    build_autonomous_scheduler,
)
from context.github_research_love_openrc_scheduler_service_0287 import (
    GitHubResearchLoveOpenRcSchedulerServiceError,
    GitHubResearchLoveOpenRcServiceBundle,
)


class OpenRcSchedulerServiceCliError(RuntimeError):
    """Operator-facing service bootstrap error."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factory", default="")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--format", choices=("json", "summary"), default="summary")
    return parser.parse_args()


def _load_factory(reference: str) -> Callable[..., object]:
    module_name, separator, function_name = reference.partition(":")
    if not separator or not module_name.strip() or not function_name.strip():
        raise OpenRcSchedulerServiceCliError(
            "github_research_love_service.factories.service doit utiliser module:function"
        )
    try:
        module = import_module(module_name.strip())
    except Exception as exc:
        raise OpenRcSchedulerServiceCliError(
            f"impossible d'importer la fabrique {module_name.strip()}"
        ) from exc
    factory = getattr(module, function_name.strip(), None)
    if factory is None or not callable(factory):
        raise OpenRcSchedulerServiceCliError(
            "la fabrique OpenRC configurée n'est pas callable"
        )
    return factory


def _supported_keywords(
    factory: Callable[..., object],
    available: Mapping[str, object],
) -> Mapping[str, object]:
    try:
        signature = inspect.signature(factory)
    except (TypeError, ValueError):
        return available
    if any(
        value.kind is inspect.Parameter.VAR_KEYWORD
        for value in signature.parameters.values()
    ):
        return available
    supported = {
        name
        for name, value in signature.parameters.items()
        if value.kind
        in {
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        }
    }
    return {name: value for name, value in available.items() if name in supported}


def _configured_runtime_environment(
    application_configuration: ApplicationConfiguration,
    source: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Pass only OS bootstrap and secret values named by the central config."""
    available = os.environ if source is None else source
    allowed = {
        "PATH",
        "HOME",
        "USER",
        "LOGNAME",
        "XDG_CONFIG_HOME",
        "GH_CONFIG_DIR",
        "GH_HOST",
        "GH_TOKEN",
        "GITHUB_TOKEN",
    }
    pending: list[object] = [application_configuration.components]
    while pending:
        current = pending.pop()
        if not isinstance(current, Mapping):
            continue
        for key, value in current.items():
            if key in {"token_env", "api_key_env"} and isinstance(value, str):
                secret_name = value.strip()
                if secret_name:
                    allowed.add(secret_name)
            if isinstance(value, Mapping):
                pending.append(value)
    return {
        name: available[name]
        for name in allowed
        if name in available
    }


def _build_bundle(
    args: argparse.Namespace,
    application_configuration: ApplicationConfiguration,
) -> GitHubResearchLoveOpenRcServiceBundle:
    config = application_configuration.components
    service = config.get("github_research_love_service", {})
    factories = service.get("factories", {}) if isinstance(service, Mapping) else {}
    reference = str(args.factory or factories.get("service", "")).strip()
    if not reference:
        raise OpenRcSchedulerServiceCliError(
            "fabrique absente dans config/components.ini "
            "[github_research_love_service] [factories] service (ou --factory)"
        )
    factory = _load_factory(reference)
    # Build Scheduler B first. The Love foundation may register its owned
    # PostgreSQL component, but it must reuse this exact kernel and bus.
    scheduler = build_autonomous_scheduler(
        application_configuration=application_configuration,
    )
    available = {
        "scheduler": scheduler,
        "application_configuration": application_configuration,
        "environment": _configured_runtime_environment(application_configuration),
        "scheduler_settings": application_configuration.scheduler,
    }
    supported = _supported_keywords(factory, available)
    if "scheduler_settings" not in supported:
        raise OpenRcSchedulerServiceCliError(
            "la fabrique doit accepter scheduler_settings pour appliquer scheduler.ini"
        )
    bundle = factory(**supported)
    if not isinstance(bundle, GitHubResearchLoveOpenRcServiceBundle):
        raise OpenRcSchedulerServiceCliError(
            "la fabrique doit retourner GitHubResearchLoveOpenRcServiceBundle"
        )
    return bundle


def _install_signal_handlers(stop_event: asyncio.Event) -> None:
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(signum, stop_event.set)
        except (NotImplementedError, RuntimeError):
            signal.signal(signum, lambda _signum, _frame: stop_event.set())


def _emit(payload: Mapping[str, object], *, output_format: str) -> None:
    if output_format == "json":
        print(json.dumps(dict(payload), indent=2, sort_keys=True))
        return
    print(
        "openrc_scheduler_service_status="
        f"{payload.get('status', 'ready')} "
        f"service_ref={payload.get('service_ref', '-')} "
        f"scheduler_ref={payload.get('scheduler_ref', '-')} "
        f"ticks={payload.get('tick_count', 0)} "
        f"running_after={payload.get('running_after', False)}"
    )


async def _run(
    args: argparse.Namespace,
    application_configuration: ApplicationConfiguration,
) -> int:
    bundle = _build_bundle(
        args,
        application_configuration,
    )
    payload: Mapping[str, object]
    if args.check:
        payload = {
            "status": "ready",
            **dict(bundle.to_mapping()),
        }
    else:
        stop_event = asyncio.Event()
        _install_signal_handlers(stop_event)
        receipt = await bundle.service.run(stop_event)
        payload = dict(receipt.to_mapping())

    close_errors = await bundle.close()
    if close_errors:
        print(
            "openrc scheduler backend close errors: " + ",".join(close_errors),
            file=sys.stderr,
        )
        return 3
    _emit(payload, output_format=args.format)
    return 0


def main() -> int:
    args = parse_args()
    try:
        # The application main owns all ConfigObj loading. OpenRC only starts
        # this Python process and supervises its lifetime.
        from context.application_configuration_0293 import (
            load_application_configuration,
        )

        application_configuration = load_application_configuration()
        return asyncio.run(_run(args, application_configuration))
    except (
        GitHubResearchLoveOpenRcSchedulerServiceError,
        OpenRcSchedulerServiceCliError,
        ValueError,
        TypeError,
        OSError,
    ) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
