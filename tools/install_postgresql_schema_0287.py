#!/usr/bin/env python3
"""Install the declared MissiPy PostgreSQL schema using the protected runtime config."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from context.love_manual_runtime_configuration_0287 import (
    load_manual_installed_runtime_settings,
)
from context.love_postgresql_authority_binding_0287 import (
    install_love_postgresql_schema,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=None)
    args = parser.parse_args()
    settings = load_manual_installed_runtime_settings(args.config)
    receipt = install_love_postgresql_schema(settings)
    print(json.dumps(receipt.to_mapping(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
