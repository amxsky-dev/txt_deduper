import os
from typing import Iterator, Optional

from parsers.encoding_utils import detect_encoding


class TextParser:
    """纯文本读写。读取时自动探测编码（UTF-8 / UTF-16 / GB18030 回退），输出统一使用 LF 换行。"""

    def __init__(self, file_path: str, encoding: Optional[str] = None):
        self.file_path = file_path
        if encoding is None and os.path.isfile(file_path):
            encoding = detect_encoding(file_path)
        self.encoding = encoding or 'utf-8'

    def read_lines(self) -> Iterator[str]:
        with open(self.file_path, 'r', encoding=self.encoding) as f:
            for line in f:
                yield line.rstrip('\n')

    def write_lines(self, lines: Iterator[str]) -> None:
        with open(self.file_path, 'w', encoding=self.encoding, newline='') as f:
            for line in lines:
                f.write(f"{line}\n")
