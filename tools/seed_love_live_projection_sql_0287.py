#!/usr/bin/env python3
"""Preview or execute the SQL-only seed required by the live projection probe."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from context.love_controlled_sql_projection_seed_0287 import (
    LoveControlledSqlProjectionSeedGate,
    build_love_controlled_sql_projection_seed_plan,
    execute_love_controlled_sql_projection_seed,
    inspect_love_controlled_sql_projection_seed,
)
from context.application_configuration_0293 import load_application_configuration
from context.love_postgresql_authority_binding_0287 import (
    open_love_postgresql_authority,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Preview or execute the deterministic SQL-only object and accepted "
            "child revision required by the first live Qdrant projection probe."
        )
    )
    parser.add_argument(
        "--config-root",
        type=Path,
        default=None,
        help="directory containing the five central INI files",
    )
    parser.add_argument(
        "--policy-decision-id",
        default="policy:love-controlled-sql-seed-preview",
    )
    parser.add_argument(
        "--operator-decision",
        choices=("approve", "reject"),
        default="reject",
    )
    parser.add_argument("--execute", action="store_true")
    parser.add_argument(
        "--allow-write",
        action="store_true",
        help="explicitly authorize the controlled SQL seed for this plan",
    )
    parser.add_argument("--confirm-plan-digest", default="")
    parser.add_argument("--format", choices=("json", "summary"), default="json")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    application_configuration = (
        load_application_configuration(args.config_root)
        if args.config_root is not None
        else load_application_configuration()
    )
    settings = application_configuration.manual_runtime_settings
    plan = build_love_controlled_sql_projection_seed_plan(
        parent_revision_ref=settings.base_revision_ref,
    )
    write_allowed = bool(args.allow_write)

    authority_binding = open_love_postgresql_authority(settings)
    try:
        readiness = inspect_love_controlled_sql_projection_seed(
            authority_binding.authority_store,
            plan,
        )
        execution = None
        if args.execute:
            gate = LoveControlledSqlProjectionSeedGate(
                policy_decision_id=args.policy_decision_id,
                operator_decision=args.operator_decision,
                allow_write=write_allowed,
                confirm_plan_digest=args.confirm_plan_digest,
            )
            execution = execute_love_controlled_sql_projection_seed(
                authority_binding.authority_store,
                plan,
                gate,
            )
        payload = {
            "plan": plan.to_mapping(),
            "readiness": readiness.to_mapping(),
            "execution": execution.to_mapping() if execution else None,
            "boundaries": {
                "execute_requested": bool(args.execute),
                "sql_seed_write_flag_allowed": write_allowed,
                "base_revision_mutated": False,
                "qdrant_client_constructed": False,
                "qdrant_write_performed": False,
                "openvino_constructed": False,
                "openvino_inference_performed": False,
                "scheduler_constructed": False,
                "authoritative_body_serialized_in_execution_receipt": False,
                "secret_value_serialized": False,
            },
        }
    finally:
        authority_binding.close()

    if args.format == "json":
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(
            " ".join(
                (
                    f"plan_digest={plan.plan_digest}",
                    f"ready={readiness.ready}",
                    f"object_state={readiness.object_state}",
                    f"revision_state={readiness.revision_state}",
                    f"execute={bool(args.execute)}",
                    f"seeded={execution is not None}",
                    "qdrant_write_performed=False",
                    "sql_remains_authority=True",
                )
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
