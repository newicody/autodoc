from __future__ import annotations

import sys
from pathlib import Path

_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from tools.run_autonomous_scheduler_openrc_0289 import main as run_scheduler_main  # noqa: E402


def main() -> int:
    """Delegate the application entry point to the canonical Scheduler B runner."""
    return run_scheduler_main()


if __name__ == "__main__":
    raise SystemExit(main())
