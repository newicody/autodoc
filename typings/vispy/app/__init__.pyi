from collections.abc import Callable

from .canvas import Canvas, KeyEvent, MouseEvent

class Timer:
    def __init__(
        self,
        interval: float | str = ...,
        connect: Callable[..., object] | None = ...,
        iterations: int = ...,
        start: bool = ...,
        app: object | None = ...,
    ) -> None: ...
    def start(self, interval: float | None = ..., iterations: int | None = ...) -> None: ...
    def stop(self) -> None: ...

def run() -> None: ...

__all__ = ["Canvas", "KeyEvent", "MouseEvent", "Timer", "run"]
