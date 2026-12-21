from typing import Dict, Iterable, Iterator, List, Set, Tuple

from core.line_utils import is_blank, line_key


class MemoryEngine:
    """基于内存的快速去重引擎，适用于能全部加载进内存的纯文本文件。

    比较规则见 core.line_utils：忽略首尾空白，空行原样保留且不算重复。
    """

    @staticmethod
    def deduplicate_single(lines: Iterable[str], keep_first: bool = True) -> Tuple[List[str], List[str]]:
        """
        单文件去重
        返回: (保留的行列表, 删除的重复行列表)
        """
        all_lines = list(lines)
        kept: List[str] = []
        removed: List[str] = []

        if keep_first:
            seen: Set[str] = set()
            for line in all_lines:
                key = line_key(line)
                if not key:
                    kept.append(line)
                elif key not in seen:
                    seen.add(key)
                    kept.append(line)
                else:
                    removed.append(line)
            return kept, removed

        # 保留最后出现的行：记录每个键最后一次出现的位置
        last_index: Dict[str, int] = {}
        for i, line in enumerate(all_lines):
            key = line_key(line)
            if key:
                last_index[key] = i
        for i, line in enumerate(all_lines):
            key = line_key(line)
            if not key or last_index[key] == i:
                kept.append(line)
            else:
                removed.append(line)
        return kept, removed

    @staticmethod
    def get_common_lines(lines1: Iterable[str], lines2: Iterable[str]) -> Tuple[Set[str], Set[str], Set[str]]:
        """
        找出共同行
        返回: (两者都有的行, 仅1有的行, 仅2有的行)，均为规范化后的键，忽略空行
        """
        set1 = {line_key(l) for l in lines1 if not is_blank(l)}
        set2 = {line_key(l) for l in lines2 if not is_blank(l)}
        return set1 & set2, set1 - set2, set2 - set1

    @staticmethod
    def deduplicate_against_reference(source_lines: Iterable[str], ref_lines: Iterable[str]) -> Tuple[List[str], List[str]]:
        """
        参照参考文件进行去重：删除 source 中在 ref 里出现过的行（忽略首尾空白）
        返回: (保留的行, 删除的行)，空行始终保留
        """
        ref_set = {line_key(l) for l in ref_lines if not is_blank(l)}
        kept: List[str] = []
        removed: List[str] = []
        for line in source_lines:
            key = line_key(line)
            if not key or key not in ref_set:
                kept.append(line)
            else:
                removed.append(line)
        return kept, removed

    @staticmethod
    def find_duplicates(lines: Iterable[str]) -> Dict[str, List[int]]:
        """
        查找重复行，返回 {规范化后的内容: [1 起始的行号列表]}，仅包含出现次数 > 1 的行。
        空行不计入重复。
        """
        positions: Dict[str, List[int]] = {}
        for i, line in enumerate(lines, 1):
            key = line_key(line)
            if key:
                positions.setdefault(key, []).append(i)
        return {k: v for k, v in positions.items() if len(v) > 1}
