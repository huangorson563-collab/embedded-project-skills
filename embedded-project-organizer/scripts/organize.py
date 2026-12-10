"""Organize complete delivery units in an embedded project (Windows, Python 3.9+)."""
import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

SKILL = Path(__file__).resolve().parents[1]
LAYOUT = (SKILL / "layout.txt").read_text(encoding="utf-8-sig").splitlines()
CATEGORIES = {Path(item).as_posix() for item in LAYOUT if item.strip()}
TOP = {Path(item).parts[0].casefold() for item in CATEGORIES}
METADATA = {".git", ".svn", ".hg"}


def linked(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 1024)


def checked(path):
    path = Path(os.path.abspath(path))
    for part in (*reversed(path.parents), path):
        if os.path.lexists(part) and linked(part):
            raise ValueError(f"请人工处理链接目录或文件：{part}")
    return path


def inventory(source, root):
    if not source.is_dir():
        return []
    return sorted((p for p in source.iterdir()
                   if p.name.casefold() not in METADATA
                   and not (source == root and
                            (p.name.casefold() in TOP or p.name.casefold() == "readme.md"))),
                  key=lambda p: p.name.casefold())


def package_category(path):
    """Only classify whole packages with recognizable names and evidence."""
    if linked(path) or not path.is_dir():
        return None
    tokens = set(re.findall(r"[a-z]+", path.name.casefold()))
    names = [p.name.casefold() for p in path.iterdir()]
    if "sdk" in tokens and any(n in {"examples", "samples", "include"} for n in names):
        return "04_Software/00_Ref/00_SDK"
    if "firmware" in tokens and "release" in tokens and any(n.endswith((".hex", ".bin")) for n in names):
        return "03_Firmware"
    return None


def signature(path):
    """Include file bytes, relative names and empty directories."""
    rows = {}
    def visit(node):
        if linked(node):
            raise ValueError(f"资料包内含链接：{node}")
        key = node.relative_to(path).as_posix()
        if node.is_dir():
            rows[key] = None
            for child in node.iterdir():
                visit(child)
        elif node.is_file():
            digest = hashlib.sha256()
            with node.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            rows[key] = digest.digest()
        else:
            raise ValueError(f"不支持的文件类型：{node}")
    visit(path)
    return rows


def destination(source, folder, expected):
    number = 1
    while True:
        name = source.name if number == 1 else f"{source.stem} ({number}){source.suffix}"
        target = checked(folder / name)
        if not target.exists():
            return target, False
        if signature(target) == expected:
            return target, True
        number += 1


def transfer(source, folder, move):
    before = signature(source)
    target, duplicate = destination(source, folder, before)
    if move and not duplicate:
        source.rename(target)
        if signature(target) != before:
            raise ValueError(f"移动后内容发生变化，请检查：{target}")
        return target, "moved"
    if not duplicate:
        # Stage only in the target folder. Windows rename refuses an existing target.
        with tempfile.TemporaryDirectory(prefix=".archive-", dir=folder) as temp:
            staged = Path(temp) / source.name
            if source.is_dir():
                shutil.copytree(source, staged, symlinks=True)
            else:
                shutil.copy2(source, staged, follow_symlinks=False)
            if signature(staged) != before:
                raise ValueError(f"副本校验失败：{source}")
            staged.rename(target)
    if move:
        if signature(source) != before or signature(target) != before:
            raise ValueError(f"内容已变动，保留来源：{source}")
        # No recursive delete. Unexpected new children prevent removal of their parent.
        for rel, value in sorted(before.items(), key=lambda row: len(Path(row[0]).parts), reverse=True):
            node = checked(source / rel)
            if value is None:
                node.rmdir()
            else:
                node.unlink()
    return target, "duplicate" if duplicate else ("moved" if move else "copied")


def replace_tree(doc, heading, block):
    """Replace just the text fence in the named section; retain user prose and links."""
    headers = []
    fence = None
    for match in re.finditer(r"^.*$", doc, re.M):
        line = match.group().strip()
        marker = re.match(r"^(`{3,}|~{3,})", line)
        if marker:
            run = marker[1]
            if fence is None:
                fence = run
            elif run.startswith(fence) and line == run:
                fence = None
        elif fence is None and re.match(r"^#{1,2}\s+", line):
            headers.append((line, match.start(), match.end()))
    for index, (title, _, start) in enumerate(headers):
        if title != heading:
            continue
        stop = headers[index + 1][1] if index + 1 < len(headers) else len(doc)
        section = doc[start:stop]
        old = re.search(r"^```text[ \t]*\n.*?^```[ \t]*$", section, re.M | re.S)
        if old:
            return doc[:start + old.start()] + block + doc[start + old.end():]
        return doc[:start] + "\n\n" + block + "\n" + doc[start:]
    return doc.rstrip("\n") + "\n\n" + heading + "\n\n" + block + "\n"


