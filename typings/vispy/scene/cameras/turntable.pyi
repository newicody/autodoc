from .base_camera import BaseCamera

class TurntableCamera(BaseCamera):
    distance: float | None
    azimuth: float
    elevation: float
    roll: float

    def __init__(
        self,
        fov: float = ...,
        elevation: float = ...,
        azimuth: float = ...,
        roll: float = ...,
        distance: float | None = ...,
        translate_speed: float = ...,
        *,
        interactive: bool = ...,
        center: tuple[float, float, float] = ...,
    ) -> None: ...
