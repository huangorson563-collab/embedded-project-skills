# embedded-project-skills

面向嵌入式开发工作流的 Agent Skills 集合，用于规范项目目录结构、归档工程交付资料并提升日常工程整理效率。

## 包含技能

| 技能名称 | 适用场景 | 入口文档 |
| --- | --- | --- |
| `embedded-project-organizer` | 新建或整理嵌入式项目目录骨架、按资料用途安全归档并自动维护项目 `README.md` | [SKILL.md](embedded-project-organizer/SKILL.md) |

---

## `embedded-project-organizer` 简介

### 核心特性
- **21 个标准工程分类目录**：覆盖项目管理（QFD / Pugh / DFMEA / 法规认证 / 知识产权 / Scrum / DevOps / Six Sigma / Jira）、参考文档、功能图谱、硬件（HDK / 原理图与 PCB）、发布固件、软件（SDK / 源码工程）、机械结构、产线测试（FCT）与研发工具，完整清单见 [layout.txt](embedded-project-organizer/layout.txt)。
- **按完整交付单元归档**：保留 Keil / CubeMX 工程、SDK、EDA 设计包等内部原始层级，不拆散依赖关系，分类规则见 [classification.md](embedded-project-organizer/references/classification.md)。
- **安全与完整性校验**：
  - 归档前后计算文件 SHA-256 哈希、相对路径和空目录签名，防止静默损坏；
  - 同名且内容完全一致的资料自动去重跳过，内容不同则递增重命名保留两份；
  - 遇到符号链接或重解析点主动拦截，交由人工处理；
  - 就地移动前二次校验，避免误删。
- **无损刷新项目 `README.md`**：自动更新固定分类说明与实际目录树（并在源码/SDK 层停止过度展开），保留原有正文内容，并检测文档中失效的相对路径链接。

### 环境要求
- 操作系统：Windows
- Python 3.9+
- PowerShell（用于生成项目实际目录树）

### 快速开始

#### 1. 作为 Agent Skill 使用
将 `embedded-project-organizer` 目录复制到你的 Agent Skills 目录（例如 Codex 的 `~/.codex/skills/`），在新建或整理嵌入式项目时直接调用即可。

#### 2. 命令行直接调用
```powershell
# 1) 仅初始化标准目录骨架并刷新项目 README.md
python embedded-project-organizer/scripts/organize.py init "D:\Projects\MyEmbeddedProject"

# 2) 只读扫描：查看可自动归档数量和待判断项（--details 可逐项预览）
python embedded-project-organizer/scripts/organize.py scan "D:\Projects\MyEmbeddedProject"

# 3) 自动归档识别出的完整 SDK 与固件发布包
python embedded-project-organizer/scripts/organize.py apply "D:\Projects\MyEmbeddedProject" --auto

# 4) 配合 JSON 清单按用途归档其余资料（清单文件需放在项目目录外）
python embedded-project-organizer/scripts/organize.py apply "D:\Projects\MyEmbeddedProject" --auto --plan "D:\Temp\plan.json"

# 5) 从外部目录导入资料（默认复制并保留原件）
python embedded-project-organizer/scripts/organize.py scan "D:\Projects\MyEmbeddedProject" --source "D:\Downloads\ChipDocs"
python embedded-project-organizer/scripts/organize.py apply "D:\Projects\MyEmbeddedProject" --source "D:\Downloads\ChipDocs" --auto --plan "D:\Temp\plan.json"
```

`plan.json` 示例（UTF-8 编码，值为 `null` 表示留在原处）：
```json
{
  "控制板工程": "04_Software/01_Source_Code",
  "STM32F411_Datasheet.pdf": "00_Reference/01_Docs",
  "规格待确认.pdf": null
}
```

---

## 仓库结构

```text
embedded-project-skills/
├─ README.md
└─ embedded-project-organizer/
   ├─ SKILL.md                     # 技能说明与调用规范
   ├─ layout.txt                   # 21 个固定分类目录清单
   ├─ assets/
   │  └─ project-readme.md         # 项目 README 模板
   ├─ references/
   │  └─ classification.md         # 资料用途归类与核对规则
   └─ scripts/
      ├─ organize.py               # 扫描、校验、归档与 README 维护脚本
      └─ project-tree.ps1          # 实际目录树生成脚本
```
