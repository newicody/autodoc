from typing import Any

class Node:
    name: str | None
    visible: bool
    parent: Node | None
    canvas: Any
    transform: Any

    def __init__(
        self,
        parent: Node | None = ...,
        name: str | None = ...,
        transforms: object | None = ...,
    ) -> None: ...
    def update(self) -> None: ...
    def parent_chain(self) -> list[Node]: ...
