import pytest

pytest.importorskip("pandas")
import pandas as pd

from core.processor import FileProcessor


def test_single_dedupe_csv_with_header(tmp_path):
    src = tmp_path / "data.csv"
    src.write_text("id,name\n1,alice\n2,bob\n1,alice\n", encoding="utf-8")
    out = tmp_path / "out.csv"

    actual = FileProcessor(str(src)).process_dedupe(str(out))
    assert actual == str(out)
    assert out.read_text(encoding="utf-8") == "id,name\n1,alice\n2,bob\n"


def test_repeated_header_rows_removed(tmp_path):
    src = tmp_path / "h.csv"
    src.write_text("id,name\n1,alice\nid,name\n2,bob\nid,name\n", encoding="utf-8")
    out = tmp_path / "out.csv"

    FileProcessor(str(src)).process_dedupe(str(out))
    assert out.read_text(encoding="utf-8") == "id,name\n1,alice\n2,bob\n"


def test_headerless_numeric_csv(tmp_path):
    src = tmp_path / "n.csv"
    src.write_text("1,alice\n2,bob\n1,alice\n", encoding="utf-8")
    out = tmp_path / "out.csv"

    FileProcessor(str(src)).process_dedupe(str(out))
    assert out.read_text(encoding="utf-8") == "1,alice\n2,bob\n"


def test_explicit_has_header_false(tmp_path):
    src = tmp_path / "h.csv"
    src.write_text("id,name\n1,alice\nid,name\n2,bob\n", encoding="utf-8")
    out = tmp_path / "out.csv"

    FileProcessor(str(src)).process_dedupe(str(out), has_header=False)
    assert out.read_text(encoding="utf-8") == "id,name\n1,alice\n2,bob\n"


def test_probe_header(tmp_path):
    with_header = tmp_path / "w.csv"
    with_header.write_text("id,name\n1,alice\n", encoding="utf-8")
    without_header = tmp_path / "wo.csv"
    without_header.write_text("1,alice\n2,bob\n", encoding="utf-8")

    assert FileProcessor(str(with_header)).probe_tabular_header() == (True, ["id", "name"])
    assert FileProcessor(str(without_header)).probe_tabular_header() == (False, [])


def test_subset_cols_by_name(tmp_path):
    src = tmp_path / "s.csv"
    src.write_text("id,name\n1,alice\n1,alicia\n2,bob\n", encoding="utf-8")
    out = tmp_path / "out.csv"

    FileProcessor(str(src)).process_dedupe(str(out), subset_cols=["id"])
    assert out.read_text(encoding="utf-8") == "id,name\n1,alice\n2,bob\n"


def test_subset_cols_by_index_headerless(tmp_path):
    src = tmp_path / "i.csv"
    src.write_text("1,alice\n1,alicia\n2,bob\n", encoding="utf-8")
    out = tmp_path / "out.csv"

    FileProcessor(str(src)).process_dedupe(str(out), subset_cols=["0"])
    assert out.read_text(encoding="utf-8") == "1,alice\n2,bob\n"


def test_invalid_subset_col_falls_back_to_full_row(tmp_path):
    src = tmp_path / "s.csv"
    src.write_text("id,name\n1,alice\n1,alicia\n", encoding="utf-8")
    out = tmp_path / "out.csv"

    FileProcessor(str(src)).process_dedupe(str(out), subset_cols=["missing"])
    assert out.read_text(encoding="utf-8") == "id,name\n1,alice\n1,alicia\n"


def test_gbk_csv_and_leading_zeros_preserved(tmp_path):
    src = tmp_path / "gbk.csv"
    src.write_bytes("编号,姓名\n001,张三\n002,李四\n001,张三\n".encode("gbk"))
    out = tmp_path / "out.csv"

    FileProcessor(str(src)).process_dedupe(str(out))
    assert out.read_bytes() == "编号,姓名\n001,张三\n002,李四\n".encode("gbk")


def test_xlsx_dedupe_roundtrip(tmp_path):
    pytest.importorskip("openpyxl")
    src = tmp_path / "data.xlsx"
    pd.DataFrame({"id": [1, 2, 1], "name": ["alice", "bob", "alice"]}).to_excel(src, index=False)
    out = tmp_path / "out.xlsx"

    FileProcessor(str(src)).process_dedupe(str(out))
    result = pd.read_excel(out)
    assert list(result.columns) == ["id", "name"]
    assert result.values.tolist() == [[1, "alice"], [2, "bob"]]


