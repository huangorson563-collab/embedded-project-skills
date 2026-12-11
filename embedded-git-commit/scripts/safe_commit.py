"""Token-efficient safe Git commit & GitHub publish/release helper (Python 3.9+, stdlib only)."""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

ALLOWED_CHANGE_TYPES = (
    "new requirements",
    "bug fix",
    "refactor",
    "perf",
    "docs",
    "test",
    "build",
    "chore",
)

ALLOWED_AI_SCENARIOS = (
    "Code Generation",
    "Code Inspection",
    "Code Refactoring",
    "Test Case",
    "Design Document",
    "Other",
)

RENDER_INPUT_KEYS = {
    "project",
    "module",
    "summary",
    "changeType",
    "changeReason",
    "rootCause",
    "solution",
    "aiToolUsed",
    "aiToolScenarios",
    "aiToolDetail",
    "affectedFunctionName",
    "applicableProject",
    "rn",
    "rnDescription",
    "testProposal",
    "testScope",
    "testSteps",
    "testExpected",
    "stressTest",
    "hwTest",
}

HEADER_RE = re.compile(r"^<(?P<project>[^<>:\n]+)><(?P<module>[^<>:\n]+)>:(?P<summary>[^\s][^\n]*)$")

SENSITIVE_NAME_PATTERNS = (
    re.compile(r"(^|/)\.env($|\.)", re.I),
    re.compile(r"\.(pem|key|p12|pfx|jks|keystore|token)$", re.I),
    re.compile(r"(^|/)(id_rsa|id_dsa|id_ecdsa|id_ed25519)(\.pub)?$", re.I),
    re.compile(r"(^|/)[^/]*(secret|credential|password|apikey|api_key)[^/]*\.(json|ya?ml|ini|toml|txt|env|cfg|conf)$", re.I),
)

ARTIFACT_PATTERNS = (
    re.compile(r"\.(o|obj|axf|elf|hex|bin|s19|srec|map|lst|crf|d|dep|lnp|htm|pyc|pyo|tmp|bak)$", re.I),
    re.compile(r"\.uvguix\.[^/]+$", re.I),
    re.compile(r"\.(uvoptx|uvopt|dbgdt)$", re.I),
    re.compile(r"(^|/)JLinkLog\.txt$", re.I),
    re.compile(r"(^|/)(__pycache__|node_modules|Objects|Listings|DebugConfig|Debug|Release|build|cmake-build-[^/]+|\.vs)/", re.I),
)

