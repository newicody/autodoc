#!/usr/bin/env python3
"""Install the declared MissiPy PostgreSQL schema using the protected runtime config."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from collections.abc import Sequence

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from context.application_configuration_0293 import load_application_configuration
from context.love_postgresql_authority_binding_0287 import (
    install_love_postgresql_schema,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-root", type=Path, default=None)
    args = parser.parse_args(argv)
    application_configuration = (
        load_application_configuration(args.config_root)
        if args.config_root is not None
        else load_application_configuration()
    )
    settings = application_configuration.manual_runtime_settings
    receipt = install_love_postgresql_schema(settings)
    print(json.dumps(receipt.to_mapping(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