def test_two_file_clean_and_merge_keep_csv_format(tmp_path):
    f1 = tmp_path / "a.csv"
    f2 = tmp_path / "b.csv"
    f1.write_text("id,name\n1,alice\n2,bob\n", encoding="utf-8")
    f2.write_text("id,name\n2,bob\n3,carol\n", encoding="utf-8")

    p1 = FileProcessor(str(f1))
    out1 = p1.resolve_cross_output(str(tmp_path / "a_clean.csv"), str(f2))
    assert out1.endswith(".csv")
    p1.clean_against(str(f2), clean_self=True, clean_other=False, out1=out1)
    assert (tmp_path / "a_clean.csv").read_text(encoding="utf-8") == "id,name\n1,alice\n"

    merged = tmp_path / "merged.csv"
    actual = p1.merge_with(str(f2), str(merged), remove_duplicates=True)
    assert actual == str(merged)
    assert merged.read_text(encoding="utf-8") == "id,name\n1,alice\n2,bob\n3,carol\n"


def test_two_file_clean_both_directions_csv(tmp_path):
    f1 = tmp_path / "a.csv"
    f2 = tmp_path / "b.csv"
    f1.write_text("id,name\n1,alice\n2,bob\n", encoding="utf-8")
    f2.write_text("id,name\n2,bob\n3,carol\n", encoding="utf-8")

    p1 = FileProcessor(str(f1))
    p2 = FileProcessor(str(f2))
    out1 = str(tmp_path / "a_clean.csv")
    out2 = str(tmp_path / "b_clean.csv")
    p1.clean_against(str(f2), clean_self=True, clean_other=True, out1=out1, out2=out2)
    assert (tmp_path / "a_clean.csv").read_text(encoding="utf-8") == "id,name\n1,alice\n"
    assert (tmp_path / "b_clean.csv").read_text(encoding="utf-8") == "id,name\n3,carol\n"


def test_compare_tabular(tmp_path, capsys):
    f1 = tmp_path / "a.csv"
    f2 = tmp_path / "b.csv"
    f1.write_text("id,name\n1,alice\n2,bob\n", encoding="utf-8")
    f2.write_text("id,name\n2,bob\n3,carol\n", encoding="utf-8")

    FileProcessor(str(f1)).compare_with(str(f2))
    out = capsys.readouterr().out
    assert "共同重复行数: 1" in out
    assert "文件1 独有行数: 1" in out
    assert "文件2 独有行数: 1" in out


def test_merge_tabular_headerless_with_header(tmp_path):
    f1 = tmp_path / "a.csv"
    f2 = tmp_path / "b.csv"
    f1.write_text("1,alice\n2,bob\n", encoding="utf-8")
    f2.write_text("id,name\n2,bob\n3,carol\n", encoding="utf-8")
    merged = tmp_path / "merged.csv"

    FileProcessor(str(f1)).merge_with(str(f2), str(merged), remove_duplicates=True)
    assert merged.read_text(encoding="utf-8") == "1,alice\n2,bob\n3,carol\n"


def test_merge_tabular_column_mismatch_raises(tmp_path):
    f1 = tmp_path / "a.csv"
    f2 = tmp_path / "b.csv"
    f1.write_text("id,name\n1,alice\n", encoding="utf-8")
    f2.write_text("id,name,age\n1,alice,20\n", encoding="utf-8")

    with pytest.raises(ValueError):
        FileProcessor(str(f1)).merge_with(str(f2), str(tmp_path / "m.csv"))


def test_merge_tabular_to_xlsx(tmp_path):
    pytest.importorskip("openpyxl")
    f1 = tmp_path / "a.csv"
    f2 = tmp_path / "b.csv"
    f1.write_text("id,name\n1,alice\n", encoding="utf-8")
    f2.write_text("id,name\n2,bob\n", encoding="utf-8")
    out = tmp_path / "merged.xlsx"

    actual = FileProcessor(str(f1)).merge_with(str(f2), str(out), remove_duplicates=True)
    assert actual == str(out)
    result = pd.read_excel(out)
    assert result.values.tolist() == [[1, "alice"], [2, "bob"]]
