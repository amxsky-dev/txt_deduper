import pytest

pytest.importorskip("docx")
pytest.importorskip("fitz")

from docx import Document
import fitz

from core.processor import FileProcessor
from parsers.rich_text_parser import _join_wrapped_lines


def test_join_wrapped_lines():
    assert _join_wrapped_lines(["中文第一行", "中文第二行"]) == "中文第一行中文第二行"
    assert _join_wrapped_lines(["hello", "world"]) == "hello world"
    assert _join_wrapped_lines(["第一句。", "第二句。"]) == "第一句。第二句。"
    assert _join_wrapped_lines(["", "  ", "abc"]) == "abc"


def test_docx_paragraphs_and_tables_deduped_to_txt(tmp_path):
    doc = Document()
    doc.add_paragraph("标题")
    doc.add_paragraph("正文一")
    doc.add_paragraph("正文一")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "k1"
    table.cell(0, 1).text = "v1"
    table.cell(1, 0).text = "k2"
    table.cell(1, 1).text = "v2"
    src = tmp_path / "in.docx"
    doc.save(src)
    out = tmp_path / "out.docx"

    actual = FileProcessor(str(src)).process_dedupe(str(out))
    assert actual == str(tmp_path / "out.txt")
    lines = (tmp_path / "out.txt").read_text(encoding="utf-8").splitlines()
    assert lines == ["标题", "正文一", "k1\tv1", "k2\tv2"]


def test_pdf_text_deduped_to_txt(tmp_path):
    doc = fitz.open()
    page1 = doc.new_page()
    page1.insert_text((72, 72), "hello pdf")
    page2 = doc.new_page()
    page2.insert_text((72, 72), "hello pdf")
    src = tmp_path / "in.pdf"
    doc.save(src)
    doc.close()
    out = tmp_path / "out.pdf"

    actual = FileProcessor(str(src)).process_dedupe(str(out))
    assert actual == str(tmp_path / "out.txt")
    lines = (tmp_path / "out.txt").read_text(encoding="utf-8").splitlines()
    assert lines == ["hello pdf"]
