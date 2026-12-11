# Git / GitHub CLI 环境、推送与版本发布细则

本文件配合 [SKILL.md](../SKILL.md) 的阶段 1、2、4、5 按需使用。

## 1. Git 与 GitHub CLI (`gh`) 安装规则

先运行 `python scripts/safe_commit.py env` 获取当前操作系统、`git` 版本、`gh` 版本与登录态。

### 未安装时的推荐官方安装方式
| 操作系统 | 安装 Git | 安装 GitHub CLI (`gh`) |
| --- | --- | --- |
| Windows | `winget install --id Git.Git -e --source winget` | `winget install --id GitHub.cli -e --source winget` |
| macOS | `xcode-select --install` 或 `brew install git` | `brew install gh` |
| Linux (Debian/Ubuntu) | `sudo apt update && sudo apt install -y git` | 按 GitHub CLI 官方 apt 源安装 |

- **必须先说明并等待确认的场景**：涉及管理员权限（Windows UAC / `sudo`）、系统 PATH 修改、系统弹窗，或需要先安装新的包管理器（如 Homebrew / winget）。
- 安装完成后，必须重新执行 `git --version` 或 `gh --version`（Windows 下若当前终端 PATH 未刷新，可直接调用 `C:\Program Files\GitHub CLI\gh.exe --version`）验证并展示版本号。

## 2. GitHub CLI 登录规则

运行 `gh auth status` 检查是否已登录：
- 未登录时启动：
  ```powershell
  gh auth login --hostname github.com --git-protocol https --web
  ```
- 向用户展示浏览器授权地址（`https://github.com/login/device`）与一次性授权码，**暂停等待用户本人完成登录、验证码或二次验证**；绝不索要密码或 Token。
- 登录完成后，如尚未配置 Git 凭据，执行 `gh auth setup-git --hostname github.com`，再运行 `gh auth status` 展示已登录账号与协议。

## 3. README 随改随更与公开仓库检查清单

### README.md 维护规则（每次提交同步检查）
按仓库形态区分维护策略，确保文档结构清晰且严格忠于真实代码：
- **单项目仓库**（如单个 MCU/RTOS 工程或独立工具）：
  - 首次提交或缺少 `README.md` 时，在根目录创建并包含 5 项：① 项目解决什么问题、② 主要功能（真实已实现代码/外设/任务/命令）、③ 安装/编译方法、④ 使用方法、⑤ 输入输出示例（尚无实际业务输出时如实说明当前运行状态，绝不虚构未实现功能）。
  - 后续每次功能/外设/接口/构建变动提交时，对照真实 `diff` 同步更新根目录 `README.md`。
- **多模块 / 多 Skill 集合仓库**（如技能库、多工程 Monorepo）：
  - **根目录 `README.md` 只做全局说明与导航**：覆盖仓库定位、工作流/架构全景、子模块总览表、通用环境与安装方式、仓库设计约定及顶层目录，**不把各子模块的详尽命令堆进根目录 README**。
  - **子模块细节下沉**：各子模块/子 Skill 的详细功能与用法维护在各自子目录的 `README.md` 或 `SKILL.md` 中，随子模块改动同步更新。
- 纯内部重构或注释微调不影响文档时跳过 README 改动。

### 公开仓库（Public）发布前检查清单
当用户选择将仓库设为 `Public` 时，在执行推送前按需检查并向用户报告：
1. **敏感与隐私**：是否残留密码、Token、私钥、个人隐私信息或本地绝对路径（如 `C:\Users\...`、`/home/...`）。
2. **仓库洁净度**：是否混入临时文件、测试垃圾文件或 Keil/CMake 编译产物（已由脚本默认拦截）。
3. **开源基础文件**：确认根目录 `README.md` 已与真实功能同步，并按需确认是否添加开源协议（如 `MIT LICENSE`）。

## 4. 阶段 4：发布到 GitHub 确认模板

在创建远程仓库或推送前，先展示以下信息并等待用户确认：

```text
即将发布到 GitHub，请确认以下配置与操作：
- 本地目录：<仓库路径>
- 仓库名称：<待确认或建议名称>
- 可见性：<Public / Private>
- 远程名称：<默认 origin>
- 推送分支：<当前分支名，如 main>
- 即将执行的命令：
  gh repo create <仓库名> --<public|private> --source "<仓库路径>" --remote <远程名> --push
```

> 若远程已存在，则改为展示已有远程地址与即将执行的 `git -C "<仓库路径>" push -u <远程名> <分支名>`，确认后再执行。

## 5. 阶段 5：Tag 与 GitHub Release 发布细则

### 发布前适用性检查
1. 确认工作区干净（`git status --porcelain` 为空）且当前分支已推送到远程。
2. 检查 `git tag -l` 确认目标 Tag（如 `v0.1.0`）尚未存在。
3. 核对项目当前真实功能与文档是否一致，避免发布说明夸大或写错未实现能力。

### 确认清单模板
向用户展示以下 4 项并等待确认：
1. **Tag 版本号**：如 `v0.1.0`
2. **Release 标题**：如 `v0.1.0 - Initial Release`
3. **简洁的发布说明**：概括本次发布背景与适用场景
4. **当前功能清单**：基于真实代码列明已可用功能

### 获批后执行命令
```powershell
# 1. 创建带注释的 Tag
git -C "<仓库路径>" tag -a <Tag版本号> -m "<Release标题>"

# 2. 推送 Tag 到远程
git -C "<仓库路径>" push <远程名> <Tag版本号>

# 3. 使用已确认的发布说明文件创建 GitHub Release（说明文件放在仓库外临时目录）
gh release create <Tag版本号> --repo <owner/repo> --title "<Release标题>" --notes-file "<临时发布说明文件>"
```

完成后返回生成的 Release 页面链接。
