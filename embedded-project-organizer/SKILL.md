---
name: embedded-project-organizer
description: 新建或整理嵌入式项目时，用脚本补齐目录、按用途归档资料并更新项目 README。
---

在 Windows 用 Python 3.9+ 调用本技能的 `scripts/organize.py`。下例中的脚本路径相对技能目录，项目和来源用绝对路径。默认无需读取脚本、模板或完整目录树。

- 只建骨架或刷新说明：`python scripts/organize.py init "项目目录"`。
- 整理项目：先用 `scan "项目目录"` 只读查看可自动归档的分类数量和待判断项。默认返回 30 个待判断名称，用 `--offset N` 翻页。只要求预览时到此为止；需要逐项预览用 `--details`。
- 实际归档：`apply "项目目录" --auto` 归档识别出的完整 SDK 和固件发布包。其他资料按用途确定后，将 UTF-8 JSON 清单放在项目外，追加 `--plan "清单路径"`；例如 `{"控制板工程":"04_Software/01_Source_Code","规格待确认.pdf":null}`。用户指定的去向优先；null 留在原处。只处理指定资料时省略 --auto。
- 从外部目录导入时，scan 和 apply 均加 `--source "来源目录"`，脚本保留原件。就地整理默认移动；需要保留原件时加 `--copy`。

以完整交付包为单位。仅在判断用途或选择分类路径时读取[归类规则](references/classification.md)或[分类清单](layout.txt)。用户另给模板或指定清单外的位置时，按其结构处理。保留项目自设目录。交付时报告项目位置、归档数量、重名、失败和仍待判断的资料。
