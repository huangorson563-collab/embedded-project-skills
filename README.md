# embedded-project-skills

面向嵌入式研发工程化的 **Agent Skills 集合**，将日常高频、易出错的工程环节沉淀为低 Token、脚本化、带安全门禁的标准技能，覆盖从**项目建档整理**到**代码安全提交与发布**的完整工作流。

## 研发工作流全景

```text
新建 / 接手项目 ──▶ [embedded-project-organizer] 补齐标准目录骨架、安全归档资料、维护项目 README
        │
        ▼
日常编码 / 迭代 ──▶ [embedded-git-commit] 环境与仓库初始化、拦截编译产物、规范提交、推送 GitHub 与可选发版
```

## 技能总览

| 技能名称 | 核心用途 | 运行环境 | 详细说明 |
| --- | --- | --- | --- |
| [`embedded-project-organizer`](embedded-project-organizer/) | 新建或整理嵌入式项目（21 个标准分类目录）、按交付单元 SHA-256 校验归档、自动刷新项目 `README.md` | Windows / Python 3.9+ / PowerShell | [SKILL.md](embedded-project-organizer/SKILL.md) |
| [`embedded-git-commit`](embedded-git-commit/) | 5 阶段安全 Git 提交与 GitHub 发布：仓库初始化、编译/IDE 产物硬隔离、固定多行模板校验、原样提交回读核验、推送与可选 Release | Windows / Linux / macOS / Python 3.9+ / Git / `gh` | [SKILL.md](embedded-git-commit/SKILL.md) |

## 全局安装与使用

### 1. 基础环境
- **Python 3.9+**（所有脚本均仅依赖 Python 标准库，无需额外安装第三方依赖）
- **Git**（使用 `embedded-git-commit` 时必需）
- **GitHub CLI (`gh`)**（仅在需要自动创建/推送 GitHub 仓库或发布 Release 时使用）

### 2. 安装到 AI Agent 宿主
克隆本仓库后，按需将对应技能文件夹（或全部技能目录）复制到你的 Agent Skills 目录即可：

```powershell
git clone https://github.com/huangorson563-collab/embedded-project-skills.git
```

- **Codex**：复制到 `~/.codex/skills/<skill-name>`
- **Antigravity**：复制到 `~/.gemini/antigravity/skills/<skill-name>`（全局）或项目内 `.agent/skills/<skill-name>`（项目级）

安装后在对话中直接点名技能名称即可调用（例如：“用 `embedded-project-organizer` 整理这个工程”、“用 `embedded-git-commit` 提交当前改动”）。各技能的具体命令、模板与规则详见对应目录下的 `SKILL.md`。

## 仓库设计约定

本仓库内所有 Skill 遵循统一结构与工程原则：
- **统一目录布局**：每个技能独立成目录，包含入口规范 `SKILL.md`、按需加载的 `references/`、可执行脚本 `scripts/` 及离线单元测试。
- **脚本优先、低 Token 消耗**：确定性检查、校验与批量操作尽量下沉到脚本，输出紧凑摘要，减少重复轮次。
- **人工门禁与安全底线**：所有写文件、删除、提交、推送与发版动作均先只读检查并展示清单，获明确确认后再执行并做写后核验。

## 仓库目录

```text
embedded-project-skills/
├─ README.md                       # 仓库全局说明与技能导航
├─ embedded-project-organizer/     # 嵌入式项目目录整理与资料归档 Skill
└─ embedded-git-commit/            # 安全 Git 提交与 GitHub 发布 Skill
```
