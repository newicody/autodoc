from collections.abc import Sequence
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from vispy.scene.node import Node
from vispy.visuals.line.line import LineVisual
from vispy.visuals.markers import MarkersVisual
from vispy.visuals.mesh import MeshVisual
from vispy.visuals.rectangle import RectangleVisual
from vispy.visuals.text.text import TextVisual

_ColorLike = str | Sequence[float] | NDArray[np.generic]
_ArrayLike = NDArray[np.generic] | Sequence[float] | Sequence[Sequence[float]]


class VisualNode(Node):
    @property
    def visible(self) -> bool: ...
    @visible.setter
    def visible(self, value: bool) -> None: ...


class Text(VisualNode, TextVisual):
    def __init__(
        self,
        text: str | None = None,
        color: _ColorLike = "black",
        bold: bool = False,
        italic: bool = False,
        face: str = "OpenSans",
        font_size: float = 12,
        line_height: float = 1.1,
        pos: _ArrayLike = (0.0, 0.0, 0.0),
        rotation: float = 0.0,
        anchor_x: Literal["left", "center", "right"] = "center",
        anchor_y: Literal["top", "center", "bottom", "baseline"] = "center",
        method: str = "cpu",
        font_manager: object | None = None,
        depth_test: bool = False,
        *,
        parent: Node | None = None,
        name: str | None = None,
    ) -> None: ...


class Markers(VisualNode, MarkersVisual):
    def __init__(
        self,
        scaling: str = "fixed",
        alpha: float = 1.0,
        antialias: float = 1.0,
        spherical: bool = False,
        light_color: _ColorLike = "white",
        light_position: Sequence[float] = (1.0, -1.0, 1.0),
        light_ambient: float = 0.3,
        method: Literal["points", "instanced"] = "points",
        *,
        symbol: str = "o",
        parent: Node | None = None,
        name: str | None = None,
    ) -> None: ...

    def set_data(
        self,
        pos: _ArrayLike | None = None,
        size: float | NDArray[np.generic] | Sequence[float] = 10.0,
        edge_width: float | NDArray[np.generic] | Sequence[float] | None = None,
        edge_width_rel: float | NDArray[np.generic] | Sequence[float] | None = None,
        edge_color: _ColorLike = "black",
        face_color: _ColorLike = "white",
        symbol: str | Sequence[str] = "o",
    ) -> None: ...


class Line(VisualNode, LineVisual):
    def __init__(
        self,
        pos: _ArrayLike | None = None,
        color: _ColorLike = (0.5, 0.5, 0.5, 1.0),
        width: float = 1.0,
        connect: str | Sequence[int] = "strip",
        method: str = "gl",
        antialias: bool = False,
        line_caps: tuple[str, str] = ("round", "round"),
        *,
        parent: Node | None = None,
        name: str | None = None,
    ) -> None: ...


class Rectangle(VisualNode, RectangleVisual):
    def __init__(
        self,
        center: Sequence[float] | None = None,
        color: _ColorLike = "black",
        border_color: _ColorLike | None = None,
        border_width: float = 1.0,
        height: float = 1.0,
        width: float = 1.0,
        radius: float | Sequence[float] = 0.0,
        *,
        parent: Node | None = None,
        name: str | None = None,
    ) -> None: ...


class Mesh(VisualNode, MeshVisual):
    def __init__(
        self,
        vertices: _ArrayLike | None = None,
        faces: _ArrayLike | None = None,
        vertex_colors: _ArrayLike | None = None,
        face_colors: _ArrayLike | None = None,
        color: _ColorLike = (0.5, 0.5, 1.0, 1.0),
        vertex_values: _ArrayLike | None = None,
        meshdata: object | None = None,
        shading: Literal["flat", "smooth"] | None = None,
        mode: str = "triangles",
        *,
        parent: Node | None = None,
        name: str | None = None,
    ) -> None: ...

    def set_data(
        self,
        vertices: _ArrayLike | None = None,
        faces: _ArrayLike | None = None,
        vertex_colors: _ArrayLike | None = None,
        face_colors: _ArrayLike | None = None,
        color: _ColorLike | None = None,
        vertex_values: _ArrayLike | None = None,
        meshdata: object | None = None,
    ) -> None: ...
