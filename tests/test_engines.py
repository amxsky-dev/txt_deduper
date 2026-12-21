import pytest

from core.engine_memory import MemoryEngine
from core.engine_stream import StreamEngine
from core.line_utils import is_blank, line_key


def test_line_key_and_blank():
    assert line_key("  hello \t") == "hello"
    assert is_blank("   ")
    assert not is_blank(" x ")


def test_memory_preserves_blank_lines_and_strips_for_comparison():
    lines = ['hello', '', '  hello  ', 'world', 'world', '   ']
    kept, removed = MemoryEngine.deduplicate_single(lines)
    assert kept == ['hello', '', 'world', '   ']
    assert removed == ['  hello  ', 'world']


def test_memory_keep_last():
    kept, removed = MemoryEngine.deduplicate_single(['a', 'b', 'a'], keep_first=False)
    assert kept == ['b', 'a']
    assert removed == ['a']


def test_memory_keep_last_with_blank_lines():
    kept, removed = MemoryEngine.deduplicate_single(['a', '', 'b', 'a', ''], keep_first=False)
    assert kept == ['', 'b', 'a', '']
    assert removed == ['a']


def test_common_lines_ignore_blank_and_strip():
    common, only1, only2 = MemoryEngine.get_common_lines(
        ['a', ' b ', '', '   ', 'c'], ['a', 'b', 'd', ' ']
    )
    assert common == {'a', 'b'}
    assert only1 == {'c'}
    assert only2 == {'d'}


def test_against_reference_keeps_blank_lines():
    kept, removed = MemoryEngine.deduplicate_against_reference(
        ['a', '', ' b ', 'c', '   '], ['a', 'b', '   ']
    )
    assert kept == ['', 'c', '   ']
    assert removed == ['a', ' b ']


def test_find_duplicates():
    dups = MemoryEngine.find_duplicates(['a', '', 'a', ' b', 'b', '  ', ' a '])
    assert dups == {'a': [1, 3, 7], 'b': [4, 5]}


def test_stream_matches_memory_semantics(tmp_path):
    content = "hello\n\n  hello  \nworld\nworld\n"
    src = tmp_path / "in.txt"
    src.write_text(content, encoding="utf-8")
    out = tmp_path / "out.txt"

    kept, removed = StreamEngine.deduplicate_single(str(src), str(out))
    assert (kept, removed) == (2, 2)
    assert out.read_text(encoding="utf-8") == "hello\n\nworld\n"
    assert not (tmp_path / "out.txt.part").exists()

    mem_kept, mem_removed = MemoryEngine.deduplicate_single(content.splitlines())
    assert len([l for l in mem_kept if l.strip()]) == kept
    assert len(mem_removed) == removed


def test_stream_gbk_input_preserves_encoding(tmp_path):
    src = tmp_path / "gbk.txt"
    src.write_bytes("你好\n世界\n你好\n".encode("gbk"))
    out = tmp_path / "gbk_out.txt"

    kept, removed = StreamEngine.deduplicate_single(str(src), str(out))
    assert (kept, removed) == (2, 1)
    assert out.read_bytes() == "你好\n世界\n".encode("gbk")


def test_stream_cleans_temp_file_on_error(tmp_path, monkeypatch):
    src = tmp_path / "in.txt"
    src.write_text("a\nb\n", encoding="utf-8")
    out = tmp_path / "out.txt"

    calls = {"n": 0}
    original = StreamEngine._hash_line

    def boom(key):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("boom")
        return original(key)

    monkeypatch.setattr(StreamEngine, "_hash_line", staticmethod(boom))
    with pytest.raises(RuntimeError):
        StreamEngine.deduplicate_single(str(src), str(out))
    assert not (tmp_path / "out.txt.part").exists()
    assert not out.exists()
