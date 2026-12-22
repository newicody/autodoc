"""Shared, transport-independent ControlProxy route path helpers."""
from __future__ import annotations

from pathlib import Path


def route_dir_for_handle(runtime_root: Path | str, route_handle: str) -> Path:
    """Return routes/<route_handle> after rejecting path traversal."""
    if not isinstance(route_handle, str) or not route_handle:
        raise ValueError("route handle must be a non-empty string")
    if "/" in route_handle or "\\" in route_handle or ".." in route_handle:
        raise ValueError("route handle must not contain path traversal")
    return Path(runtime_root) / "routes" / route_handle
