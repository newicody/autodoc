from vispy.util.event import EmitterGroup, EventEmitter

class _CanvasEvents(EmitterGroup):
    resize: EventEmitter
    mouse_press: EventEmitter
    mouse_wheel: EventEmitter
    mouse_move: EventEmitter
    mouse_release: EventEmitter
    key_press: EventEmitter

class Canvas:
    events: _CanvasEvents
