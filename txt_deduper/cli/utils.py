import os


def normalize_input_path(raw: str) -> str:
    """清理用户输入的路径：去掉首尾空白与成对引号，并展开 ~。"""
    path = raw.strip()
    if len(path) >= 2 and path[0] == path[-1] and path[0] in ('"', "'"):
        path = path[1:-1]
    return os.path.expanduser(path)


def get_file_path(prompt="请输入文件路径"):
    """获取用户输入的文件路径，支持带引号的拖拽路径，只接受真实存在的文件。"""
    while True:
        raw = input(f"{prompt} (输入 'q' 退出): ")
        if raw.strip().lower() == 'q':
            return None
        file_path = normalize_input_path(raw)
        if not file_path:
            print("❌ 路径不能为空")
            continue
        if os.path.isdir(file_path):
            print(f"❌ 这是一个目录，不是文件: {file_path}")
            continue
        if not os.path.isfile(file_path):
            print(f"❌ 文件不存在: {file_path}")
            continue
        return file_path


def get_yes_no(prompt, default='y'):
    """获取是/否的选择"""
    valid = {'y': True, 'yes': True, 'n': False, 'no': False}
    prompt_str = f"{prompt} [Y/n]: " if default == 'y' else f"{prompt} [y/N]: "
    while True:
        choice = input(prompt_str).strip().lower()
        if not choice:
            return default == 'y'
        if choice in valid:
            return valid[choice]
        print("请回答 'y' 或 'n'")


def get_output_path(source_path: str) -> str:
    """生成默认的安全输出路径（与源文件同目录、同扩展名，加 _去重后 后缀）。"""
    dir_name, file_name = os.path.split(source_path)
    base_name, ext = os.path.splitext(file_name)
    # PDF/DOCX 会由 Processor 改为 .txt，.xls 会改为 .xlsx
    return os.path.join(dir_name, f"{base_name}_去重后{ext}")


def confirm_overwrite(path: str) -> bool:
    """输出文件已存在时询问是否覆盖；不存在直接返回 True。"""
    if not os.path.exists(path):
        return True
    return get_yes_no(f"⚠️  输出文件已存在: {path}，是否覆盖？", 'n')


def parse_subset_cols(input_str: str):
    """解析用户输入的主键列（支持中英文逗号分隔）"""
    if not input_str.strip():
        return None
    normalized = input_str.replace('，', ',')
    return [col.strip() for col in normalized.split(',') if col.strip()]
