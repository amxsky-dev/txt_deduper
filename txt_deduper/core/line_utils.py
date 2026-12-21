"""统一的文本行比较规则，供内存引擎与流式引擎共用：

- 比较时忽略行首尾空白（line.strip()）
- 空行（strip 后为空）不参与重复判定，原样保留在输出中
"""


def line_key(line: str) -> str:
    """返回用于比较的规范化键。"""
    return line.strip()


def is_blank(line: str) -> bool:
    """判断一行是否为空白行。"""
    return not line.strip()
