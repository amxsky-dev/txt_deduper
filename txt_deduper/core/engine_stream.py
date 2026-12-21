import hashlib
import os
from typing import Optional, Tuple

from core.line_utils import line_key
from parsers.encoding_utils import detect_encoding


class StreamEngine:
    """适用于无法完全放入内存的大文件：边读边哈希，写入临时文件后原子替换。

    比较规则与 MemoryEngine 完全一致（core.line_utils）：忽略首尾空白，空行原样保留。
    行内容使用 blake2b 固定摘要，不受进程哈希随机化影响，碰撞概率可忽略。
    """

    @staticmethod
    def _hash_line(key: str) -> bytes:
        return hashlib.blake2b(key.encode('utf-8'), digest_size=16).digest()

    @staticmethod
    def deduplicate_single(file_path: str, output_path: str, encoding: Optional[str] = None) -> Tuple[int, int]:
        """
        边读边写，仅在内存中维护行摘要集合。
        先写入 output_path + '.part'，全部完成后再原子替换为目标文件，避免中断留下半成品。
        返回 (保留行数, 移除行数)；空行保留且不计入保留/移除计数。
        """
        if encoding is None:
            encoding = detect_encoding(file_path)

        tmp_path = f"{output_path}.part"
        seen_hashes = set()
        kept_count = 0
        removed_count = 0

        try:
            with open(file_path, 'r', encoding=encoding) as f_in, \
                 open(tmp_path, 'w', encoding=encoding, newline='') as f_out:
                for line in f_in:
                    key = line_key(line)
                    if not key:
                        # 空行原样保留，不参与去重
                        f_out.write(line if line.endswith('\n') else line + '\n')
                        continue

                    line_hash = StreamEngine._hash_line(key)
                    if line_hash not in seen_hashes:
                        seen_hashes.add(line_hash)
                        f_out.write(line if line.endswith('\n') else line + '\n')
                        kept_count += 1
                    else:
                        removed_count += 1
            os.replace(tmp_path, output_path)
        except BaseException:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise

        return kept_count, removed_count
