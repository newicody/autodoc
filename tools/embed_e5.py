#!/usr/bin/env python3
"""Run the E5 CLI using the configured model path unless explicitly overridden."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for _path in (str(SRC), str(ROOT)):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from context.application_configuration_0293 import load_application_configuration  # noqa: E402
from inference.e5_cli import main as _e5_main  # noqa: E402


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--config-root", type=Path, default=None)
    config_args, remaining = parser.parse_known_args(arguments)

    model_is_explicit = any(
        item == "--model-dir" or item.startswith("--model-dir=")
        for item in remaining
    )
    if not model_is_explicit:
        application_configuration = (
            load_application_configuration(config_args.config_root)
            if config_args.config_root is not None
            else load_application_configuration()
        )
        model_dir = application_configuration.manual_runtime_settings.openvino.model_dir
        remaining[0:0] = ["--model-dir", str(model_dir)]

    return _e5_main(remaining)


if __name__ == "__main__":
    raise SystemExit(main())
