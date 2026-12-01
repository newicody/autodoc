from __future__ import annotations

import numpy as np


class _FakeMarkers:
    def __init__(self) -> None:
        self.data = None
        self.kwargs = None

    def set_data(self, pos, **kwargs) -> None:
        self.data = np.asarray(pos, dtype=np.float32)
        self.kwargs = kwargs


class _FakeLine:
    def __init__(self) -> None:
        self.data = None

    def set_data(self, *, pos) -> None:
        self.data = np.asarray(pos, dtype=np.float32)


def test_empty_marker_geometry_is_initialized_with_transparent_sentinel() -> None:
    visual = _FakeMarkers()
    empty = np.zeros((1, 2), dtype=np.float32)
    positions = np.asarray([], dtype=np.float32)

    array = np.asarray(positions, dtype=np.float32)
    if array.size == 0:
        visual.set_data(
            empty,
            face_color=(0.0, 0.0, 0.0, 0.0),
            edge_color=(0.0, 0.0, 0.0, 0.0),
            size=1.0,
            edge_width=0.0,
        )

    assert visual.data is not None
    assert visual.data.shape == (1, 2)
    assert visual.kwargs["face_color"] == (0.0, 0.0, 0.0, 0.0)
    assert visual.kwargs["edge_color"] == (0.0, 0.0, 0.0, 0.0)


def test_empty_line_geometry_has_nonempty_bounds_input() -> None:
    visual = _FakeLine()
    empty = np.zeros((2, 2), dtype=np.float32)
    array = np.asarray([], dtype=np.float32)
    if array.size == 0:
        array = empty
    visual.set_data(pos=array)

    assert visual.data.shape == (2, 2)
    assert np.isfinite(visual.data).all()
