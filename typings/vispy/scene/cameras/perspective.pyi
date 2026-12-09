from .base_camera import BaseCamera

class PerspectiveCamera(BaseCamera):
    scale_factor: float
    def __init__(
        self,
        fov: float = ...,
        scale_factor: float | None = ...,
        center: tuple[float, float, float] | None = ...,
        **kwargs: object,
    ) -> None: ...

class Base3DRotationCamera(PerspectiveCamera):
    distance: float | None
    def __init__(self, fov: float = ..., **kwargs: object) -> None: ...
