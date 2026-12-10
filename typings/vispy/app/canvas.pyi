from vispy.util.event import EmitterGroup, Event, EventEmitter

class KeyEvent(Event): ...

class MouseEvent(Event): ...

class _CanvasEvents(EmitterGroup):
    resize: EventEmitter
    draw: EventEmitter
    mouse_press: EventEmitter
    mouse_double_click: EventEmitter
    mouse_release: EventEmitter
    mouse_move: EventEmitter
    mouse_wheel: EventEmitter
    key_press: EventEmitter
    key_release: EventEmitter
    touch: EventEmitter
    stylus: EventEmitter

class Canvas:
    events: _CanvasEvents
    size: tuple[int, int]
    physical_size: tuple[int, int]
    def update(self) -> None: ...
    def show(self) -> None: ...
