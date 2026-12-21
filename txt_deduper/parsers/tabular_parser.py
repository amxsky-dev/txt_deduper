import os
from typing import Iterator, List, Optional, Tuple

import pandas as pd

from parsers.encoding_utils import detect_encoding


class TabularParser:
    """CSV / Excel 表格读写。

    - CSV 读取时自动探测编码（UTF-8 / GB18030 回退），单元格一律按字符串读取以保留原始格式（如 001）。
    - 表头可自动探测，也可由调用方通过 has_header 显式指定。
    - 写出时保留读取到的表头设置与编码；.xls 不支持写回，会自动改写为 .xlsx。
    """

    TABULAR_EXTS = ('.csv', '.xlsx', '.xls')

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.ext = os.path.splitext(file_path)[1].lower()
        self.encoding = 'utf-8'
        self.has_header = False
        self.header_values: List[str] = []

    @property
    def is_csv(self) -> bool:
        return self.ext == '.csv'

    # ---------- 读取 ----------

    def _read_raw(self) -> pd.DataFrame:
        if self.is_csv:
            self.encoding = detect_encoding(self.file_path)
            try:
                return pd.read_csv(
                    self.file_path,
                    encoding=self.encoding,
                    header=None,
                    dtype=str,
                    keep_default_na=False,
                )
            except pd.errors.EmptyDataError:
                return pd.DataFrame()
        return pd.read_excel(self.file_path, header=None)

    @staticmethod
    def _looks_numeric(value: str) -> bool:
        text = str(value).strip()
        if not text:
            return False
        try:
            float(text)
        except ValueError:
            return False
        return True

    @classmethod
    def detect_header(cls, raw: pd.DataFrame) -> bool:
        """启发式判断首行是否为表头：首行全为非空非数字文本，且第二行至少有一个数字单元格。"""
        if len(raw) < 2 or raw.shape[1] == 0:
            return False
        first = [str(v).strip() for v in raw.iloc[0].tolist()]
        second = [str(v).strip() for v in raw.iloc[1].tolist()]
        if any(not v or cls._looks_numeric(v) for v in first):
            return False
        return any(cls._looks_numeric(v) for v in second)

    @staticmethod
    def _unique_columns(names: List[str]) -> List[str]:
        result = []
        counts = {}
        for i, name in enumerate(names):
            base = name if name else f"列{i + 1}"
            count = counts.get(base, 0) + 1
            counts[base] = count
            result.append(base if count == 1 else f"{base}_{count}")
        return result

    def probe_header(self) -> Tuple[bool, List[str]]:
        """仅探测表头，不修改解析器状态。返回 (首行是否为表头, 表头列名列表)。"""
        raw = self._read_raw()
        has_header = self.detect_header(raw)
        header = [str(v).strip() for v in raw.iloc[0].tolist()] if has_header else []
        return has_header, header

    def read_dataframe(self, has_header: Optional[bool] = None) -> pd.DataFrame:
        """读取表格。has_header 为 None 时自动探测首行是否为表头。"""
        raw = self._read_raw()
        if has_header is None:
            has_header = self.detect_header(raw)

        self.has_header = bool(has_header) and len(raw) > 0
        if self.has_header:
            header = [str(v).strip() for v in raw.iloc[0].tolist()]
            self.header_values = header
            df = raw.iloc[1:].reset_index(drop=True).copy()
            df.columns = self._unique_columns(header)
        else:
            self.header_values = []
            df = raw.reset_index(drop=True)
            df.columns = list(range(len(raw.columns)))
        return df

    @staticmethod
    def remove_header_like_rows(df: pd.DataFrame, header_values: List[str]) -> Tuple[pd.DataFrame, int]:
        """移除数据区中与表头完全相同的行（合并多份 CSV 时常见），返回 (新表, 移除行数)。"""
        if df.empty or not header_values:
            return df, 0
        normalized = df.astype(str).apply(lambda col: col.str.strip())
        mask = normalized.eq(header_values).all(axis=1)
        count = int(mask.sum())
        if count == 0:
            return df, 0
        return df[~mask].reset_index(drop=True), count

    def drop_repeated_header_rows(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
        if not self.has_header:
            return df, 0
        return self.remove_header_like_rows(df, self.header_values)

    # ---------- 写出 ----------

    def write_dataframe(self, df: pd.DataFrame, file_path: Optional[str] = None) -> str:
        """写出 DataFrame，返回实际写入路径（.xls 会自动改写为 .xlsx）。"""
        target = file_path or self.file_path
        ext = os.path.splitext(target)[1].lower()
        if ext == '.csv':
            df.to_csv(
                target,
                index=False,
                header=self.has_header,
                encoding=self.encoding,
                lineterminator='\n',
            )
            return target
        if ext == '.xls':
            target = os.path.splitext(target)[0] + '.xlsx'
        df.to_excel(target, index=False, header=self.has_header)
        return target

    # ---------- 分块读取（供大文件扩展使用） ----------

    def read_chunks(self, chunk_size: int = 10000) -> Iterator[pd.DataFrame]:
        if self.is_csv:
            self.encoding = detect_encoding(self.file_path)
            for chunk in pd.read_csv(
                self.file_path,
                encoding=self.encoding,
                header=None,
                dtype=str,
                keep_default_na=False,
                chunksize=chunk_size,
            ):
                yield chunk
        else:
            # Excel 并不天然支持高效的流式分块，这里整体作为一个 chunk 返回
            yield pd.read_excel(self.file_path, header=None)
