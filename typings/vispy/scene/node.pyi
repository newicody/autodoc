from typing import Any

class Node:
    name: str | None
    parent: Node | None
    canvas: Any

    @property
    def visible(self) -> bool: ...
    @visible.setter
    def visible(self, value: bool) -> None: ...

    @property
    def transform(self) -> Any: ...
    @transform.setter
    def transform(self, value: Any) -> None: ...

    def __init__(
        self,
        parent: Node | None = ...,
        name: str | None = ...,
        transforms: object | None = ...,
    ) -> None: ...
    def update(self) -> None: ...
    def parent_chain(self) -> list[Node]: ...
