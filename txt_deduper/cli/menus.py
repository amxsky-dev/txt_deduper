import os

from .utils import (
    confirm_overwrite,
    get_file_path,
    get_output_path,
    get_yes_no,
    normalize_input_path,
    parse_subset_cols,
)
from core.engine_memory import MemoryEngine
from core.processor import FileProcessor, TABULAR_EXTS


def show_main_menu():
    print("\n" + "=" * 60)
    print("          🌟 多格式文件处理工具 (Pro版) 🌟")
    print("=" * 60)
    print("支持格式: TXT, LOG, MD, CSV, XLSX/XLS, PDF, DOCX")
    print("\n请选择功能大类:")
    print(" 1️⃣  单个文件操作 (查看/删除重复行)")
    print(" 2️⃣  两个文件操作 (对比共同重复/跨文件清理)")
    print(" 3️⃣  合并文件 (合并并去重)")
    print(" 0️⃣  退出程序")
    print("-" * 60)


def handle_single_file_menu():
    print("\n" + "-" * 40)
    print("📁 单个文件操作")
    print("-" * 40)
    print("1. 查看文件内的重复行 (直接扫描并反馈)")
    print("2. 删除文件内的重复行 (另存为新文件或覆盖)")
    print("3. 返回主菜单")

    choice = input("\n请选择操作: ").strip()
    if choice not in ['1', '2']:
        return

    file_path = get_file_path("请输入要检查/处理的文件路径")
    if not file_path:
        return

    processor = FileProcessor(file_path)

    if choice == '1':
        print("\n🔍 正在查看文件重复行...")
        try:
            lines = processor.get_all_lines()
            duplicates = MemoryEngine.find_duplicates(lines)
        except Exception as e:
            print(f"\n❌ 读取文件时发生错误: {e}")
            return

        if duplicates:
            print(f"\n🔍 找到 {len(duplicates)} 组重复行（忽略首尾空白，空行不计）：")
            ordered = sorted(duplicates.items(), key=lambda x: (-len(x[1]), x[1][0]))[:10]
            for line, pos in ordered:
                suffix = '...' if len(line) > 50 else ''
                print(f"📌 内容: {line[:50]}{suffix} | 次数: {len(pos)} | 行号: {pos[:5]}")
            if len(duplicates) > 10:
                print(f"   ... 还有 {len(duplicates) - 10} 组重复未显示")
        else:
            print("✅ 文件中没有发现重复行！")
        return

    # choice == '2'
    ext = processor.ext
    subset_cols = None
    use_stream = False
    has_header = None

    if ext in TABULAR_EXTS:
        print("\n⚙️  检测到结构化表格数据...")
        try:
            detected, header_names = processor.probe_tabular_header()
        except Exception as e:
            print(f"\n❌ 读取文件时发生错误: {e}")
            return
        if detected:
            if not get_yes_no(f"检测到首行为表头: {', '.join(header_names)}，是否正确？", 'y'):
                detected = False
        else:
            if get_yes_no("未检测到表头，首行实际上是表头吗？", 'n'):
                detected = True
        has_header = detected

        if get_yes_no("是否按 [指定列] 去重？(选 n 将按[整行完全相同]去重)", 'n'):
            if has_header:
                cols_input = input("请输入作为主键的列名(逗号分隔): ")
            else:
                cols_input = input("请输入作为主键的列序号(从 0 开始，逗号分隔): ")
            subset_cols = parse_subset_cols(cols_input)
    elif ext in ['.txt', '.log', '.md']:
        if os.path.getsize(file_path) / (1024 * 1024) > 200:
            print("\n⚠️  检测到大文件，建议使用流式处理。")
            use_stream = get_yes_no("是否开启低内存流式处理模式？", 'y')
    elif processor.is_rich:
        print("\nℹ️  PDF/DOCX 将提取文本并去重，结果会保存为 TXT 文件。")

    output_path = processor.resolve_single_output(get_output_path(file_path))
    if not confirm_overwrite(output_path):
        print("已取消，未写入文件。")
        return

    try:
        processor.process_dedupe(output_path, subset_cols=subset_cols,
                                 use_stream=use_stream, has_header=has_header)
    except Exception as e:
        print(f"\n❌ 处理时发生错误: {str(e)}")


def handle_two_files_menu():
    print("\n" + "-" * 40)
    print("📁📁 两个文件操作")
    print("-" * 40)
    print("1. 查看两个文件间的重复行")
    print("2. 清理文件1 (删除文件1中与文件2重复的行)")
    print("3. 清理文件2 (删除文件2中与文件1重复的行)")
    print("4. 同时清理两个文件 (删除各自与对方重复的行)")
    print("5. 返回主菜单")

    choice = input("\n请选择操作: ").strip()
    if choice not in ['1', '2', '3', '4']:
        return

    print("\n请选择第一个文件：")
    file1 = get_file_path()
    if not file1:
        return

    print("\n请选择第二个文件：")
    file2 = get_file_path()
    if not file2:
        return

    if os.path.abspath(file1) == os.path.abspath(file2):
        print("\n❌ 两个文件路径相同，请选择不同的文件。")
        return

    processor = FileProcessor(file1)
    other_processor = FileProcessor(file2)

    if choice == '1':
        try:
            processor.compare_with(file2)
        except Exception as e:
            print(f"\n❌ 比较时发生错误: {str(e)}")
        return

    out1 = None
    out2 = None
    if choice in ('2', '4'):
        out1 = processor.resolve_cross_output(get_output_path(file1), file2)
        if not confirm_overwrite(out1):
            print("已取消，未写入文件。")
            return
    if choice in ('3', '4'):
        out2 = other_processor.resolve_cross_output(get_output_path(file2), file1)
        if not confirm_overwrite(out2):
            print("已取消，未写入文件。")
            return

    try:
        if choice == '2':
            processor.clean_against(file2, clean_self=True, clean_other=False, out1=out1)
        elif choice == '3':
            processor.clean_against(file2, clean_self=False, clean_other=True, out2=out2)
        elif choice == '4':
            processor.clean_against(file2, clean_self=True, clean_other=True, out1=out1, out2=out2)
    except Exception as e:
        print(f"\n❌ 清理时发生错误: {str(e)}")


def handle_merge_menu():
    print("\n" + "-" * 40)
    print("🔄 合并文件")
    print("-" * 40)

    file1 = get_file_path("请输入第一个文件")
    if not file1:
        return
    file2 = get_file_path("请输入第二个文件")
    if not file2:
        return

    if os.path.abspath(file1) == os.path.abspath(file2):
        print("\n❌ 两个文件路径相同，请选择不同的文件。")
        return

    processor = FileProcessor(file1)
    other_processor = FileProcessor(file2)

    out_dir = os.path.dirname(os.path.abspath(file1))
    if processor.is_tabular and other_processor.is_tabular:
        ext = '.xlsx' if processor.ext == '.xls' else processor.ext
    else:
        ext = '.txt'
    default_out = os.path.join(out_dir, f"合并输出_去重后{ext}")

    raw_output = input(f"\n请输入输出文件路径 [{default_out}]: ")
    output_path = normalize_input_path(raw_output) if raw_output.strip() else default_out
    target = processor.resolve_merge_output(file2, output_path)
    if not confirm_overwrite(target):
        print("已取消，未写入文件。")
        return

    remove_dup = get_yes_no("是否在合并时去除重复行？", 'y')
    try:
        processor.merge_with(file2, target, remove_duplicates=remove_dup)
    except Exception as e:
        print(f"\n❌ 合并时发生错误: {str(e)}")
