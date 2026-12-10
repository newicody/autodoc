from vispy.util.event import EmitterGroup, Event

class KeyEvent(Event): ...

class MouseEvent(Event): ...

class _CanvasEvents(EmitterGroup):
    resize: Event
    draw: Event
    mouse_press: Event
    mouse_double_click: Event
    mouse_release: Event
    mouse_move: Event
    mouse_wheel: Event
    key_press: Event
    key_release: Event
    touch: Event
    stylus: Event

class Canvas:
    events: _CanvasEvents
    size: tuple[int, int]
    physical_size: tuple[int, int]
    def update(self) -> None: ...
    def show(self) -> None: ...
