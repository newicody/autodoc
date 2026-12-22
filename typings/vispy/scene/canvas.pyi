from typing import Any

from vispy.app.canvas import Canvas
from vispy.scene.node import Node

class _CentralWidget:
    def add_view(self, *args: Any, **kwargs: Any) -> Any: ...

class SceneCanvas(Canvas):
    scene: Node
    central_widget: _CentralWidget
    title: str

    def __init__(
        self,
        title: str = ...,
        size: tuple[int, int] = ...,
        position: tuple[int, int] | None = ...,
        **kwargs: Any,
    ) -> None: ...
    def update(self, node: Node | None = ...) -> None: ...
    def render(
        self,
        region: tuple[int, int, int, int] | None = ...,
        size: tuple[int, int] | None = ...,
        bgcolor: object | None = ...,
        crop: object | None = ...,
        alpha: bool = ...,
    ) -> object: ...
