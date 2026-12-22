from vispy.scene.node import Node

class BaseCamera(Node):
    interactive: bool
    center: tuple[float, float, float]
    fov: float

    def set_range(
        self,
        x: tuple[float, float] | None = ...,
        y: tuple[float, float] | None = ...,
        z: tuple[float, float] | None = ...,
        margin: float = ...,
    ) -> None: ...
