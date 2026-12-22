from .base_camera import BaseCamera

class _Rect:
    left: float
    right: float
    bottom: float
    top: float

class PanZoomCamera(BaseCamera):
    rect: _Rect
