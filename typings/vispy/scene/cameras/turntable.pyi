from .perspective import Base3DRotationCamera

class TurntableCamera(Base3DRotationCamera):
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
        **kwargs: object,
    ) -> None: ...