SECRET_CONTENT_PATTERNS = (
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("Private Key Block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("Generic API Secret", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
)

LOCAL_PATH_PATTERN = re.compile(
    r"(?:[A-Za-z]:\\{1,2}Users\\{1,2}[^\\\s\"']+|[A-Za-z]:/Users/[^/\s\"']+|/(?:Users|home)/[^/\s\"']+)"
)

GITIGNORE_TEMPLATES = {
    "keil": "\n".join([
        "# Keil MDK-ARM & J-Link build/debug artifacts",
        "*.o",
        "*.d",
        "*.crf",
        "*.axf",
        "*.elf",
        "*.hex",
        "*.bin",
        "*.s19",
        "*.srec",
        "*.map",
        "*.lst",
        "*.dep",
        "*.lnp",
        "*.htm",
        "*.uvguix.*",
        "*.uvoptx",
        "*.uvopt",
        "JLinkLog.txt",
        "Objects/",
        "Listings/",
        "DebugConfig/",
        "Debug/",
        "Release/",
        "build/",
        "# Python & OS",
        "__pycache__/",
        "*.pyc",
        ".DS_Store",
        "Thumbs.db",
        "*.tmp",
        "*.bak",
        ".env",
        ".env.*",
    ]) + "\n",
    "generic": "\n".join([
        "__pycache__/",
        "*.pyc",
        "node_modules/",
        "build/",
        "dist/",
        "*.tmp",
        "*.bak",
        ".DS_Store",
        "Thumbs.db",
        ".env",
        ".env.*",
    ]) + "\n",
}


def run_cmd(cmd: list[str], *, stdin_text: str | None = None, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd is not None else None,
        input=stdin_text.encode("utf-8") if stdin_text is not None else None,
        capture_output=True,
    )
    if check and proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        out = proc.stdout.decode("utf-8", errors="replace").strip()
        raise ValueError(f"{' '.join(cmd[:3])} 失败：{err or out or f'exit {proc.returncode}'}")
    return proc


def run_git(repo: Path, args: list[str], *, stdin_text: str | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return run_cmd(["git", "-C", str(repo), *args], stdin_text=stdin_text, check=check)


def git_text(repo: Path, args: list[str], *, check: bool = True) -> str:
    return run_git(repo, args, check=check).stdout.decode("utf-8", errors="replace")


def find_gh_executable() -> str | None:
    found = shutil.which("gh")
    if found:
        return found
    if os.name == "nt":
        for candidate in (
            Path(r"C:\Program Files\GitHub CLI\gh.exe"),
            Path(r"C:\Program Files (x86)\GitHub CLI\gh.exe"),
        ):
            if candidate.is_file():
                return str(candidate)
    return None


def require_gh() -> str:
    gh = find_gh_executable()
    if not gh:
        raise ValueError("未检测到 GitHub CLI (gh)，请先按指南安装并登录")
    return gh


def cmd_env(_args: argparse.Namespace) -> dict[str, object]:
    git_path = shutil.which("git")
    git_version = None
    if git_path:
        p = run_cmd([git_path, "--version"], check=False)
        if p.returncode == 0:
            git_version = p.stdout.decode("utf-8", errors="replace").strip()

    gh_path = find_gh_executable()
    gh_version = None
    gh_logged_in = False
    gh_account = None
    gh_auth_detail = None
    if gh_path:
        p = run_cmd([gh_path, "--version"], check=False)
        if p.returncode == 0:
            gh_version = p.stdout.decode("utf-8", errors="replace").splitlines()[0].strip()
        auth = run_cmd([gh_path, "auth", "status"], check=False)
        out_text = (auth.stdout + auth.stderr).decode("utf-8", errors="replace")
        if auth.returncode == 0:
            gh_logged_in = True
            m = re.search(r"Logged in to [^\s]+ account ([^\s(]+)", out_text)
            if m:
                gh_account = m.group(1)
        else:
            gh_auth_detail = next((ln.strip() for ln in out_text.splitlines() if ln.strip()), "not logged in")

    return {
        "ok": True,
        "os": platform.system(),
        "os_release": platform.release(),
        "git": {"installed": bool(git_version), "version": git_version},
        "gh": {
            "installed": bool(gh_version),
            "path": gh_path,
            "version": gh_version,
            "logged_in": gh_logged_in,
            "account": gh_account,
            "auth_detail": gh_auth_detail,
        },
    }


def cmd_init(args: argparse.Namespace) -> dict[str, object]:
    target = args.repo.resolve()
    if not target.is_dir():
        raise ValueError(f"项目目录不存在：{target}")
    branch = args.branch.strip()
    if not branch or re.search(r"[\s~^:?*\[\\]", branch):
        raise ValueError(f"非法分支名：{branch}")

    probe = run_git(target, ["rev-parse", "--show-toplevel"], check=False)
    already_git = probe.returncode == 0 and Path(probe.stdout.decode("utf-8", errors="replace").strip()).resolve() == target
    if not already_git:
        run_git(target, ["init", "-b", branch])

    gitignore_action = "none"
    if args.gitignore != "none":
        gi = target / ".gitignore"
        if gi.exists():
            gitignore_action = "kept_existing"
        else:
            gi.write_text(GITIGNORE_TEMPLATES[args.gitignore], encoding="utf-8")
            gitignore_action = f"created_{args.gitignore}"

    cur_branch, _, _ = get_branch_info(target)
    return {
        "ok": True,
        "repo": str(target),
        "already_initialized": already_git,
        "branch": cur_branch,
        "gitignore": gitignore_action,
    }


def resolve_repo(repo_arg: Path) -> tuple[Path, Path]:
    repo = repo_arg.resolve()
    if not repo.is_dir():
        raise ValueError(f"仓库目录不存在：{repo}")
    top = Path(git_text(repo, ["rev-parse", "--show-toplevel"]).strip()).resolve()
    git_dir_raw = git_text(top, ["rev-parse", "--git-dir"]).strip()
    git_dir = Path(git_dir_raw) if Path(git_dir_raw).is_absolute() else (top / git_dir_raw).resolve()
    return top, git_dir


def detect_in_progress(git_dir: Path) -> list[str]:
    states = []
    checks = [
        ("merge", git_dir / "MERGE_HEAD"),
        ("rebase", git_dir / "REBASE_HEAD"),
        ("rebase-merge", git_dir / "rebase-merge"),
        ("rebase-apply", git_dir / "rebase-apply"),
        ("cherry-pick", git_dir / "CHERRY_PICK_HEAD"),
        ("revert", git_dir / "REVERT_HEAD"),
    ]
    for label, marker in checks:
        if marker.exists() and label not in states:
            states.append(label)
    return states


def get_branch_info(repo: Path) -> tuple[str | None, bool, bool]:
    sym = run_git(repo, ["symbolic-ref", "--quiet", "--short", "HEAD"], check=False)
    head_ok = run_git(repo, ["rev-parse", "--verify", "HEAD"], check=False).returncode == 0
    if sym.returncode == 0:
        return sym.stdout.decode("utf-8", errors="replace").strip(), False, not head_ok
    return None, True, not head_ok


def get_remotes(repo: Path) -> dict[str, dict[str, str]]:
    proc = run_git(repo, ["remote", "-v"], check=False)
    if proc.returncode != 0:
        return {}
    remotes: dict[str, dict[str, str]] = {}
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 3:
            name, url, kind = parts[0], parts[1], parts[2].strip("()")
            remotes.setdefault(name, {})[kind] = url
    return remotes


def get_tags(repo: Path) -> list[str]:
    proc = run_git(repo, ["tag", "-l"], check=False)
    if proc.returncode != 0:
        return []
    return [ln.strip() for ln in proc.stdout.decode("utf-8", errors="replace").splitlines() if ln.strip()]


def parse_status(repo: Path) -> dict[str, list[dict[str, str]]]:
    raw = run_git(repo, ["status", "--porcelain=v1", "-z"]).stdout
    tokens = raw.split(b"\x00")
    staged: list[dict[str, str]] = []
    unstaged: list[dict[str, str]] = []
    untracked: list[dict[str, str]] = []
    i = 0
    while i < len(tokens):
        entry = tokens[i]
        if not entry:
            i += 1
            continue
        text = entry.decode("utf-8", errors="replace")
        xy = text[:2]
        path = text[3:]
        x, y = xy[0], xy[1]
        if x in ("R", "C") and i + 1 < len(tokens):
            orig = tokens[i + 1].decode("utf-8", errors="replace")
            i += 2
            staged.append({"status": x, "path": path, "orig_path": orig})
            if y not in (" ", "?"):
                unstaged.append({"status": y, "path": path})
            continue
        i += 1
        if xy == "??":
            untracked.append({"status": "?", "path": path})
        else:
            if x != " ":
                staged.append({"status": x, "path": path})
            if y != " ":
                unstaged.append({"status": y, "path": path})
    return {"staged": staged, "unstaged": unstaged, "untracked": untracked}


def is_build_artifact(rel_path: str) -> bool:
    posix_rel = rel_path.replace("\\", "/")
    return any(pat.search(posix_rel) for pat in ARTIFACT_PATTERNS)


def _check_path_warnings(base: Path, rel: str, scope: str, max_bytes: int, max_file_mb: float) -> list[dict[str, str]]:
    warnings: list[dict[str, str]] = []
    posix_rel = rel.replace("\\", "/")
    if any(pat.search(posix_rel) for pat in SENSITIVE_NAME_PATTERNS):
        warnings.append({"kind": "sensitive_file", "scope": scope, "path": posix_rel, "detail": "疑似敏感文件名或凭据文件"})
    if is_build_artifact(posix_rel):
        warnings.append({"kind": "build_artifact", "scope": scope, "path": posix_rel, "detail": "编译产物或IDE本地文件（默认排除不上传）"})
    full = base / rel
    if full.is_file():
        try:
            size = full.stat().st_size
        except OSError:
            size = 0
        if size > max_bytes:
            warnings.append({
                "kind": "large_file",
                "scope": scope,
                "path": posix_rel,
                "detail": f"文件大小 {size / (1024 * 1024):.1f} MB > {max_file_mb:g} MB",
            })
    return warnings


def scan_warnings(repo: Path, status: dict[str, list[dict[str, str]]], max_file_mb: float) -> list[dict[str, str]]:
    warnings: list[dict[str, str]] = []
    max_bytes = int(max_file_mb * 1024 * 1024)
    seen_paths: dict[str, set[str]] = {}
    for bucket in ("staged", "unstaged", "untracked"):
        for item in status[bucket]:
            seen_paths.setdefault(item["path"], set()).add(bucket)

    for rel, buckets in sorted(seen_paths.items()):
        warnings.extend(_check_path_warnings(repo, rel, ",".join(sorted(buckets)), max_bytes, max_file_mb))

    if status["staged"]:
        diff_proc = run_git(repo, ["diff", "--cached", "-U0", "--no-color"], check=False)
        if diff_proc.returncode == 0:
            current_file = ""
            reported: set[tuple[str, str]] = set()
            for raw_line in diff_proc.stdout.decode("utf-8", errors="replace").splitlines():
                if raw_line.startswith("+++ b/"):
                    current_file = raw_line[6:]
                elif raw_line.startswith("+") and not raw_line.startswith("+++"):
                    added = raw_line[1:]
                    for rule_name, pat in SECRET_CONTENT_PATTERNS:
                        if pat.search(added) and (current_file, rule_name) not in reported:
                            reported.add((current_file, rule_name))
                            warnings.append({
                                "kind": "secret_pattern",
                                "scope": "staged",
                                "path": current_file,
                                "detail": f"疑似密钥特征：{rule_name}（已隐藏内容）",
                            })
                    if LOCAL_PATH_PATTERN.search(added) and (current_file, "local_path") not in reported:
                        reported.add((current_file, "local_path"))
                        warnings.append({
                            "kind": "local_path_privacy",
                            "scope": "staged",
                            "path": current_file,
                            "detail": "包含疑似本机用户绝对路径，公开前建议检查脱敏",
                        })
    return warnings


def summarize_warnings(warnings: list[dict[str, str]], sample_limit: int = 5) -> dict[str, object]:
    counts = Counter(w["kind"] for w in warnings)
    grouped: dict[str, dict[str, object]] = {}
    for kind, count in sorted(counts.items()):
        samples = [w["path"] for w in warnings if w["kind"] == kind][:sample_limit]
        grouped[kind] = {"count": count, "samples": samples}
    return grouped


def _project_root_flags(root: Path) -> dict[str, bool]:
    names = {p.name.casefold() for p in root.iterdir()} if root.is_dir() else set()
    return {
        "has_readme": "readme.md" in names,
        "has_license": any(n in names for n in ("license", "license.md", "license.txt")),
        "has_gitignore": ".gitignore" in names,
    }


def _line_text(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} 必须是文本")
    cleaned = re.sub(r"\s+", " ", value).strip()
    if not cleaned or "```" in cleaned:
        raise ValueError(f"{name} 不得为空或包含 Markdown 围栏")
    return cleaned


def _yn_flag(value: object, name: str, fallback: bool | None = None) -> str:
    if value is None and fallback is not None:
        return "Y" if fallback else "N"
    if value is True or value == "Y":
        return "Y"
    if value is False or value == "N":
        return "N"
    raise ValueError(f"{name} 必须是 true/false 或 Y/N")


def render_commit_message(data: dict[str, object]) -> str:
    if not isinstance(data, dict):
        raise ValueError("输入必须是 JSON 对象")
    unknown = sorted(set(data.keys()) - RENDER_INPUT_KEYS)
    if unknown:
        raise ValueError(f"存在未知或不支持的字段：{', '.join(unknown)}")

    project = _line_text(data.get("project"), "project")
    module = _line_text(data.get("module"), "module")
    if re.search(r"[<>:]", project) or re.search(r"[<>:]", module):
        raise ValueError("project 和 module 不能包含尖括号或冒号")
    summary = _line_text(data.get("summary"), "summary")

    change_type = _line_text(data.get("changeType"), "changeType")
    if change_type not in ALLOWED_CHANGE_TYPES:
        raise ValueError(f"无效的 changeType：{change_type}（允许：{', '.join(ALLOWED_CHANGE_TYPES)}）")

    used = _yn_flag(data.get("aiToolUsed"), "aiToolUsed")
    if used == "Y":
        raw_scenarios = data.get("aiToolScenarios")
        if not isinstance(raw_scenarios, list) or not raw_scenarios:
            raise ValueError("aiToolUsed=Y 时必须提供非空 aiToolScenarios 数组")
        scenarios_list = [_line_text(s, "aiToolScenarios") for s in raw_scenarios]
        if any(s not in ALLOWED_AI_SCENARIOS for s in scenarios_list) or len(set(scenarios_list)) != len(scenarios_list):
            raise ValueError(f"aiToolScenarios 存在非法或重复枚举（允许：{', '.join(ALLOWED_AI_SCENARIOS)}）")
        scenarios = " / ".join(scenarios_list)
        detail = _line_text(data.get("aiToolDetail"), "aiToolDetail")
    else:
        if data.get("aiToolScenarios") or data.get("aiToolDetail"):
            raise ValueError("aiToolUsed=N 时不得填写 aiToolScenarios 或 aiToolDetail")
        scenarios = "N/A"
        detail = "未使用 AI 工具"

    rn = _yn_flag(data.get("rn"), "rn", False)
    if rn == "Y":
        rn_desc = _line_text(data.get("rnDescription"), "rnDescription")
        if rn_desc == "无":
            raise ValueError("rn=Y 时 rnDescription 不能为“无”")
    else:
        rn_desc = "无" if data.get("rnDescription") is None else _line_text(data.get("rnDescription"), "rnDescription")

    proposal = _yn_flag(data.get("testProposal"), "testProposal")
    if proposal == "Y":
        test_lines = [
            "范围：" + _line_text(data.get("testScope"), "testScope"),
            "步骤：" + _line_text(data.get("testSteps"), "testSteps"),
            "预期：" + _line_text(data.get("testExpected"), "testExpected"),
        ]
    else:
        if any(data.get(k) is not None for k in ("testScope", "testSteps", "testExpected")):
            raise ValueError("testProposal=N 时不得提供 testScope/testSteps/testExpected")
        test_lines = []

    lines = [
        f"<{project}><{module}>:{summary}",
        f"<Change Type>:{change_type}",
        f"<Change Reason>:{_line_text(data.get('changeReason'), 'changeReason')}",
        f"<Root Cause>:{_line_text(data.get('rootCause'), 'rootCause')}",
        f"<Solution>:{_line_text(data.get('solution'), 'solution')}",
        f"<AI-Tool-Used>:{used}",
        f"<AI-Tool-Scenario>:{scenarios}",
        f"<AI-Tool-Detail>:{detail}",
        f"<Affected Function Name>:{_line_text(data.get('affectedFunctionName'), 'affectedFunctionName')}",
        f"<Applicable Project>:{_line_text(data.get('applicableProject'), 'applicableProject')}",
        f"<RN>:{rn}",
        f"<RN description>:{rn_desc}",
        "<<<Test Notes>>>",
        f"<Test-Proposal>:{proposal}",
        *test_lines,
        f"<Stress-Test>:{_yn_flag(data.get('stressTest'), 'stressTest', False)}",
        f"<HW-Test>:{_yn_flag(data.get('hwTest'), 'hwTest', False)}",
    ]
    message = "\n".join(lines) + "\n"
    validate_commit_message(message)
    return message


def validate_commit_message(raw: str) -> dict[str, object]:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("提交文案不能为空")
    normalized = raw.replace("\r\n", "\n")
    if "\r" in normalized:
        raise ValueError("提交文案包含孤立回车符 (CR)")
    if not normalized.endswith("\n"):
        normalized += "\n"
    if normalized.endswith("\n\n"):
        raise ValueError("提交文案末尾不得包含多余空行")

    lines = normalized[:-1].split("\n")
    for idx, line in enumerate(lines, start=1):
        if not line:
            raise ValueError(f"第 {idx} 行为空行，本模板不允许任何空白分隔行")
        if "```" in line:
            raise ValueError(f"第 {idx} 行不得包含 Markdown 代码块围栏")
        if re.search(r"[ \t]$", line):
            raise ValueError(f"第 {idx} 行末尾存在多余空格或制表符")
        if line.startswith("<Jira ID>:"):
            raise ValueError(f"第 {idx} 行包含 <Jira ID>，本模板已移除该字段")

    pos = 0
    header_match = HEADER_RE.match(lines[pos])
    if not header_match:
        raise ValueError("第 1 行必须为 <项目><功能块>:修改说明（冒号后不加空格）")
    pos += 1

    def take(prefix: str) -> str:
        nonlocal pos
        if pos >= len(lines):
            raise ValueError(f"缺少必填行：{prefix}")
        line = lines[pos]
        pos += 1
        if not line.startswith(prefix):
            raise ValueError(f"第 {pos} 行应以 {prefix} 开头，实际为：{line}")
        val = line[len(prefix) :]
        if not val.strip():
            raise ValueError(f"第 {pos} 行 {prefix} 内容不能为空")
        if val != val.strip():
            raise ValueError(f"第 {pos} 行 {prefix} 后存在多余首尾空格")
        return val

    def take_yn(prefix: str) -> str:
        val = take(prefix)
        if val not in ("Y", "N"):
            raise ValueError(f"{prefix} 只能填写 Y 或 N，实际为：{val}")
        return val

    def exact(expected: str) -> None:
        nonlocal pos
        if pos >= len(lines) or lines[pos] != expected:
            actual = lines[pos] if pos < len(lines) else "<EOF>"
            raise ValueError(f"第 {pos + 1} 行应为 {expected}，实际为：{actual}")
        pos += 1

    change_type = take("<Change Type>:")
    if change_type not in ALLOWED_CHANGE_TYPES:
        raise ValueError(f"<Change Type> 值无效：{change_type}（允许：{', '.join(ALLOWED_CHANGE_TYPES)}）")
    take("<Change Reason>:")
    take("<Root Cause>:")
    take("<Solution>:")

    ai_used = take_yn("<AI-Tool-Used>:")
    ai_scenario = take("<AI-Tool-Scenario>:")
    if ai_used == "N":
        if ai_scenario != "N/A":
            raise ValueError("<AI-Tool-Used>:N 时，<AI-Tool-Scenario> 必须为 N/A")
    else:
        parts = ai_scenario.split(" / ")
        if any(p not in ALLOWED_AI_SCENARIOS for p in parts) or len(set(parts)) != len(parts):
            raise ValueError(f"<AI-Tool-Scenario> 包含非法或重复枚举（允许：{', '.join(ALLOWED_AI_SCENARIOS)}）")
    take("<AI-Tool-Detail>:")
    take("<Affected Function Name>:")
    take("<Applicable Project>:")

    rn = take_yn("<RN>:")
    rn_desc = take("<RN description>:")
    if rn == "Y" and rn_desc == "无":
        raise ValueError("<RN>:Y 时，<RN description> 不能为“无”")

    exact("<<<Test Notes>>>")
    proposal = take_yn("<Test-Proposal>:")
    if proposal == "Y":
        take("范围：")
        take("步骤：")
        take("预期：")
    stress = take_yn("<Stress-Test>:")
    hw = take_yn("<HW-Test>:")

    if pos != len(lines):
        raise ValueError(f"第 {pos + 1} 行起存在多余或重复字段：{lines[pos]}")

    return {
        "ok": True,
        "header": lines[0],
        "project": header_match.group("project"),
        "module": header_match.group("module"),
        "summary": header_match.group("summary"),
        "change_type": change_type,
        "test_proposal": proposal,
        "stress_test": stress,
        "hw_test": hw,
        "normalized": normalized,
    }


def read_text_input(path_arg: str) -> str:
    if path_arg == "-":
        return sys.stdin.read()
    path = Path(path_arg)
    if not path.is_file():
        raise ValueError(f"输入文件不存在：{path}")
    return path.read_text(encoding="utf-8-sig")


def staged_file_list(repo: Path) -> list[str]:
    raw = run_git(repo, ["diff", "--cached", "--name-only", "-z"]).stdout
    return sorted(p.decode("utf-8", errors="replace").replace("\\", "/") for p in raw.split(b"\x00") if p)


def cmd_inspect(args: argparse.Namespace) -> dict[str, object]:
    target = args.repo.resolve()
    if not target.is_dir():
        raise ValueError(f"目录不存在：{target}")

    probe = run_git(target, ["rev-parse", "--show-toplevel"], check=False)
    if probe.returncode != 0:
        max_bytes = int(args.max_file_mb * 1024 * 1024)
        top_entries = sorted(p.name + ("/" if p.is_dir() else "") for p in target.iterdir())
        warnings: list[dict[str, str]] = []
        for item in sorted(target.rglob("*")):
            if item.is_file():
                rel = item.relative_to(target).as_posix()
                warnings.extend(_check_path_warnings(target, rel, "uninitialized", max_bytes, args.max_file_mb))
        out: dict[str, object] = {
            "ok": True,
            "is_git_repo": False,
            "path": str(target),
            **_project_root_flags(target),
            "top_entries": top_entries,
            "warning_count": len(warnings),
            "warnings_summary": summarize_warnings(warnings),
        }
        if args.full:
            out["warnings"] = warnings
        return out

    top, git_dir = resolve_repo(target)
    branch, detached, unborn = get_branch_info(top)
    in_progress = detect_in_progress(git_dir)
    status = parse_status(top)
    warnings = scan_warnings(top, status, args.max_file_mb)
    user_name = run_git(top, ["config", "user.name"], check=False).stdout.decode("utf-8", errors="replace").strip()
    user_email = run_git(top, ["config", "user.email"], check=False).stdout.decode("utf-8", errors="replace").strip()

    warn_paths = {w["path"] for w in warnings if w["kind"] == "build_artifact"}
    clean_unstaged = [x["path"] for x in status["unstaged"] if x["path"].replace("\\", "/") not in warn_paths]
    clean_untracked = [x["path"] for x in status["untracked"] if x["path"].replace("\\", "/") not in warn_paths]

    limit = None if args.full else args.limit
    out = {
        "ok": True,
        "is_git_repo": True,
        "repo": str(top),
        "branch": branch,
        "detached_head": detached,
        "unborn_branch": unborn,
        "in_progress": in_progress,
        **_project_root_flags(top),
        "remotes": get_remotes(top),
        "tags": get_tags(top),
        "author": {"name": user_name or None, "email": user_email or None},
        "counts": {
            "staged": len(status["staged"]),
            "unstaged": len(status["unstaged"]),
            "untracked": len(status["untracked"]),
            "warnings": len(warnings),
        },
        "staged": [x["path"] for x in status["staged"]][:limit],
        "clean_unstaged": clean_unstaged[:limit],
        "clean_untracked": clean_untracked[:limit],
        "warnings_summary": summarize_warnings(warnings),
    }
    if args.full:
        out["unstaged"] = status["unstaged"]
        out["untracked"] = status["untracked"]
        out["warnings"] = warnings
    return out


def cmd_render(args: argparse.Namespace) -> str:
    raw = read_text_input(args.input)
    return render_commit_message(json.loads(raw))


def cmd_check(args: argparse.Namespace) -> dict[str, object]:
    raw = read_text_input(args.message_file)
    result = validate_commit_message(raw)
    return {k: v for k, v in result.items() if k != "normalized"}


def cmd_commit(args: argparse.Namespace) -> dict[str, object]:
    top, git_dir = resolve_repo(args.repo)
    in_progress = detect_in_progress(git_dir)
    if in_progress:
        raise ValueError(f"仓库处于未完成操作状态 ({', '.join(in_progress)})，已中止提交")
    branch, detached, _ = get_branch_info(top)
    if detached and not args.allow_detached:
        raise ValueError("当前处于 detached HEAD 状态，已中止提交（确需提交请显式传 --allow-detached）")

    raw = read_text_input(args.message_file)
    validated = validate_commit_message(raw)
    approved_message = str(validated["normalized"])

    if args.stage:
        run_git(top, ["add", "--", *args.stage])

    actual_staged = staged_file_list(top)
    if not actual_staged:
        raise ValueError("暂存区为空，没有可提交的改动")

    if not args.allow_artifacts:
        blocked = [p for p in actual_staged if is_build_artifact(p)]
        if blocked:
            raise ValueError(
                f"检测到 {len(blocked)} 个编译/IDE产物已暂存，默认禁止提交上传：{blocked[:5]}"
                "（请先取消暂存并加入 .gitignore；若确需提交发布固件再显式传 --allow-artifacts）"
            )

    if args.expect_staged:
        expected = sorted(p.replace("\\", "/") for p in args.expect_staged)
        if actual_staged != expected:
            raise ValueError(f"暂存文件清单与已批准范围不一致，已中止提交。期望：{expected}；实际：{actual_staged}")

    run_git(top, ["-c", "commit.cleanup=verbatim", "commit", "-F", "-"], stdin_text=approved_message)

    commit_obj = git_text(top, ["cat-file", "commit", "HEAD"])
    boundary = commit_obj.find("\n\n")
    if boundary < 0:
        raise ValueError("提交已创建，但无法解析 HEAD 提交正文，请人工检查 git show HEAD，不要自动 amend 或 push")
    actual_message = commit_obj[boundary + 2 :].replace("\r\n", "\n")
    if actual_message != approved_message:
        raise ValueError(
            "提交已创建，但实际写入的 commit message 与已审核原文不一致（可能被 Git hook 修改）。"
            "请人工检查 HEAD，不要自动 amend、重提或 push"
        )

    short_hash = git_text(top, ["rev-parse", "--short", "HEAD"]).strip()
    full_hash = git_text(top, ["rev-parse", "HEAD"]).strip()
    return {
        "ok": True,
        "repo": str(top),
        "branch": branch or "HEAD (detached)",
        "commit": short_hash,
        "full_hash": full_hash,
        "staged_count": len(actual_staged),
        "header": validated["header"],
        "change_type": validated["change_type"],
        "verified": True,
    }


def cmd_publish(args: argparse.Namespace) -> dict[str, object]:
    top, _ = resolve_repo(args.repo)
    cur_branch = get_branch_info(top)[0]
    branch = args.branch or cur_branch
    if not branch:
        raise ValueError("无法确定推送分支，请通过 --branch 显式指定")

    remotes = get_remotes(top)
    if args.remote in remotes:
        if cur_branch and cur_branch != branch:
            run_git(top, ["branch", "-M", branch])
        run_git(top, ["push", "-u", args.remote, branch])
        url = remotes[args.remote].get("push") or remotes[args.remote].get("fetch")
        return {"ok": True, "action": "pushed_existing_remote", "remote": args.remote, "branch": branch, "url": url}

    if not args.name:
        raise ValueError(f"远程 {args.remote} 尚不存在，请指定 --name")
    gh = require_gh()

    # Check if a repo with the same name already exists on GitHub to avoid accidental overwrite/failure
    view = run_cmd([gh, "repo", "view", args.name, "--json", "name,url,visibility,isEmpty"], check=False)
    if view.returncode == 0:
        info = json.loads(view.stdout.decode("utf-8", errors="replace"))
        repo_url = info.get("url", "")
        if not args.bind_existing:
            raise ValueError(
                f"GitHub 上已存在同名仓库 {repo_url}（visibility={info.get('visibility')}, isEmpty={info.get('isEmpty')}）。"
                "为防止覆盖已有内容，请先向用户确认：推送到该仓库的新分支（传 --bind-existing --branch <新分支>）或更换新的 --name"
            )
        git_url = repo_url if repo_url.endswith(".git") else f"{repo_url}.git"
        run_git(top, ["remote", "add", args.remote, git_url])
        if cur_branch and cur_branch != branch:
            run_git(top, ["branch", "-M", branch])
        run_git(top, ["push", "-u", args.remote, branch])
        return {
            "ok": True,
            "action": "bound_existing_and_pushed",
            "repo_name": info.get("name", args.name),
            "remote": args.remote,
            "branch": branch,
            "url": repo_url,
        }

    if not args.visibility:
        raise ValueError(f"创建新仓库 {args.name} 需指定 --visibility (public/private)")
    vis_flag = "--public" if args.visibility == "public" else "--private"
    proc = run_cmd([gh, "repo", "create", args.name, vis_flag, "--source", str(top), "--remote", args.remote, "--push"])
    output = proc.stdout.decode("utf-8", errors="replace").strip()
    url = next((ln.strip() for ln in output.splitlines() if ln.strip().startswith("http")), output)
    return {
        "ok": True,
        "action": "created_and_pushed",
        "repo_name": args.name,
        "visibility": args.visibility,
        "remote": args.remote,
        "branch": branch,
        "url": url,
    }


def cmd_release(args: argparse.Namespace) -> dict[str, object]:
    top, _ = resolve_repo(args.repo)
    status = parse_status(top)
    dirty = len(status["staged"]) + len(status["unstaged"]) + len(status["untracked"])
    tags = get_tags(top)
    remotes = get_remotes(top)
    branch, detached, unborn = get_branch_info(top)

    issues: list[str] = []
    if unborn:
        issues.append("仓库尚无任何提交")
    if detached:
        issues.append("当前处于 detached HEAD")
    if dirty > 0:
        issues.append(f"工作区不干净（仍有 {dirty} 项未提交/未跟踪变更）")
    if args.tag in tags:
        issues.append(f"Tag {args.tag} 已存在")
    if args.remote not in remotes:
        issues.append(f"远程 {args.remote} 不存在")

    if args.dry_run:
        return {
            "ok": True,
            "ready": len(issues) == 0,
            "repo": str(top),
            "branch": branch,
            "tag": args.tag,
            "remote": args.remote,
            "existing_tags": tags,
            "issues": issues,
        }

    if issues:
        raise ValueError("不满足发版条件：" + "；".join(issues))
    if not args.title or not args.notes_file:
        raise ValueError("执行发版必须提供 --title 和 --notes-file")
    notes_path = Path(args.notes_file)
    if not notes_path.is_file():
        raise ValueError(f"发布说明文件不存在：{notes_path}")

    gh = require_gh()
    run_git(top, ["tag", "-a", args.tag, "-m", args.title])
    run_git(top, ["push", args.remote, args.tag])
    proc = run_cmd([gh, "release", "create", args.tag, "--title", args.title, "--notes-file", str(notes_path)], cwd=top, check=False)
    if proc.returncode != 0:
        # Try passing cwd via repo path by resolving owner/repo from remote URL if needed
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"Tag 已推送，但 gh release create 失败：{err}")
    url = proc.stdout.decode("utf-8", errors="replace").strip().splitlines()[-1].strip()
    return {"ok": True, "tag": args.tag, "title": args.title, "remote": args.remote, "release_url": url}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("env", help="只读检测 OS、Git、gh 版本与登录态")

    p_init = sub.add_parser("init", help="初始化 Git 仓库、设定分支并可选创建 .gitignore")
    p_init.add_argument("repo", type=Path)
    p_init.add_argument("--branch", default="main")
    p_init.add_argument("--gitignore", choices=("none", "keil", "generic"), default="none")

    p_inspect = sub.add_parser("inspect", help="只读巡检目录/仓库状态、远程、Tag 与聚合告警")
    p_inspect.add_argument("repo", type=Path)
    p_inspect.add_argument("--max-file-mb", type=float, default=10.0)
    p_inspect.add_argument("--limit", type=int, default=30)
    p_inspect.add_argument("--full", action="store_true", help="输出完整明细（默认聚合以节省 token）")

    p_render = sub.add_parser("render", help="按 JSON 渲染并校验嵌入式多行 commit 文案")
    p_render.add_argument("--input", default="-")

    p_check = sub.add_parser("check", help="校验嵌入式固定多行 commit 文案（无 Jira ID）")
    p_check.add_argument("--message-file", default="-")

    p_commit = sub.add_parser("commit", help="可选暂存指定文件后原样提交并回读校验 HEAD（不 push）")
    p_commit.add_argument("repo", type=Path)
    p_commit.add_argument("--message-file", required=True)
    p_commit.add_argument("--stage", nargs="*", help="获批后一并暂存的指定文件列表")
    p_commit.add_argument("--expect-staged", nargs="*", help="锁定已批准的暂存文件相对路径列表")
    p_commit.add_argument("--allow-artifacts", action="store_true", help="显式允许提交编译产物（默认拦截禁止上传）")
    p_commit.add_argument("--allow-detached", action="store_true")

    p_pub = sub.add_parser("publish", help="创建新 GitHub 仓库、绑定已有仓库或推送至已有远程")
    p_pub.add_argument("repo", type=Path)
    p_pub.add_argument("--name", help="GitHub 仓库名（已有本地远程时可省）")
    p_pub.add_argument("--visibility", choices=("public", "private"))
    p_pub.add_argument("--remote", default="origin")
    p_pub.add_argument("--branch")
    p_pub.add_argument("--bind-existing", action="store_true", help="经用户确认后绑定 GitHub 已存在的同名仓库并推送")

    p_rel = sub.add_parser("release", help="预检或执行创建 Tag、推送 Tag 与发布 GitHub Release")
    p_rel.add_argument("repo", type=Path)
    p_rel.add_argument("--tag", required=True)
    p_rel.add_argument("--title")
    p_rel.add_argument("--notes-file")
    p_rel.add_argument("--remote", default="origin")
    p_rel.add_argument("--dry-run", action="store_true", help="仅预检是否适合发版，不写 Git/GitHub")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "render":
            sys.stdout.write(cmd_render(args))
            return 0
        dispatch = {
            "env": cmd_env,
            "init": cmd_init,
            "inspect": cmd_inspect,
            "check": cmd_check,
            "commit": cmd_commit,
            "publish": cmd_publish,
            "release": cmd_release,
        }
        result = dispatch[args.command](args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
