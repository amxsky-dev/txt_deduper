from typing import Any, Iterator, Optional, Protocol


class LineParser(Protocol):
    """按行读写文本的解析器协议。"""

    def read_lines(self) -> Iterator[str]:
        ...

    def write_lines(self, lines: Iterator[str]) -> None:
        ...


class TableParser(Protocol):
    """读写表格 DataFrame 的解析器协议（用 Any 避免在协议层引入 pandas 依赖）。"""

    def read_dataframe(self, has_header: Optional[bool] = None) -> Any:
        ...

    def write_dataframe(self, df: Any, file_path: Optional[str] = None) -> str:
        ...
