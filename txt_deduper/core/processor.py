from __future__ import annotations

import csv
import io
import os
from collections import Counter
from typing import List, Optional, Tuple

from core.engine_memory import MemoryEngine
from core.engine_stream import StreamEngine
from parsers import LineParser, TableParser
from parsers.text_parser import TextParser

TABULAR_EXTS = ('.csv', '.xlsx', '.xls')
RICH_EXTS = ('.pdf', '.docx')
TEXT_EXTS = ('.txt', '.log', '.md')


def ensure_txt(path: str) -> str:
    return os.path.splitext(path)[0] + '.txt'


def ensure_parent_dir(path: str) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)


class FileProcessor:
    """根据文件后缀决定如何解析与调度去重引擎。

    输出格式约定：
    - 表格单文件去重、表格与表格之间的对比/清理/合并：保留原格式（.xls 写出为 .xlsx）
    - PDF / DOCX：强制导出为 TXT
    - 纯文本之间：保留各自扩展名；混合格式或涉及富文本时降级为 TXT
    """

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.ext = os.path.splitext(file_path)[1].lower()

    @property
    def is_tabular(self) -> bool:
        return self.ext in TABULAR_EXTS

    @property
    def is_rich(self) -> bool:
        return self.ext in RICH_EXTS

    # ---------- 输出路径解析（CLI 与处理器共用，保证覆盖确认与实际写入一致） ----------

    def resolve_single_output(self, output_path: str) -> str:
        if self.ext in RICH_EXTS:
            return ensure_txt(output_path)
        if self.ext == '.xls':
            return os.path.splitext(output_path)[0] + '.xlsx'
        return output_path

    def resolve_cross_output(self, output_path: str, other_path: str) -> str:
        other_ext = os.path.splitext(other_path)[1].lower()
        if self.ext in TABULAR_EXTS and other_ext in TABULAR_EXTS:
            if self.ext == '.xls':
                return os.path.splitext(output_path)[0] + '.xlsx'
            return output_path
        if self.ext in TEXT_EXTS and other_ext in TEXT_EXTS:
            return output_path
        return ensure_txt(output_path)

    def resolve_merge_output(self, other_path: str, output_path: str) -> str:
        other_ext = os.path.splitext(other_path)[1].lower()
        if self.ext in TABULAR_EXTS and other_ext in TABULAR_EXTS:
            ext = os.path.splitext(output_path)[1].lower()
            if ext in TABULAR_EXTS:
                target_ext = '.xlsx' if ext == '.xls' else ext
            else:
                target_ext = '.xlsx' if self.ext == '.xls' else self.ext
            return os.path.splitext(output_path)[0] + target_ext
        return ensure_txt(output_path)

    # ---------- 单文件去重 ----------

    def probe_tabular_header(self) -> Tuple[bool, List[str]]:
        """探测表格首行是否为表头，供 CLI 与用户确认。"""
        from parsers.tabular_parser import TabularParser
        return TabularParser(self.file_path).probe_header()

    def process_dedupe(self, output_path: str, subset_cols: Optional[List[str]] = None,
                       use_stream: bool = False, has_header: Optional[bool] = None) -> str:
        """单文件去重，返回实际输出路径。"""
        print(f"\n🚀 开始处理: {self.file_path}")
        actual_output = self.resolve_single_output(output_path)
        ensure_parent_dir(actual_output)

        if self.is_tabular:
            self._dedupe_tabular(actual_output, subset_cols, has_header)
        elif self.is_rich:
            self._dedupe_rich(actual_output)
        else:
            self._dedupe_text(actual_output, use_stream)
        return actual_output

    def _dedupe_tabular(self, output_path: str, subset_cols: Optional[List[str]],
                        has_header: Optional[bool]) -> None:
        from core.tabular_engine import TabularEngine
        from parsers.tabular_parser import TabularParser

        parser: TableParser = TabularParser(self.file_path)
        df = parser.read_dataframe(has_header=has_header)
        if parser.has_header:
            print(f"🧾 使用表头: {', '.join(parser.header_values)}")
        else:
            print("🧾 未检测到表头，所有行按数据行处理（列序号从 0 开始）。")

        old_len = len(df)
        df, header_dup_count = parser.drop_repeated_header_rows(df)
        deduped_df = TabularEngine.deduplicate(df, subset_cols=subset_cols)
        new_len = len(deduped_df)
        removed_df = df[~df.index.isin(deduped_df.index)]

        actual_output = parser.write_dataframe(deduped_df, output_path)
        print(f"✅ 处理完成，输出至 {actual_output}。原数据行数: {old_len}, 去重后: {new_len}, 移除: {old_len - new_len}")
        if len(removed_df) > 0:
            print("🗑️ 被移除的重复内容预览：")
            print(removed_df.head(10).to_string(index=False))
            if len(removed_df) > 10:
                print(f"  ... 还有 {len(removed_df) - 10} 行未显示")
        if header_dup_count > 0:
            print(f"🧾 另外移除了 {header_dup_count} 行重复的表头行")

    def _dedupe_rich(self, output_path: str) -> None:
        from parsers.rich_text_parser import RichTextParser

        parser = RichTextParser(self.file_path)
        lines = self._read_all(parser)
        kept, removed = MemoryEngine.deduplicate_single(lines)
        writer = TextParser(output_path, encoding='utf-8')
        writer.write_lines(kept)
        print(f"✅ 已提取文本并去重，原格式未保留。输出至 {output_path}")
        print(f"📊 保留段落/行: {len(kept)}, 移除重复: {len(removed)}")

    def _dedupe_text(self, output_path: str, use_stream: bool) -> None:
        if use_stream:
            print("🌊 采用大文件流式处理模式...")
            kept, removed = StreamEngine.deduplicate_single(self.file_path, output_path)
            print(f"✅ 流式处理完成，输出至 {output_path}。保留: {kept}, 移除: {removed}")
        else:
            parser: LineParser = TextParser(self.file_path)
            lines = self._read_all(parser)
            kept, removed = MemoryEngine.deduplicate_single(lines)
            parser.file_path = output_path
            parser.write_lines(kept)
            print(f"✅ 处理完成，输出至 {output_path}。保留: {len(kept)}, 移除: {len(removed)}")

    # ---------- 纯文本行视图（跨格式对比/合并的公共基础） ----------

    @staticmethod
    def _read_all(parser: LineParser) -> List[str]:
        return list(parser.read_lines())

    def get_all_lines(self) -> List[str]:
        """把任意支持的文件转成纯文本行（表格按 CSV 记录序列化并保留表头）。"""
        if self.is_tabular:
            from parsers.tabular_parser import TabularParser

            print(f"ℹ️  以纯文本模式读取表格文件 {self.file_path}（每行一条 CSV 记录）。")
            parser = TabularParser(self.file_path)
            df = parser.read_dataframe()
            return self._dataframe_to_lines(df, parser.has_header)
        if self.is_rich:
            from parsers.rich_text_parser import RichTextParser

            return self._read_all(RichTextParser(self.file_path))
        return self._read_all(TextParser(self.file_path))

    @staticmethod
    def _dataframe_to_lines(df: pd.DataFrame, has_header: bool) -> List[str]:
        """将 DataFrame 序列化为 CSV 记录行，正确处理字段内换行与引号。"""
        buffer = io.StringIO()
        df.to_csv(buffer, index=False, header=has_header, lineterminator='\n')
        buffer.seek(0)
        lines: List[str] = []
        for record in csv.reader(buffer):
            if not record:
                continue
            out = io.StringIO()
            csv.writer(out, lineterminator='').writerow(record)
            lines.append(out.getvalue())
        return lines

    def save_all_lines(self, lines: List[str], output_path: str) -> str:
        """将纯文本行按 UTF-8 写出，返回实际输出路径。"""
        ensure_parent_dir(output_path)
        writer: LineParser = TextParser(output_path, encoding='utf-8')
        writer.write_lines(lines)
        return output_path

    def _tabular_row_keys(self) -> Tuple[List[str], dict, List[str]]:
        """读取表格并返回 (每行规范化键列表, 键->展示文本, 表头列表)。"""
        from parsers.tabular_parser import TabularParser

        parser = TabularParser(self.file_path)
        df = parser.read_dataframe()
        # 数据区中夹带的重复表头行不算有效数据行
        df, _ = parser.drop_repeated_header_rows(df)
        keys: List[str] = []
        display = {}
        if not df.empty:
            for row in df.astype(str).itertuples(index=False, name=None):
                key = '\x1f'.join(row)
                keys.append(key)
                display.setdefault(key, ', '.join(row))
        header = parser.header_values if parser.has_header else []
        return keys, display, header

    # ---------- 双文件对比 ----------

    def compare_with(self, other_file_path: str) -> None:
        """查看两个文件间的共同重复（两个都是表格时按 DataFrame 数据行比较）。"""
        other_processor = FileProcessor(other_file_path)
        if self.is_tabular and other_processor.is_tabular:
            self._compare_tabular(other_processor)
            return

        lines1 = self.get_all_lines()
        lines2 = other_processor.get_all_lines()
        common, only1, only2 = MemoryEngine.get_common_lines(lines1, lines2)

        print("\n📊 比较结果：")
        print(f"  - 文件1 独有行数: {len(only1)}")
        print(f"  - 文件2 独有行数: {len(only2)}")
        print(f"  - 共同重复行数: {len(common)}")
        if common:
            counter = Counter(l.strip() for l in lines1 if l.strip())
            counter.update(l.strip() for l in lines2 if l.strip())
            top = sorted(common, key=lambda x: (-counter[x], x))[:10]
            print(f"\n🔍 找到 {len(common)} 行重复内容（按出现次数排序）：")
            for line in top:
                suffix = '...' if len(line) > 80 else ''
                print(f"  - [{counter[line]} 次] {line[:80]}{suffix}")
            if len(common) > 10:
                print(f"  ... 还有 {len(common) - 10} 行未显示")

    def _compare_tabular(self, other_processor: 'FileProcessor') -> None:
        keys1, display1, header1 = self._tabular_row_keys()
        keys2, display2, header2 = other_processor._tabular_row_keys()

        counter = Counter(keys1)
        counter.update(keys2)
        set1, set2 = set(keys1), set(keys2)
        common = set1 & set2
        only1 = set1 - set2
        only2 = set2 - set1

        print(f"\n📄 文件1 表头: {', '.join(header1) if header1 else '无'} | 数据行: {len(keys1)}")
        print(f"📄 文件2 表头: {', '.join(header2) if header2 else '无'} | 数据行: {len(keys2)}")
        print("\n📊 比较结果（表格按数据行比较）：")
        print(f"  - 文件1 独有行数: {len(only1)}")
        print(f"  - 文件2 独有行数: {len(only2)}")
        print(f"  - 共同重复行数: {len(common)}")
        if common:
            display = {**display1, **display2}
            top = sorted(common, key=lambda k: (-counter[k], k))[:10]
            print(f"\n🔍 找到 {len(common)} 行重复内容（按出现次数排序）：")
            for key in top:
                text = display.get(key, key)
                suffix = '...' if len(text) > 100 else ''
                print(f"  - [{counter[key]} 次] {text[:100]}{suffix}")
            if len(common) > 10:
                print(f"  ... 还有 {len(common) - 10} 行未显示")

    # ---------- 跨文件清理 ----------

    def clean_against(self, other_file_path: str, clean_self: bool = True, clean_other: bool = False,
                      out1: Optional[str] = None, out2: Optional[str] = None) -> None:
        """清理重复关系，可双向。表格与表格之间保留原格式，其余情况输出 TXT。"""
        if os.path.abspath(self.file_path) == os.path.abspath(other_file_path):
            raise ValueError("源文件与参考文件相同，无法执行互相清理。")

        other_processor = FileProcessor(other_file_path)
        if self.is_tabular and other_processor.is_tabular:
            self._clean_tabular(other_processor, clean_self, clean_other, out1, out2)
            return

        lines1 = self.get_all_lines()
        lines2 = other_processor.get_all_lines()

        if clean_self and out1:
            target = self.resolve_cross_output(out1, other_file_path)
            print("\n🧹 正在清理文件1（删除与文件2重复的行）...")
            kept1, removed1 = MemoryEngine.deduplicate_against_reference(lines1, lines2)
            actual_out1 = self.save_all_lines(kept1, target)
            print(f"✅ 文件1清理完成，输出至 {actual_out1}。保留: {len(kept1)}, 删除重复: {len(removed1)}")

        if clean_other and out2:
            target = other_processor.resolve_cross_output(out2, self.file_path)
            print("\n🧹 正在清理文件2（删除与文件1重复的行）...")
            kept2, removed2 = MemoryEngine.deduplicate_against_reference(lines2, lines1)
            actual_out2 = other_processor.save_all_lines(kept2, target)
            print(f"✅ 文件2清理完成，输出至 {actual_out2}。保留: {len(kept2)}, 删除重复: {len(removed2)}")

    def _clean_tabular(self, other_processor: 'FileProcessor', clean_self: bool, clean_other: bool,
                       out1: Optional[str], out2: Optional[str]) -> None:
        if clean_self and out1:
            target = self.resolve_cross_output(out1, other_processor.file_path)
            print("\n🧹 正在清理文件1（删除与文件2重复的数据行）...")
            kept_df, removed_count, actual_out = self._clean_tabular_one(other_processor, target)
            print(f"✅ 文件1清理完成，输出至 {actual_out}。保留: {len(kept_df)} 行, 删除重复: {removed_count} 行")

        if clean_other and out2:
            target = other_processor.resolve_cross_output(out2, self.file_path)
            print("\n🧹 正在清理文件2（删除与文件1重复的数据行）...")
            kept_df, removed_count, actual_out = other_processor._clean_tabular_one(self, target)
            print(f"✅ 文件2清理完成，输出至 {actual_out}。保留: {len(kept_df)} 行, 删除重复: {removed_count} 行")

    def _clean_tabular_one(self, other_processor: 'FileProcessor', target: str) -> Tuple[pd.DataFrame, int, str]:
        from parsers.tabular_parser import TabularParser

        parser: TableParser = TabularParser(self.file_path)
        df = parser.read_dataframe()
        ref_keys, _, _ = other_processor._tabular_row_keys()
        ref_set = set(ref_keys)

        if df.empty:
            kept_df = df
            removed_count = 0
        else:
            row_keys = df.astype(str).apply(lambda row: '\x1f'.join(row), axis=1)
            mask = row_keys.isin(ref_set)
            removed_count = int(mask.sum())
            kept_df = df[~mask].reset_index(drop=True)

        actual_out = parser.write_dataframe(kept_df, target)
        return kept_df, removed_count, actual_out

    # ---------- 合并 ----------

    def merge_with(self, other_file_path: str, output_path: str, remove_duplicates: bool = True) -> str:
        """合并两个文件。表格与表格合并保留表格格式，其余输出 TXT。返回实际输出路径。"""
        other_processor = FileProcessor(other_file_path)
        target = self.resolve_merge_output(other_file_path, output_path)

        if self.is_tabular and other_processor.is_tabular:
            return self._merge_tabular(other_processor, target, remove_duplicates)

        print(f"\n🔄 正在合并文件: {self.file_path} 和 {other_file_path}")
        lines1 = self.get_all_lines()
        lines2 = other_processor.get_all_lines()
        merged_lines = lines1 + lines2
        if remove_duplicates:
            kept, removed = MemoryEngine.deduplicate_single(merged_lines)
            actual_out = self.save_all_lines(kept, target)
            print(f"✅ 合并且去重完成！输出文件: {actual_out}")
            print(f"📊 最终行数: {len(kept)}, 合并过程中移除重复: {len(removed)}")
        else:
            actual_out = self.save_all_lines(merged_lines, target)
            print(f"✅ 直接合并完成(不去重)！输出文件: {actual_out}")
            print(f"📊 总行数: {len(merged_lines)}")
        return actual_out

    def _merge_tabular(self, other_processor: 'FileProcessor', target: str, remove_duplicates: bool) -> str:
        import pandas as pd
        from parsers.tabular_parser import TabularParser

        print(f"\n🔄 正在合并表格: {self.file_path} 和 {other_processor.file_path}")
        parser1 = TabularParser(self.file_path)
        parser2 = TabularParser(other_processor.file_path)
        df1 = parser1.read_dataframe()
        df2 = parser2.read_dataframe()

        print(f"📄 文件1 表头: {', '.join(parser1.header_values) if parser1.has_header else '无'}")
        print(f"📄 文件2 表头: {', '.join(parser2.header_values) if parser2.has_header else '无'}")

        n1, n2 = df1.shape[1], df2.shape[1]
        if n1 != n2:
            raise ValueError(f"两份表格列数不一致（{n1} 列 vs {n2} 列），无法合并。")

        if parser1.has_header and parser2.has_header and list(df1.columns) != list(df2.columns):
            print(f"⚠️ 两份表格表头不一致，按列位置对齐并使用文件1的表头: {', '.join(map(str, df1.columns))}")
        elif parser1.has_header and not parser2.has_header:
            print("ℹ️ 文件2无表头，按列位置对齐到文件1的表头。")
        elif not parser1.has_header and parser2.has_header:
            print("ℹ️ 文件1无表头，合并结果不带表头。")

        df2.columns = df1.columns
        merged = pd.concat([df1, df2], ignore_index=True)
        has_header = parser1.has_header
        before = len(merged)

        if remove_duplicates:
            removed_header = 0
            if has_header:
                merged, removed_header = TabularParser.remove_header_like_rows(merged, parser1.header_values)
            merged = merged.drop_duplicates(keep='first').reset_index(drop=True)

        writer: TableParser = TabularParser(target)
        writer.has_header = has_header
        writer.encoding = parser1.encoding
        actual_out = writer.write_dataframe(merged)

        if remove_duplicates:
            print(f"✅ 合并且去重完成！输出文件: {actual_out}")
            print(f"📊 最终行数: {len(merged)}, 合并过程中移除重复: {before - len(merged)}")
            if removed_header:
                print(f"🧾 其中重复的表头行: {removed_header}")
        else:
            print(f"✅ 直接合并完成(不去重)！输出文件: {actual_out}")
            print(f"📊 总行数: {len(merged)}")
        return actual_out
