"""Offline unit and integration tests for safe_commit.py (Python 3.9+, stdlib only)."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import safe_commit as sc  # noqa: E402


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr or proc.stdout}")
    return proc.stdout


def init_temp_repo(base: Path) -> Path:
    repo = base / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test Engineer")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "core.autocrlf", "false")
    return repo


def sample_payload(**overrides):
    base = {
        "project": "09_FreeRTOS_Queue_Led",
        "module": "BSP_Key_Led",
        "summary": "新增LED队列任务并解耦按键任务模块",
        "changeType": "new requirements",
        "changeReason": "解耦按键任务并新增LED队列控制",
        "rootCause": "原有按键任务耦合在main.c中且缺少独立LED模块",
        "solution": "新增BSP/led模块并将key_task_func迁移至BSP/key",
        "aiToolUsed": True,
        "aiToolScenarios": ["Code Inspection"],
        "aiToolDetail": "审阅代码差异并生成规范提交文案",
        "affectedFunctionName": "main / key_task_func / led_task_func",
        "applicableProject": "09_FreeRTOS_Queue_Led (STM32F411)",
        "rn": False,
        "testProposal": True,
        "testScope": "STM32F411按键触发与LED翻转",
        "testSteps": "烧录后按下按键观察串口日志与LED",
        "testExpected": "队列日志正常且LED同步翻转",
        "stressTest": False,
        "hwTest": False,
    }
    base.update(overrides)
    return base


class TestRenderAndValidate(unittest.TestCase):
    def test_render_all_change_types_and_no_test_proposal(self):
        for ctype in sc.ALLOWED_CHANGE_TYPES:
            with self.subTest(change_type=ctype):
                msg = sc.render_commit_message(sample_payload(changeType=ctype))
                res = sc.validate_commit_message(msg)
                self.assertTrue(res["ok"])
                self.assertEqual(res["change_type"], ctype)
                self.assertNotIn("<Jira ID>:", msg)

        data_n = sample_payload(
            changeType="docs",
            aiToolUsed=False,
            aiToolScenarios=None,
            aiToolDetail=None,
            testProposal=False,
            testScope=None,
            testSteps=None,
            testExpected=None,
        )
        msg_n = sc.render_commit_message(data_n)
        self.assertNotIn("范围：", msg_n)
        self.assertIn("<AI-Tool-Scenario>:N/A", msg_n)

    def test_reject_invalid_messages(self):
        valid_msg = sc.render_commit_message(sample_payload())

        with_jira = valid_msg.replace("<AI-Tool-Used>:", "<Jira ID>:ABC-123\n<AI-Tool-Used>:")
        with self.assertRaises(ValueError) as ctx:
            sc.validate_commit_message(with_jira)
        self.assertIn("Jira ID", str(ctx.exception))

        with_blank = valid_msg.replace("<<<Test Notes>>>", "\n<<<Test Notes>>>")
        with self.assertRaises(ValueError):
            sc.validate_commit_message(with_blank)

        bad_type = valid_msg.replace("<Change Type>:new requirements", "<Change Type>:feature")
        with self.assertRaises(ValueError):
            sc.validate_commit_message(bad_type)

        bad_header = valid_msg.replace(">:新增", ">: 新增", 1)
        with self.assertRaises(ValueError):
            sc.validate_commit_message(bad_header)

        bad_rn = valid_msg.replace("<RN>:N", "<RN>:Y")
        with self.assertRaises(ValueError):
            sc.validate_commit_message(bad_rn)

        bad_ws = valid_msg.replace("<HW-Test>:N\n", "<HW-Test>:N \n")
        with self.assertRaises(ValueError):
            sc.validate_commit_message(bad_ws)


class TestEnvInitInspectCommitRelease(unittest.TestCase):
    def test_env_command_reports_git_and_os(self):
        ns = sc.build_parser().parse_args(["env"])
        report = sc.cmd_env(ns)
        self.assertTrue(report["ok"])
        self.assertTrue(report["git"]["installed"])
        self.assertIn("os", report)
        self.assertIn("gh", report)

    def test_init_and_uninitialized_inspect(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "new_proj"
            proj.mkdir()
            (proj / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
            (proj / "JLinkLog.txt").write_text("log\n", encoding="utf-8")

            rep0 = sc.cmd_inspect(sc.build_parser().parse_args(["inspect", str(proj)]))
            self.assertFalse(rep0["is_git_repo"])
            self.assertIn("build_artifact", rep0["warnings_summary"])

            init_res = sc.cmd_init(sc.build_parser().parse_args(["init", str(proj), "--branch", "dev", "--gitignore", "keil"]))
            self.assertTrue(init_res["ok"])
            self.assertEqual(init_res["branch"], "dev")
            self.assertEqual(init_res["gitignore"], "created_keil")
            self.assertTrue((proj / ".gitignore").is_file())

    def test_inspect_compact_summary_and_full_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = init_temp_repo(Path(tmp))
            (repo / ".env").write_text("DEBUG=1\n", encoding="utf-8")
            (repo / "JLinkLog.txt").write_text("log\n", encoding="utf-8")
            (repo / "demo.uvguix.76530").write_text("gui\n", encoding="utf-8")
            for idx in range(8):
                (repo / f"f{idx}.o").write_bytes(b"\x00")
            fake_token = "ghp_" + "A" * 24
            (repo / "config.c").write_text(
                f'const char *t = "{fake_token}";\nconst char *p = "C:\\\\Users\\\\alice\\\\secret";\n',
                encoding="utf-8",
            )
            git(repo, "add", "config.c")

            compact = sc.cmd_inspect(sc.build_parser().parse_args(["inspect", str(repo)]))
            self.assertNotIn("warnings", compact)
            summary = compact["warnings_summary"]
            self.assertEqual(summary["build_artifact"]["count"], 10)
            self.assertLessEqual(len(summary["build_artifact"]["samples"]), 5)
            self.assertIn("sensitive_file", summary)
            self.assertIn("secret_pattern", summary)
            self.assertIn("local_path_privacy", summary)
            self.assertNotIn(fake_token, json.dumps(compact, ensure_ascii=False))

    def test_commit_stage_flag_and_release_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = init_temp_repo(base)
            (repo / "main.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")

            msg_file = base / "msg.txt"
            msg_file.write_text(sc.render_commit_message(sample_payload(changeType="bug fix")), encoding="utf-8")

            # Single-call stage + commit + verify
            res = sc.cmd_commit(sc.build_parser().parse_args([
                "commit", str(repo), "--message-file", str(msg_file),
                "--stage", "main.c", "--expect-staged", "main.c",
            ]))
            self.assertTrue(res["ok"])
            self.assertTrue(res["verified"])
            self.assertEqual(res["change_type"], "bug fix")

            # Build artifact (.hex / .o) must be blocked by default
            (repo / "fw.hex").write_text(":00000001FF\n", encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                sc.cmd_commit(sc.build_parser().parse_args([
                    "commit", str(repo), "--message-file", str(msg_file), "--stage", "fw.hex"
                ]))
            self.assertIn("编译/IDE产物", str(ctx.exception))
            git(repo, "reset", "HEAD", "--", "fw.hex")
            (repo / "fw.hex").unlink()

            # Release dry-run without remote -> not ready
            rel1 = sc.cmd_release(sc.build_parser().parse_args(["release", str(repo), "--tag", "v0.1.0", "--dry-run"]))
            self.assertFalse(rel1["ready"])

            # Add remote -> ready
            git(repo, "remote", "add", "origin", "https://github.com/example/demo.git")
            rel2 = sc.cmd_release(sc.build_parser().parse_args(["release", str(repo), "--tag", "v0.1.0", "--dry-run"]))
            self.assertTrue(rel2["ready"])

            # Duplicate tag -> not ready
            git(repo, "tag", "v0.1.0")
            rel3 = sc.cmd_release(sc.build_parser().parse_args(["release", str(repo), "--tag", "v0.1.0", "--dry-run"]))
            self.assertFalse(rel3["ready"])

    def test_commit_detects_hook_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = init_temp_repo(base)
            hook = repo / ".git" / "hooks" / "commit-msg"
            hook.write_text("#!/bin/sh\necho 'tampered' >> \"$1\"\n", encoding="utf-8")
            if os.name != "nt":
                hook.chmod(hook.stat().st_mode | stat.S_IXUSR)

            (repo / "a.txt").write_text("hello\n", encoding="utf-8")
            msg_file = base / "msg.txt"
            msg_file.write_text(sc.render_commit_message(sample_payload(changeType="chore")), encoding="utf-8")

            ns = sc.build_parser().parse_args(["commit", str(repo), "--message-file", str(msg_file), "--stage", "a.txt"])
            with self.assertRaises(ValueError) as ctx:
                sc.cmd_commit(ns)
            self.assertIn("不一致", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
