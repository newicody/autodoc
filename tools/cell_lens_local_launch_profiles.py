#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPOSITORY_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.application_configuration_0293 import load_application_configuration  # noqa: E402

CELL_LENS_LAUNCH_PROFILES_SCHEMA = "missipy.cell_lens_local_launch_profiles.v1"


@dataclass(frozen=True, slots=True)
class CellLensLaunchProfile:
    name: str
    purpose: str
    command: tuple[str, ...]
    environment: tuple[tuple[str, str], ...] = ()
    url: str = ""
    notes: tuple[str, ...] = ()

    def to_json_dict(self) -> dict[str, object]:
        return {
            "command": list(self.command),
            "environment": {key: value for key, value in self.environment},
            "name": self.name,
            "notes": list(self.notes),
            "purpose": self.purpose,
            "url": self.url,
        }


@dataclass(frozen=True, slots=True)
class CellLensLaunchProfileBundle:
    journal_path: str
    profiles: tuple[CellLensLaunchProfile, ...]
    schema: str = CELL_LENS_LAUNCH_PROFILES_SCHEMA

    def to_json_dict(self) -> dict[str, object]:
        return {
            "journal_path": self.journal_path,
            "profiles": [profile.to_json_dict() for profile in self.profiles],
            "schema": self.schema,
        }


def detect_qt_platform(env: dict[str, str] | None = None) -> str:
    values = env if env is not None else os.environ
    if values.get("QT_QPA_PLATFORM"):
        return values["QT_QPA_PLATFORM"]
    if values.get("WAYLAND_DISPLAY"):
        return "wayland"
    if values.get("DISPLAY"):
        return "xcb"
    return "offscreen"


def build_cell_lens_launch_profiles(
    journal: Path,
    *,
    browser_port: int = 8766,
    sse_port: int = 8765,
    qt_platform: str | None = None,
    python_executable: str,
) -> CellLensLaunchProfileBundle:
    if browser_port <= 0:
        raise ValueError("browser_port must be > 0")
    if sse_port <= 0:
        raise ValueError("sse_port must be > 0")

    platform = qt_platform or detect_qt_platform()
    journal_text = str(journal)

    profiles = (
        CellLensLaunchProfile(
            name="vispy-desktop",
            purpose="Open the desktop Cell Lens viewer from the cell journal.",
            command=(
                python_executable,
                "tools/visualize_cell_population_vispy.py",
                "--journal",
                journal_text,
            ),
            environment=(
                ("PYTHONPATH", "src:."),
                ("VISPY_APP", "pyqt6"),
                ("QT_QPA_PLATFORM", platform),
            ),
            notes=(
                "Use wayland on a native Wayland session.",
                "Use xcb only when the XCB Qt platform plugin dependencies are present.",
            ),
        ),
        CellLensLaunchProfile(
            name="browser-canvas",
            purpose="Serve the local read-only browser Canvas view.",
            command=(
                python_executable,
                "tools/cell_snapshot_browser_view_server.py",
                "--journal",
                journal_text,
                "--port",
                str(browser_port),
            ),
            environment=(("PYTHONPATH", "src:."),),
            url=f"http://127.0.0.1:{browser_port}/view.html",
            notes=("The server stays running until interrupted.",),
        ),
        CellLensLaunchProfile(
            name="sse-stream",
            purpose="Serve the local read-only SSE stream.",
            command=(
                python_executable,
                "tools/cell_snapshot_sse_server.py",
                "--journal",
                journal_text,
                "--port",
                str(sse_port),
            ),
            environment=(("PYTHONPATH", "src:."),),
            url=f"http://127.0.0.1:{sse_port}/cells.sse",
            notes=("Useful for curl and EventSource checks.",),
        ),
    )

    return CellLensLaunchProfileBundle(journal_path=journal_text, profiles=profiles)


def shell_command(profile: CellLensLaunchProfile) -> str:
    env_prefix = " ".join(f"{key}={value}" for key, value in profile.environment)
    command = " ".join(profile.command)
    return f"{env_prefix} {command}".strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Print local read-only Cell Lens launch profiles.")
    parser.add_argument("--config-root", type=Path, default=None)
    parser.add_argument("--journal", type=Path, default=None)
    parser.add_argument("--python-executable", type=Path, default=None)
    parser.add_argument("--browser-port", type=int, default=8766)
    parser.add_argument("--sse-port", type=int, default=8765)
    parser.add_argument("--qt-platform", default="")
    parser.add_argument("--shell", action="store_true", help="Print shell commands instead of JSON.")
    args = parser.parse_args()
    application_configuration = (
        load_application_configuration(args.config_root)
        if args.config_root is not None
        else load_application_configuration()
    )
    paths = application_configuration.paths
    repository_root_value = str(paths.get("repository_root", "")).strip()
    journal_value = str(paths.get("cell_lens_demo_journal", "")).strip()
    python_value = str(paths.get("python_executable", "")).strip()
    if not repository_root_value or not journal_value or not python_value:
        raise ValueError(
            "paths.ini requires repository_root, cell_lens_demo_journal and "
            "python_executable"
        )
    repository_root = Path(repository_root_value).expanduser()
    if not repository_root.is_absolute():
        repository_root = _REPOSITORY_ROOT / repository_root
    journal_path = args.journal or Path(journal_value)
    journal_path = journal_path.expanduser()
    if not journal_path.is_absolute():
        journal_path = repository_root / journal_path
    python_path = args.python_executable or Path(python_value)
    python_path = python_path.expanduser()
    if not python_path.is_absolute():
        python_path = repository_root / python_path

    bundle = build_cell_lens_launch_profiles(
        journal_path,
        browser_port=args.browser_port,
        sse_port=args.sse_port,
        qt_platform=args.qt_platform or None,
        python_executable=str(python_path),
    )

    if args.shell:
        for profile in bundle.profiles:
            print(f"# {profile.name}: {profile.purpose}")
            print(shell_command(profile))
            if profile.url:
                print(f"# url: {profile.url}")
            print()
        return 0

    print(json.dumps(bundle.to_json_dict(), ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
