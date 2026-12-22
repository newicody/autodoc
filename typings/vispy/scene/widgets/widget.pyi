from typing import Any

from vispy.scene.node import Node

class Widget(Node):
    size: tuple[float, float]
    pos: tuple[float, float]

    def add_view(self, *args: Any, **kwargs: Any) -> ViewBox: ...
    def remove_widget(self, widget: Widget) -> None: ...

from .viewbox import ViewBox
