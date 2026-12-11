# embedded-git-commit

低 Token、端到端安全 Git 提交与 GitHub 发布 Skill（Windows / Linux / macOS，Python 3.9+ 纯标准库）。

## 解决什么问题

嵌入式研发提交代码时常见痛点：Keil/CMake 编译产物和含用户名的调试文件容易误上传、提交信息格式不统一、改动后忘记同步 `README.md`、以及向已存在的 GitHub 仓库误推送覆盖分支。本 Skill 将 5 个阶段全部脚本化，并设置严格人工确认门禁。

## 主要功能

- **5 阶段闭环**：`env`（Git/`gh` 检测）→ `init`（初始化分支 + 内置 Keil/通用 `.gitignore`）→ `inspect`（紧凑聚合巡检）→ `render`/`check`/`commit`（固定多行模板校验 + 原样提交回读）→ `publish`/`release`（GitHub 推送防覆盖 + 可选 Tag/Release）。
- **编译产物硬隔离**：自动区分 `.o`/`.d`/`.crf`/`.axf`/`.elf`/`.hex`/`.bin`/`.map`/`.lst`/`*.uvguix.*`/`*.uvoptx`/`JLinkLog.txt` 等产物，默认在 `commit` 前强制拦截禁止上传。
- **固定多行模板与回读校验**：无 `<Jira ID>`、严格区分 8 类 `<Change Type>`，以 `commit.cleanup=verbatim` 原样提交并用 `git cat-file commit HEAD` 逐字核验。
- **README 随改随更**：自动区分单项目仓库（根目录 5 要素）与多模块集合仓库（根目录全局导航 + 子目录详细说明）。

## 使用方法

```powershell
python scripts/safe_commit.py env
python scripts/safe_commit.py init "D:\Projects\MySTM32" --branch main --gitignore keil
python scripts/safe_commit.py inspect "D:\Projects\MySTM32"
python scripts/safe_commit.py check --message-file "D:\Temp\msg.txt"
python scripts/safe_commit.py commit "D:\Projects\MySTM32" --message-file "D:\Temp\msg.txt" --stage Core/Src/main.c
python scripts/safe_commit.py publish "D:\Projects\MySTM32" --name "my-stm32" --visibility public --remote origin --branch main
python scripts/safe_commit.py release "D:\Projects\MySTM32" --tag v0.1.0 --dry-run
```

详细门禁规则见 [SKILL.md](SKILL.md)，模板规范见 [references/commit-convention.md](references/commit-convention.md)。
