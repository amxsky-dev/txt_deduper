from parsers.encoding_utils import detect_encoding
from parsers.text_parser import TextParser


def test_detect_encoding_utf8_gbk_bom(tmp_path):
    utf8 = tmp_path / "u.txt"
    utf8.write_bytes("中文".encode("utf-8"))
    gbk = tmp_path / "g.txt"
    gbk.write_bytes("中文".encode("gbk"))
    bom = tmp_path / "b.txt"
    bom.write_bytes(b"\xef\xbb\xbf" + "中文".encode("utf-8"))
    utf16 = tmp_path / "w.txt"
    utf16.write_bytes("中文".encode("utf-16"))

    assert detect_encoding(str(utf8)) == "utf-8"
    assert detect_encoding(str(gbk)) == "gb18030"
    assert detect_encoding(str(bom)) == "utf-8-sig"
    assert detect_encoding(str(utf16)) == "utf-16"


def test_text_parser_reads_gbk_and_normalizes_newlines(tmp_path):
    src = tmp_path / "gbk.txt"
    src.write_bytes("第一行\r\n第二行\r\n".encode("gbk"))
    parser = TextParser(str(src))
    assert list(parser.read_lines()) == ["第一行", "第二行"]

    out = tmp_path / "out.txt"
    parser.file_path = str(out)
    parser.write_lines(["第一行", "第二行"])
    assert out.read_bytes() == "第一行\n第二行\n".encode("gbk")


def test_text_parser_reads_utf8_bom_without_bom_in_first_line(tmp_path):
    src = tmp_path / "bom.txt"
    src.write_bytes(b"\xef\xbb\xbf" + "hello\nworld\n".encode("utf-8"))
    parser = TextParser(str(src))
    assert list(parser.read_lines()) == ["hello", "world"]
