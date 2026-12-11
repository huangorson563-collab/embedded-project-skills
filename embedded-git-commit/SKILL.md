---
name: embedded-git-commit
description: 低 token 端到端安全 Git 提交与 GitHub 发布工作流：通过单脚本完成环境检测、仓库初始化、只读巡检、无 Jira ID 嵌入式多行模板校验、原样提交回读校验、GitHub 推送及可选 Release 发布，每步写入均需用户确认。
---

在 Windows/Linux/macOS 用 Python 3.9+ 调用本技能的 `scripts/safe_commit.py`（下例路径相对技能目录，项目路径用绝对路径）。**默认无需读取脚本源码或参考文档**；仅在起草模板/区分 `<Change Type>` 时按需读取[提交规范](references/commit-convention.md)，仅在 Git/`gh` 缺失或登录异常时读取[发布细则](references/github-release-guide.md)。

## 铁律
- 任何写入/安装/提交/推送/发版前必须获得用户明确确认；工具超时或自动代答不算授权。
- 禁止 `git add -A` 扩范围、禁止上传编译/IDE 产物（`.o`/`.d`/`.crf`/`.axf`/`.elf`/`.hex`/`.bin`/`.map`/`.lst`/`*.uvguix.*`/`*.uvoptx`/`JLinkLog.txt` 等由脚本自动区分并拦截，除非用户明确指定 `--allow-artifacts`）、禁止 `git commit -m` 二次改写已批准文案、禁止自动 `amend`/`push`、禁止在对话中索要密码或 Token。

## 5 阶段脚本化执行

1. **环境与巡检（只读，先跑这两条）**：
   - `python scripts/safe_commit.py env`（检查 OS、`git`、`gh` 版本及登录态；缺装且涉管理员权限/弹窗/新包管理器时先说明等确认；`gh` 未登录走浏览器 `gh auth login`，安装/登录后复查版本或状态）。
   - `python scripts/safe_commit.py inspect "<项目路径>"`（输出紧凑聚合 JSON，需要全量明细再加 `--full`）。
   - 若 `is_git_repo=false`：向用户确认**默认分支名**（默认建议 `main`）及是否写入 `.gitignore`（`keil`/`generic`/`none`），获批后执行：`python scripts/safe_commit.py init "<项目路径>" --branch "<分支>" --gitignore keil`。

2. **核对差异、同步维护 `README.md` 与生成校验文案**：
   - 仅查看需提交源码的真实 `diff`。
   - **README 随改随更**：若 `has_readme=false` 或本次改动影响了功能、外设/引脚、构建或用法，基于真实代码创建或同步更新 `README.md`（纯内部微调不影响文档时跳过）：
     - **单项目仓库**：根目录 `README.md` 写齐 5 要素（解决什么问题、主要功能、安装/编译方法、使用方法、输入输出示例），且严格忠于真实代码；
     - **多模块/多 Skill 集合仓库**：根目录 `README.md` 保持为**全局说明与导航页**（定位、全景、总览表、通用安装、顶层目录），不堆砌单个子模块长篇命令；各子模块细节维护在各自子目录 `README.md` / `SKILL.md`。
   - 按无 `<Jira ID>` 的嵌入式固定多行模板起草文案（严格区分 `<Change Type>`），临时文件放仓库外；用 `render --input "<json>"` 或 `check --message-file "<文案>"` 校验至 `ok:true`。

3. **确认后一键暂存、原样提交并回读校验**：
   - 向用户展示：仓库/分支、拟提交文件清单、聚合告警（敏感文件/密钥/隐私路径/编译产物）与独立 `text` 代码块中的完整文案。
   - 获批后**单条命令**完成指定文件暂存 + 原样提交 + `HEAD` 回读校验：
     `python scripts/safe_commit.py commit "<项目路径>" --message-file "<文案>" --stage <文件...> --expect-staged <文件...>`
   - 回读不一致或报错立即停止，不自动修正。

4. **发布 / 推送到 GitHub（全部参数由用户确认）**：
   - 若 `remotes` 为空：请用户确认**仓库名、可见性（public/private）、远程名（默认 origin）、推送分支**（若选 `public` 先确认 `README.md`/敏感信息/可选 `LICENSE`）。
   - 若 `remotes` 已有：请用户确认远程名、地址与推送分支。
   - 获批后一键执行：`python scripts/safe_commit.py publish "<项目路径>" --name "<仓库名>" --visibility public --remote origin --branch main`（已有远程时可省 `--name`/`--visibility`；若 GitHub 上已存在同名非空仓库，脚本会自动拦截防覆盖，经用户确认后可加 `--bind-existing --branch <新分支>` 推送到新分支）。

5. **可选版本发布（Tag & GitHub Release）**：
   - 推送完成后询问用户是否发版；不需要则结束。
   - 需要发版时先预检：`python scripts/safe_commit.py release "<项目路径>" --tag v0.1.0 --dry-run`。
   - 向用户展示并确认 4 项：**Tag 版本号、Release 标题、简洁发布说明、当前功能清单**。
   - 获批后将说明写入仓库外临时文件，一键打 Tag、推 Tag 并发布 Release：
     `python scripts/safe_commit.py release "<项目路径>" --tag v0.1.0 --title "<标题>" --notes-file "<说明文件>" --remote origin`
