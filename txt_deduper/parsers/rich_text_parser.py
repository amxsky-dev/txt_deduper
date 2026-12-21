from typing import Iterator, List

from docx import Document
import fitz  # PyMuPDF


def _join_wrapped_lines(lines: List[str]) -> str:
    """把 PDF 同一文本块内被硬换行拆开的行重新拼成段落。

    英文/数字断行处补一个空格，中文直接拼接；句末标点后不额外加空格。
    """
    result = ''
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if not result:
            result = line
            continue
        prev = result[-1]
        if prev.isascii() and prev.isalnum() and line[0].isascii() and line[0].isalnum():
            result += ' ' + line
        else:
            result += line
    return result


class RichTextParser:
    """PDF / DOCX 文本抽取器：PDF 按文本块重组段落，DOCX 同时抽取段落与表格行。"""

    def __init__(self, file_path: str):
        self.file_path = file_path
        self._is_pdf = self.file_path.lower().endswith('.pdf')

    def read_lines(self) -> Iterator[str]:
        if self._is_pdf:
            yield from self._read_pdf()
        else:
            yield from self._read_docx()

    def _read_pdf(self) -> Iterator[str]:
        doc = fitz.open(self.file_path)
        try:
            for page in doc:
                blocks = page.get_text("blocks")
                # 按版面从上到下、从左到右排序
                blocks.sort(key=lambda b: (round(b[1]), round(b[0])))
                for block in blocks:
                    if len(block) >= 7 and block[6] != 0:
                        continue  # 跳过图片块
                    paragraph = _join_wrapped_lines(block[4].split('\n'))
                    if paragraph:
                        yield paragraph
        finally:
            doc.close()

    def _read_docx(self) -> Iterator[str]:
        doc = Document(self.file_path)
        for para in doc.paragraphs:
            stripped = para.text.strip()
            if stripped:
                yield stripped
        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip().replace('\n', ' ') for cell in row.cells]
                line = '\t'.join(cells).strip()
                if line:
                    yield line

    # 富文本强制转存 txt，不需要 write_lines 保存回 pdf/docx，而是直接交由 TextParser 去保存为 txt。
    def write_lines(self, lines: Iterator[str]) -> None:
        raise NotImplementedError("Rich text will be exported to TXT directly. Do not use write_lines here.")
