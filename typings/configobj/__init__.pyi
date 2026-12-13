from typing import Any

class ConfigObj(dict[str, Any]):
    def __init__(
        self,
        infile: str | None = ...,
        *,
        encoding: str = ...,
        interpolation: bool = ...,
        list_values: bool = ...,
        file_error: bool = ...,
    ) -> None: ...
