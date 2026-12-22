from collections.abc import Callable

class Event:
    handled: bool

class EventEmitter:
    def connect(self, callback: Callable[..., object]) -> object: ...

class EmitterGroup(EventEmitter):
    resize: EventEmitter
    mouse_press: EventEmitter
    mouse_wheel: EventEmitter
    mouse_move: EventEmitter
    mouse_release: EventEmitter
    key_press: EventEmitter
    def __getattr__(self, name: str) -> EventEmitter: ...