def refresh_readme(root):
    template = (SKILL / "assets/project-readme.md").read_text(encoding="utf-8-sig")
    fixed = re.search(r"^```text\n.*?^```", template, re.M | re.S)[0]
    fixed = fixed.replace("\n./\n", "\n" + root.name + "/\n", 1)
    # Read the existing tree helper explicitly as UTF-8, including on Windows PowerShell.
    cmd = ("$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"
           "& ([scriptblock]::Create([IO.File]::ReadAllText($env:ORG_TREE))) -ProjectRoot $env:ORG_ROOT")
    proc = subprocess.run([shutil.which("pwsh") or "powershell.exe", "-NoProfile", "-Command", cmd],
                          capture_output=True, encoding="utf-8", errors="replace",
                          env={**os.environ, "ORG_TREE": str(SKILL / "scripts/project-tree.ps1"),
                               "ORG_ROOT": str(root)})
    if proc.returncode:
        raise ValueError(proc.stderr.strip())
    file = checked(root / "README.md")
    raw = file.read_bytes() if file.exists() else b""
    doc = raw.decode("utf-8-sig").replace("\r\n", "\n") if raw else f"# {root.name}\n"
    new = replace_tree(doc, "## 固定分类说明", fixed)
    new = replace_tree(new, "## 实际目录树", "```text\n" + proc.stdout.rstrip() + "\n```")
    new = new.replace("<!-- 归档完成后，在此处用 text 代码块嵌入实际项目目录树。 -->", "")
    if b"\r\n" in raw:
        new = new.replace("\n", "\r\n")
    blob = new.encode("utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8")
    if raw != blob:
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as stream:
            tmp = Path(stream.name)
        try:
            tmp.write_bytes(blob)
            if (file.read_bytes() if file.exists() else b"") != raw:
                raise ValueError("README.md 已被其他程序更改，请重试")
            os.replace(tmp, file)
        finally:
            tmp.unlink(missing_ok=True)
    broken = []
    for href in re.findall(r"\[[^\]\n]*\]\((<[^>]+>|[^)\s]+)\)", new):
        path = unquote(href.strip("<>").split("#", 1)[0])
        if path and not re.match(r"^(?:[a-zA-Z][\w+.-]*:|//)", path) and not (root / path).exists():
            broken.append(href)
    return broken


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["scan", "init", "apply"])
    parser.add_argument("project", type=Path)
    parser.add_argument("--source", type=Path, help="外部来源目录，保留原件")
    parser.add_argument("--plan", type=Path, help="UTF-8 JSON：来源项目名到分类路径的映射")
    parser.add_argument("--copy", action="store_true", help="就地归档时也保留原件")
    parser.add_argument("--auto", action="store_true", help="归档可识别的完整 SDK 和固件发布包")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--details", action="store_true", help="scan 逐项预览判定结果")
    args = parser.parse_args()
    root = checked(args.project)
    if root == root.parent:
        raise ValueError("请指定具体项目目录")
    source = checked(args.source) if args.source else root
    if args.source and not source.is_dir():
        raise ValueError(f"资料来源目录不存在：{source}")
    if source != root and (root in source.parents or source in root.parents):
        raise ValueError("外部来源和目标项目目录不能互相包含")
    entries = {p.name: p for p in inventory(source, root)}
    if args.offset < 0 or args.limit < 1:
        parser.error("offset 应非负，limit 应大于零")
    if args.action != "apply" and (args.plan or args.auto):
        parser.error("--plan 和 --auto 用于 apply")
    if args.action == "scan":
        if args.details:
            page = list(entries.items())[args.offset:args.offset + args.limit]
            return {"total": len(entries), "items": {n: package_category(p) for n, p in page}}
        ready = Counter()
        pending = []
        for name, entry in entries.items():
            category = package_category(entry)
            if category:
                ready[category] += 1
            else:
                pending.append(name + ("/" if entry.is_dir() else ""))
        return {"auto": ready, "pending_count": len(pending),
                "pending": pending[args.offset:args.offset + args.limit]}
    if args.action == "apply" and not (args.plan or args.auto):
        parser.error("apply 需要 --auto 或 --plan")
    jobs = []
    plan = {}
    if args.auto:
        plan = {name: cat for name, p in entries.items() if (cat := package_category(p))}
    if args.plan:
        plan_path = checked(args.plan)
        overrides = json.loads(plan_path.read_text(encoding="utf-8-sig"))
        if not isinstance(overrides, dict):
            raise ValueError("清单应为 JSON 对象")
        plan.update(overrides)
    for name, category in plan.items():
        if name not in entries or (args.plan and entries[name] == plan_path):
            raise ValueError(f"无效的来源：{name}")
        if category is not None:
            if category not in CATEGORIES:
                raise ValueError(f"无效的分类：{category}")
            jobs.append((checked(entries[name]), checked(root / category)))
    for item in sorted(CATEGORIES):
        checked(root / item).mkdir(parents=True, exist_ok=True)
    counts = Counter()
    renamed = {}
    errors = {}
    for src, folder in jobs:
        try:
            target, status = transfer(src, folder, source == root and not args.copy)
            counts[status] += 1
            if target.name != src.name or status == "duplicate":
                renamed[src.name] = target.relative_to(root).as_posix()
        except (OSError, ValueError) as exc:
            errors[src.name] = str(exc)
    broken = refresh_readme(root)
    report = {"project": str(root), "categories": len(CATEGORIES), **counts}
    if broken:
        report["missing_readme_links"] = broken
    if renamed:
        report["conflicts_or_duplicates"] = renamed
    if errors:
        report["errors"] = errors
    return report


if __name__ == "__main__":
    try:
        result = main()
    except (OSError, ValueError, TypeError) as error:
        sys.exit(str(error))
    print(json.dumps(result, ensure_ascii=False))
    sys.exit(int(bool(result.get("errors"))))
