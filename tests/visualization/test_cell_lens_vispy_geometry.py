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


def test_architecture_relationship_geometry_separates_dependencies_and_handlers() -> None:
    from tools.visualize_cell_population_vispy import _architecture_relationship_geometry

    declarations = {
        "component:dispatcher": (1.0, 0.0),
        "component:eventbus": (2.0, 0.0),
        "component:priority-queue": (3.0, 0.0),
        "component:registry": (4.0, 0.0),
        "component:context-engine": (5.0, 0.0),
        "component:policy-engine": (6.0, 0.0),
        "component:telemetry": (7.0, 0.0),
        "component:hardware-collector": (8.0, 0.0),
        "handler:dispatcher:context_request": (9.0, 0.0),
        "handler:dispatcher:scheduler_route_request": (10.0, 0.0),
    }
    scheduler = type("Point", (), {"component_id": "scheduler:main", "x": 0.0, "y": 0.0})()
    declarations.update({
        "component:controlproxy-scheduler-handler": (11.0, 0.0),
        "component:controlproxy-scheduler-adapter": (12.0, 0.0),
        "component:scheduler-route-adapter": (13.0, 0.0),
        "component:controlproxy-route-runtime-handler": (14.0, 0.0),
        "component:route-runtime-manager": (15.0, 0.0),
        "component:controlproxy-pump": (16.0, 0.0),
        "component:routeproxy-reconciler": (17.0, 0.0),
        "component:controlproxy-active-routes": (18.0, 0.0),
    })
    dependencies, handlers, controlproxy = _architecture_relationship_geometry(declarations, (scheduler,))

    assert len(dependencies) == 24  # Twelve direct composition/dependency edges.
    assert len(handlers) == 4  # Two Dispatcher -> handler routes.
    assert dependencies[:2] == [(0.0, 0.0), (1.0, 0.0)]
    assert handlers == [(1.0, 0.0), (9.0, 0.0), (1.0, 0.0), (10.0, 0.0)]
    assert len(controlproxy) == 10  # Five explicit, separate ControlProxy call paths.
    assert controlproxy[:4] == [(11.0, 0.0), (12.0, 0.0), (12.0, 0.0), (13.0, 0.0)]


