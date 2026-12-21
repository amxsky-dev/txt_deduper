import os

import pytest

from core.processor import FileProcessor, ensure_txt
from cli.utils import normalize_input_path, parse_subset_cols, get_output_path


def test_single_text_dedupe_preserves_blank_lines(tmp_path):
    src = tmp_path / "in.txt"
    src.write_text("hello\n\nworld\nhello\n", encoding="utf-8")
    out = tmp_path / "out.txt"

    actual = FileProcessor(str(src)).process_dedupe(str(out))
    assert actual == str(out)
    assert out.read_text(encoding="utf-8") == "hello\n\nworld\n"


def test_stream_option_consistent_with_memory(tmp_path):
    src = tmp_path / "in.txt"
    src.write_text("hello\n\n  hello  \nworld\nhello\n", encoding="utf-8")
    out_mem = tmp_path / "mem.txt"
    out_stream = tmp_path / "stream.txt"

    FileProcessor(str(src)).process_dedupe(str(out_mem))
    FileProcessor(str(src)).process_dedupe(str(out_stream), use_stream=True)
    assert out_mem.read_bytes() == out_stream.read_bytes()


def test_two_file_clean_text_keeps_txt(tmp_path):
    f1 = tmp_path / "a.txt"
    f2 = tmp_path / "b.txt"
    f1.write_text("a\nb\n\n", encoding="utf-8")
    f2.write_text("b\nc\n", encoding="utf-8")

    processor = FileProcessor(str(f1))
    out = processor.resolve_cross_output(str(tmp_path / "a_clean.txt"), str(f2))
    assert out.endswith(".txt")
    processor.clean_against(str(f2), clean_self=True, clean_other=False, out1=out)
    assert (tmp_path / "a_clean.txt").read_text(encoding="utf-8") == "a\n\n"


def test_two_file_clean_both_directions_text(tmp_path):
    f1 = tmp_path / "a.md"
    f2 = tmp_path / "b.md"
    f1.write_text("a\nb\n", encoding="utf-8")
    f2.write_text("b\nc\n", encoding="utf-8")

    p1 = FileProcessor(str(f1))
    p2 = FileProcessor(str(f2))
    out1 = p1.resolve_cross_output(str(tmp_path / "a_clean.md"), str(f2))
    out2 = p2.resolve_cross_output(str(tmp_path / "b_clean.md"), str(f1))
    p1.clean_against(str(f2), clean_self=True, clean_other=True, out1=out1, out2=out2)
    assert (tmp_path / "a_clean.md").read_text(encoding="utf-8") == "a\n"
    assert (tmp_path / "b_clean.md").read_text(encoding="utf-8") == "c\n"


def test_clean_against_same_file_raises(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x\ny\n", encoding="utf-8")
    with pytest.raises(ValueError):
        FileProcessor(str(f)).clean_against(str(f), clean_self=True, out1=str(tmp_path / "o.txt"))


def test_merge_text(tmp_path):
    f1 = tmp_path / "a.txt"
    f2 = tmp_path / "b.txt"
    f1.write_text("a\nb\n", encoding="utf-8")
    f2.write_text("b\nc\n", encoding="utf-8")
    out = tmp_path / "merged.txt"

    FileProcessor(str(f1)).merge_with(str(f2), str(out), remove_duplicates=True)
    assert out.read_text(encoding="utf-8") == "a\nb\nc\n"


def test_merge_output_path_forces_txt_for_non_tabular(tmp_path):
    f1 = tmp_path / "a.txt"
    f2 = tmp_path / "b.txt"
    f1.write_text("a\n", encoding="utf-8")
    f2.write_text("b\n", encoding="utf-8")
    out = tmp_path / "merged.md"

    actual = FileProcessor(str(f1)).merge_with(str(f2), str(out), remove_duplicates=False)
    assert actual == ensure_txt(str(out))
    assert (tmp_path / "merged.txt").exists()
    assert not out.exists()


def test_compare_text_orders_by_frequency(tmp_path, capsys):
    f1 = tmp_path / "a.txt"
    f2 = tmp_path / "b.txt"
    f1.write_text("x\nx\ny\n", encoding="utf-8")
    f2.write_text("x\ny\nz\n", encoding="utf-8")

    FileProcessor(str(f1)).compare_with(str(f2))
    out = capsys.readouterr().out
    assert "共同重复行数: 2" in out
    assert out.index("[3 次] x") < out.index("[2 次] y")


def test_resolve_paths(tmp_path):
    p_csv = FileProcessor(str(tmp_path / "a.csv"))
    p_xls = FileProcessor(str(tmp_path / "a.xls"))
    p_pdf = FileProcessor(str(tmp_path / "a.pdf"))

    assert p_csv.resolve_single_output(str(tmp_path / "a_去重后.csv")).endswith(".csv")
    assert p_xls.resolve_single_output(str(tmp_path / "a_去重后.xls")).endswith(".xlsx")
    assert p_pdf.resolve_single_output(str(tmp_path / "a_去重后.pdf")).endswith(".txt")

    p_txt = FileProcessor(str(tmp_path / "a.txt"))
    assert p_txt.resolve_cross_output(str(tmp_path / "a_去重后.txt"), str(tmp_path / "b.pdf")).endswith(".txt")
    assert p_txt.resolve_cross_output(str(tmp_path / "a_去重后.txt"), str(tmp_path / "b.txt")).endswith(".txt")
    assert p_pdf.resolve_merge_output(str(tmp_path / "b.txt"), str(tmp_path / "m.pdf")).endswith(".txt")
    assert p_csv.resolve_merge_output(str(tmp_path / "b.xlsx"), str(tmp_path / "m")).endswith(".csv")


def test_cli_utils(tmp_path):
    p = tmp_path / "a b.txt"
    p.write_text("x", encoding="utf-8")
    assert normalize_input_path(f'"{p}"') == str(p)
    assert normalize_input_path(f"'{p}'") == str(p)
    assert normalize_input_path(f"  {p}  ") == str(p)

    assert parse_subset_cols(" id , name ") == ["id", "name"]
    assert parse_subset_cols("id，name") == ["id", "name"]
    assert parse_subset_cols("   ") is None
    assert get_output_path(os.path.join("dir", "data.csv")) == os.path.join("dir", "data_去重后.csv")
