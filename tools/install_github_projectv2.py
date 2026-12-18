#!/usr/bin/env python3
"""Interactive installer for the ProjectV2 fields and views declared by Autodoc.

This is deliberately separate from install_github_projects_bundle.py:
it changes ProjectV2 configuration only, never repository files, workflows,
secrets, permissions, or GitHub Actions settings.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_CONFIG = _ROOT / "templates" / "github" / "projects-repository" / "projectv2_views.json"
_RECONCILER = _ROOT / "templates" / "github" / "projects-repository" / "scripts" / "reconcile_projectv2_configuration.py"
_TOKEN_ENV = "AUTODOC_PROJECT_TOKEN"


def _run_reconciler(
    *,
    config: Path,
    token: str,
    execute: bool,
    digest: str = "",
    gh_command: str = "gh",
    token_env: str = _TOKEN_ENV,
) -> subprocess.CompletedProcess[str]:
    env = {
        name: os.environ[name]
        for name in ("PATH", "HOME", "XDG_CONFIG_HOME", "GH_HOST")
        if name in os.environ
    }
    env[token_env] = token
    arguments = [
        sys.executable,
        str(_RECONCILER),
        "--config",
        str(config),
        "--format",
        "json",
        "--gh-command",
        gh_command,
        "--token-env",
        token_env,
    ]
    if execute:
        arguments.extend(
            [
                "--execute",
                "--allow-remote-mutation",
                "--allow-project-configuration",
                "--confirm-plan-digest",
                digest,
            ]
        )
    return subprocess.run(
        arguments,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


def _read_plan(result: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "ProjectV2 planning failed"
        raise RuntimeError(detail)
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("ProjectV2 reconciler returned invalid JSON") from exc
    if not isinstance(payload, dict):
        raise TypeError("ProjectV2 reconciler returned an invalid plan")
    return payload


def _summary(plan: dict[str, Any]) -> None:
    project_value = plan.get("project")
    project = project_value if isinstance(project_value, dict) else {}
    print(f"Projet : {project.get('owner', '?')} / #{project.get('number', '?')}")
    print(f"Plan valide : {'oui' if plan.get('valid') else 'non'}")
    print(f"Champs à créer : {len(plan.get('missing_fields', []))}")
    print(f"Vues à créer : {len(plan.get('missing_views', []))}")
    print(f"Options de champs divergentes : {len(plan.get('field_option_drift', []))}")
    print(f"Digest du plan : {plan.get('plan_digest', '')}")
    for item in plan.get("issues", []):
        print(f"Problème : {item}")
    for item in plan.get("manual_layout_steps", []):
        print(f"Action manuelle : {item}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Installer les champs et vues ProjectV2 déclarés dans Autodoc."
    )
    parser.add_argument("--config", type=Path, default=_DEFAULT_CONFIG)
    parser.add_argument("--token-env", default=_TOKEN_ENV)
    parser.add_argument("--gh-command", default="gh")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(sys.argv[1:] if argv is None else argv)
    if not _RECONCILER.is_file():
        print(f"Réconciliateur introuvable : {_RECONCILER}", file=sys.stderr)
        return 2
    token = os.environ.get(args.token_env, "").strip()
    if not token:
        token = getpass.getpass(
            f"Jeton GitHub ({args.token_env}, accès au ProjectV2 déclaré) : "
        ).strip()
    if not token:
        print("Aucun jeton fourni ; aucune modification.", file=sys.stderr)
        return 2
    try:
        preview = _read_plan(
            _run_reconciler(
                config=args.config,
                token=token,
                execute=False,
                gh_command=args.gh_command,
                token_env=args.token_env,
            )
        )
        _summary(preview)
        if not preview.get("valid"):
            print("Plan invalide ; aucune modification.")
            return 2
        if not preview.get("missing_fields") and not preview.get("missing_views"):
            print("ProjectV2 est déjà conforme ; aucune modification nécessaire.")
            return 0
        digest = str(preview.get("plan_digest") or "")
        if not digest:
            raise RuntimeError("plan digest is missing")
        confirmation = input(
            f"Taper INSTALLER {digest} pour créer les champs et vues manquants : "
        ).strip()
        if confirmation != f"INSTALLER {digest}":
            print("Installation annulée ; aucune modification distante.")
            return 0
        applied_result = _run_reconciler(
            config=args.config,
            token=token,
            execute=True,
            digest=digest,
            gh_command=args.gh_command,
            token_env=args.token_env,
        )
        applied = _read_plan(applied_result)
        _summary(applied)
        if not applied.get("valid"):
            print("La réconciliation s'est terminée avec des écarts.", file=sys.stderr)
            return 2
        print(
            "ProjectV2 réconcilié. Les réglages de présentation signalés "
            "comme manuels restent à effectuer dans GitHub."
        )
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"installation error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
