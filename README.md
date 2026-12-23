# txt_deduper

[![CI](https://github.com/sky666svip-beep/txt_deduper/actions/workflows/ci.yml/badge.svg)](https://github.com/sky666svip-beep/txt_deduper/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![pytest](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)

<p align="center">
  <img src="docs/deduper-flow.png" alt="txt_deduper 多格式解析与去重流程示意图" width="100%" />
</p>

交互式命令行去重工具：支持 TXT / LOG / MD / CSV / XLSX / XLS / PDF / DOCX，提供单文件查看与去重、双文件对比与互清、合并去重三类操作。

## 环境与安装

- Python 3.9+
- 纯文本（TXT/LOG/MD）功能只依赖标准库；表格与富文本功能需要安装依赖：

```bash
pip install -r requirements.txt
```

开发/测试环境：

```bash
pip install -r requirements-dev.txt
```

## 运行

```bash
cd txt_deduper
python main.py
```

也可以从项目根目录直接运行：

```bash
python txt_deduper/main.py
```

## 项目结构

```
.
├── README.md
├── LICENSE
├── requirements.txt          # 运行依赖
├── requirements-dev.txt      # 测试依赖
├── tests/                    # pytest 测试用例
└── txt_deduper/
    ├── main.py               # 程序入口（菜单循环）
    ├── cli/
    │   ├── menus.py          # 三大功能流程
    │   └── utils.py          # 路径校验 / 覆盖确认 / 主键列解析
    ├── core/
    │   ├── line_utils.py     # 统一行比较规则
    │   ├── engine_memory.py  # 内存去重引擎
    │   ├── engine_stream.py  # 大文件流式引擎（blake2b + 原子写入）
    │   ├── tabular_engine.py # DataFrame 去重引擎
    │   └── processor.py      # 按后缀调度、跨文件对比/清理/合并
    └── parsers/
        ├── encoding_utils.py    # 编码探测
        ├── text_parser.py       # TXT/LOG/MD
        ├── tabular_parser.py    # CSV/XLSX/XLS
        └── rich_text_parser.py  # PDF/DOCX
```

## 分发与部署

项目无服务端、无数据库、无硬编码本机路径，克隆或复制到任意目录即可使用：

```bash
git clone https://github.com/sky666svip-beep/txt_deduper.git
cd txt_deduper
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python txt_deduper/main.py
```

- 仅使用纯文本（TXT/LOG/MD）功能时无需安装任何第三方依赖，直接运行即可。
- 所有输出默认写在源文件同目录（`*_去重后.*` 或 `合并输出_去重后.*`），合并时也可自定义输出路径。
- 运行测试：`pip install -r requirements-dev.txt && pytest -q`。
- 本项目采用 MIT 许可证，可自由使用、修改与分发。

## 统一去重规则

所有纯文本去重入口（内存模式、流式模式、双文件参照清理、合并去重、重复行查看）共用 `core/line_utils.py` 中的规则：

- **比较时忽略行首尾空白**：`"  hello "` 与 `"hello"` 视为同一行。
- **空行（含纯空白行）不参与重复判定，原样保留**，不写入“被移除”统计。
- 默认保留**首次出现**的行。
- 文本文件读取时自动探测编码（UTF-8 / UTF-8 BOM / UTF-16 / GB18030 回退），写出沿用源编码，统一使用 LF 换行。
- 流式模式使用 `blake2b` 固定摘要，先写 `*.part` 临时文件再原子替换目标文件，中断不会留下半成品；结果与内存模式完全一致。

## 格式与输出约定

| 场景 | 输出 |
| --- | --- |
| 单文件去重：TXT/LOG/MD | 同扩展名，默认 `<原名>_去重后<扩展名>` |
| 单文件去重：CSV/XLSX | 保留表格格式与表头；`.xls` 不支持写回，自动保存为 `.xlsx` |
| 单文件去重：PDF/DOCX | 抽取文本（PDF 按版面文本块重组段落，DOCX 含段落与表格行），强制输出 `.txt` |
| 双文件清理：表格 + 表格 | 各自保留原格式，按数据行比较 |
| 双文件清理：纯文本 + 纯文本 | 保留各自扩展名 |
| 双文件清理：混合格式或涉及 PDF/DOCX | 输出 `.txt` |
| 合并：表格 + 表格 | 按输出路径扩展名写出表格（默认沿用文件1格式），表头不一致时按列位置对齐并提示 |
| 合并：其余情况 | 输出 `.txt` |

其他行为：

- 表格默认自动探测首行是否为表头（首行全为非空非数字文本且第二行含数字单元格），单文件去重时可在 CLI 中确认或纠正；也可在调用 `FileProcessor.process_dedupe(..., has_header=True/False)` 时显式指定。
- 按主键列去重：有表头时输入列名（如 `id,name`），无表头时输入列序号（从 0 开始，如 `0,1`）。不存在的列会被忽略并给出提示。
- CSV 读取时单元格按字符串读取，保留 `001` 这类前导零；GBK/GB18030 编码的 CSV 可直接读取并按原编码写回。
- 数据区中与表头完全相同的重复行（合并多份 CSV 时常见）会在单文件去重与表格合并时自动移除并计数。
- 输出文件已存在时会先询问是否覆盖；两个文件路径相同时拒绝执行；路径支持带引号的拖拽输入。
- 双文件对比结果按出现次数从高到低展示前 10 条。

## 测试

```bash
pytest -q
```

测试位于 `tests/`，覆盖统一去重规则、编码回退、表头探测、主键列、表格跨文件操作、富文本抽取与 CLI 工具函数；缺少可选依赖时对应测试会自动跳过。

## 已知限制

- PDF/DOCX 去重结果只保留文本，不保留原排版。
- 表头探测是启发式规则，全文本且无数字列的数据可能无法识别表头，请在 CLI 中手动确认或通过 `has_header` 参数指定。
- 流式模式目前仅用于单文件纯文本去重（>200MB 时在 CLI 中可选）。
- 表格按列位置合并时要求两份表格列数一致，否则报错并提示。

## 🤝 参与贡献

欢迎通过 [Bug 反馈](./.github/ISSUE_TEMPLATE/bug_report.yml)、[功能建议](./.github/ISSUE_TEMPLATE/feature_request.yml) 或 Pull Request 参与项目；提交 PR 前请按 [PR 模板](./.github/PULL_REQUEST_TEMPLATE.md) 完成自检，CI 会在 Python 3.9 / 3.11 / 3.13 上自动运行测试。

## 📄 许可证

[MIT License](./LICENSE)
