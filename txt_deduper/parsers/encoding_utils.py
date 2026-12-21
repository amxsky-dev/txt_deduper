"""文本编码探测工具：优先识别 BOM / UTF-8，失败则回退 GB18030（兼容 GBK/GB2312）。"""
import codecs

_SAMPLE_SIZE = 64 * 1024


def detect_encoding(file_path: str) -> str:
    """探测文本文件编码，返回可直接传给 open() 的编码名。"""
    with open(file_path, 'rb') as f:
        raw = f.read(_SAMPLE_SIZE)

    if raw.startswith(codecs.BOM_UTF8):
        return 'utf-8-sig'
    if raw.startswith(codecs.BOM_UTF16_LE) or raw.startswith(codecs.BOM_UTF16_BE):
        return 'utf-16'

    sample = raw
    if len(raw) == _SAMPLE_SIZE:
        # 截断处可能落在多字节字符中间，丢弃末尾几个字节再试解码
        sample = raw[:-4]

    try:
        sample.decode('utf-8')
    except UnicodeDecodeError:
        return 'gb18030'
    return 'utf-8'
