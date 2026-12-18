#!/usr/bin/env python3
"""Run the explicit externally-managed GitHub research Scheduler service."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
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

from context.autonomous_scheduler_openrc_service_0289 import (
    build_autonomous_scheduler,
)
from context.github_research_love_openrc_scheduler_service_0287 import (
    GitHubResearchLoveOpenRcSchedulerServiceError,
    GitHubResearchLoveOpenRcServiceBundle,
)

DEFAULT_RUNTIME_CONFIG = ROOT / ".var/config/love_installed_runtime.ini"
DEFAULT_SCHEDULER_CONFIG = ROOT / "config/scheduler.ini"
DEFAULT_COMPONENTS_CONFIG = ROOT / "config/components.ini"
FACTORY_ENV = "AUTODOC_GITHUB_RESEARCH_OPENRC_SERVICE_FACTORY"
CONFIG_ENV = "AUTODOC_LOVE_INSTALLED_RUNTIME_CONFIG"


class OpenRcSchedulerServiceCliError(RuntimeError):
    """Operator-facing service bootstrap error."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factory", default=os.environ.get(FACTORY_ENV, ""))
    parser.add_argument(
        "--config",
        default=os.environ.get(CONFIG_ENV, str(DEFAULT_RUNTIME_CONFIG)),
    )
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--format", choices=("json", "summary"), default="summary")
    return parser.parse_args()


def _load_factory(reference: str) -> Callable[..., object]:
    module_name, separator, function_name = reference.partition(":")
    if not separator or not module_name.strip() or not function_name.strip():
        raise OpenRcSchedulerServiceCliError(
            f"{FACTORY_ENV} doit utiliser module:function"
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


def _build_bundle(
    args: argparse.Namespace,
    scheduler_settings: object,
    laboratory_configuration: Mapping[str, object],
    laboratory_config_digest: str,
) -> GitHubResearchLoveOpenRcServiceBundle:
    reference = str(args.factory).strip()
    if not reference:
        raise OpenRcSchedulerServiceCliError(
            f"fabrique absente: définir {FACTORY_ENV} ou --factory"
        )
    config_path = Path(args.config).expanduser().resolve()
    if not config_path.is_file():
        raise OpenRcSchedulerServiceCliError(
            f"configuration runtime introuvable: {config_path}"
        )
    factory = _load_factory(reference)
    # Build Scheduler B first. The Love foundation may register its owned
    # PostgreSQL component, but it must reuse this exact kernel and bus.
    scheduler = build_autonomous_scheduler(
        laboratory_configuration=laboratory_configuration,
        laboratory_config_digest=laboratory_config_digest,
    )
    available = {
        "scheduler": scheduler,
        "config_path": config_path,
        "environment": os.environ,
        "scheduler_settings": scheduler_settings,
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
    scheduler_settings: object,
    laboratory_configuration: Mapping[str, object],
    laboratory_config_digest: str,
) -> int:
    bundle = _build_bundle(
        args,
        scheduler_settings,
        laboratory_configuration,
        laboratory_config_digest,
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
        # The application main owns configuration loading. OpenRC only starts
        # this Python process and supervises its lifetime.
        from configobj import ConfigObj

        from context.scheduler_runtime_configuration_0287 import (
            load_scheduler_runtime_settings,
        )

        components_bytes = DEFAULT_COMPONENTS_CONFIG.read_bytes()
        components_configuration = ConfigObj(
            str(DEFAULT_COMPONENTS_CONFIG),
            encoding="utf-8",
            interpolation=False,
            list_values=True,
            file_error=True,
        )
        laboratories = components_configuration.get("laboratories")
        if not isinstance(laboratories, Mapping):
            raise TypeError("components.ini [laboratories] must be a mapping")
        scheduler_settings = load_scheduler_runtime_settings(DEFAULT_SCHEDULER_CONFIG)
        return asyncio.run(_run(
            args,
            scheduler_settings,
            components_configuration,
            hashlib.sha256(components_bytes).hexdigest(),
        ))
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
