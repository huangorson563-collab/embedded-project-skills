# embedded-project-skills

面向嵌入式开发工作流的 Agent Skills 集合，用于规范项目目录结构、归档工程交付资料并提升日常工程整理效率。

## 包含技能

| 技能名称 | 适用场景 | 入口文档 |
| --- | --- | --- |
| `embedded-project-organizer` | 新建或整理嵌入式项目目录骨架、按资料用途安全归档并自动维护项目 `README.md` | [SKILL.md](embedded-project-organizer/SKILL.md) |
| `embedded-git-commit` | 端到端安全 Git 提交与 GitHub 发布：仓库初始化、编译产物隔离、固定多行模板校验、原样提交回读核验、推送与可选 Release | [SKILL.md](embedded-git-commit/SKILL.md) |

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

## `embedded-git-commit` 简介

### 核心特性
- **5 阶段安全门禁闭环**：覆盖环境检测（`git`/`gh`）→ 仓库初始化与分支确认 → 巡检与固定模板提交 → GitHub 推送确认 → 可选 Tag/Release 发布，每步写入均须人工明确确认。
- **低 Token 紧凑脚本化**：单脚本 [safe_commit.py](embedded-git-commit/scripts/safe_commit.py) 提供 `env` / `init` / `inspect` / `render` / `check` / `commit` / `publish` / `release` 一键子命令，`inspect` 自动聚合同类告警避免编译产物刷屏。
- **编译产物与敏感信息硬隔离**：自动区分 Keil/CMake/IDE 编译与调试产物（`.o`/`.d`/`.crf`/`.axf`/`.hex`/`.bin`/`.map`/`.lst`/`*.uvguix.*`/`*.uvoptx`/`JLinkLog.txt` 等），默认在 `commit` 前硬拦截禁止上传，并内置敏感文件、密钥特征与本机绝对路径隐私提醒。
- **固定多行模板 + 原样提交回读**：遵循 [commit-convention.md](embedded-git-commit/references/commit-convention.md)（无 `<Jira ID>`、无空行、严格区分 8 类 `<Change Type>`），获批后通过 `git -c commit.cleanup=verbatim commit -F -` 原样提交并立刻用 `git cat-file commit HEAD` 逐字回读校验。
- **README 随改随更与防覆盖推送**：每次提交同步检查并按真实代码更新 5 要素 `README.md`；推送新建仓库前自动检测 GitHub 是否存在同名非空仓库，防止误覆盖已有分支。

### 快速开始
```powershell
# 1) 检查 OS、Git、gh 版本与登录状态
python embedded-git-commit/scripts/safe_commit.py env

# 2) 初始化新仓库并生成 Keil 专用 .gitignore
python embedded-git-commit/scripts/safe_commit.py init "D:\Projects\MySTM32" --branch main --gitignore keil

# 3) 只读巡检工作区、远程、Tag 与聚合告警
python embedded-git-commit/scripts/safe_commit.py inspect "D:\Projects\MySTM32"

# 4) 校验提交文案并原样提交（获批后执行）
python embedded-git-commit/scripts/safe_commit.py check --message-file "D:\Temp\msg.txt"
python embedded-git-commit/scripts/safe_commit.py commit "D:\Projects\MySTM32" --message-file "D:\Temp\msg.txt" --stage Core/Src/main.c

# 5) 推送 GitHub 与可选发版预检
python embedded-git-commit/scripts/safe_commit.py publish "D:\Projects\MySTM32" --name "my-stm32" --visibility public --remote origin --branch main
python embedded-git-commit/scripts/safe_commit.py release "D:\Projects\MySTM32" --tag v0.1.0 --dry-run
```

---

## 仓库结构

```text
embedded-project-skills/
├─ README.md
├─ embedded-project-organizer/
│  ├─ SKILL.md                     # 技能说明与调用规范
│  ├─ layout.txt                   # 21 个固定分类目录清单
│  ├─ assets/
│  │  └─ project-readme.md         # 项目 README 模板
│  ├─ references/
│  │  └─ classification.md         # 资料用途归类与核对规则
│  └─ scripts/
│     ├─ organize.py               # 扫描、校验、归档与 README 维护脚本
│     └─ project-tree.ps1          # 实际目录树生成脚本
└─ embedded-git-commit/
   ├─ SKILL.md                     # 5 阶段安全提交与发布规范
   ├─ references/
   │  ├─ commit-convention.md      # 嵌入式多行 Commit 模板与 Change Type 规则
   │  └─ github-release-guide.md   # Git/gh 安装、README 维护与 Release 细则
   └─ scripts/
      ├─ safe_commit.py            # 环境/初始化/巡检/校验/提交/推送/发版脚本
      └─ test_safe_commit.py       # 离线单元测试套件
```
