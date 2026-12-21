from typing import List, Optional

import pandas as pd


class TabularEngine:
    """处理 Pandas DataFrame 结构化数据的去重引擎"""

    @staticmethod
    def resolve_subset_columns(df: pd.DataFrame, subset_cols: Optional[List[str]]) -> Optional[List]:
        """把用户输入的主键列解析为 df 中真实存在的列；全部无效时返回 None（退化为整行比对）。"""
        if not subset_cols:
            return None

        valid_cols = []
        invalid_cols = []
        for col in subset_cols:
            name = str(col).strip()
            if name in df.columns:
                valid_cols.append(name)
            elif name.isdigit() and int(name) in df.columns:
                # 无表头表格的列名是 0,1,2... 数字索引
                valid_cols.append(int(name))
            else:
                invalid_cols.append(name)

        if invalid_cols:
            print(f"⚠️ 以下主键列不存在，已忽略: {', '.join(invalid_cols)}")
        if not valid_cols:
            print(f"⚠️ 指定的主键列 {subset_cols} 均不存在，将按整行比对。")
            return None
        return valid_cols

    @staticmethod
    def deduplicate(df: pd.DataFrame, subset_cols: Optional[List[str]] = None, keep: str = 'first') -> pd.DataFrame:
        """
        根据指定的列（主键）进行去重。
        如果 subset_cols 为空或全部无效，则全列比对。
        """
        resolved = TabularEngine.resolve_subset_columns(df, subset_cols)
        return df.drop_duplicates(subset=resolved, keep=keep)
