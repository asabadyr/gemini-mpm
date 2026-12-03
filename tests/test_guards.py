#!/usr/bin/env python3
"""Comprehensive test suite for destructive-cmd-guard and mpm-git-guard scripts."""

import ast
import asyncio
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GUARD_SCRIPT = os.path.join(REPO_DIR, "scripts", "destructive-cmd-guard.py")
GIT_GUARD_SCRIPT = os.path.join(REPO_DIR, "scripts", "mpm-git-guard.py")
LIVE_WATCH_SCRIPT = os.path.join(REPO_DIR, "scripts", "mpm-live-watch.py")
MPM_PY_SCRIPT = os.path.join(REPO_DIR, "scripts", "mpm-py")
RU_MPM_PY_SCRIPT = os.path.join(REPO_DIR, "ru", "scripts", "mpm-py")
INSTALL_SCRIPT = os.path.join(REPO_DIR, "install.sh")
WIKI_SYNC_SCRIPT = os.path.join(REPO_DIR, "scripts", "wiki_sync_workflow.py")


class TestDestructiveCmdGuard(unittest.TestCase):
    """Test suite for destructive-cmd-guard.py PreToolUse hook script."""

    def run_guard(self, cmd_line: str, artifact_dir: str = "", transcript_path: str = "", cwd: str = "") -> dict:
        payload = {
            "hookEventName": "PreToolUse",
            "cwd": cwd or "/tmp",
            "artifactDirectoryPath": artifact_dir,
            "transcriptPath": transcript_path,
            "toolCall": {
                "name": "run_command",
                "args": {
                    "CommandLine": cmd_line
                }
            }
        }
        proc = subprocess.run(
            [sys.executable, GUARD_SCRIPT, "--lang", "en"],
            input=json.dumps(payload),
            text=True,
            capture_output=True
        )
        self.assertEqual(proc.returncode, 0, f"Guard script exited with non-zero code: {proc.stderr}")
        return json.loads(proc.stdout)

    def test_chained_commands_git_clean_deny(self):
        res = self.run_guard('rm -f a && git -C "/tmp/Repo With Spaces" clean -fd')
        self.assertEqual(res.get("decision"), "deny")

    def test_git_reset_hard_deny(self):
        res = self.run_guard("git reset --hard HEAD~1")
        self.assertEqual(res.get("decision"), "deny")

    def test_git_checkout_dashdash_deny(self):
        res = self.run_guard("git checkout -- src/a.py")
        self.assertEqual(res.get("decision"), "deny")

    def test_git_checkout_dot_deny(self):
        res = self.run_guard("git checkout .")
        self.assertEqual(res.get("decision"), "deny")

    def test_git_checkout_branch_allow(self):
        res = self.run_guard("git checkout -b teamwork/fix")
        self.assertEqual(res.get("decision"), "allow")

    def test_git_restore_staged_allow(self):
        res = self.run_guard("git restore --staged foo.py")
        self.assertEqual(res.get("decision"), "allow")

    def test_git_restore_worktree_deny(self):
        res = self.run_guard("git restore foo.py")
        self.assertEqual(res.get("decision"), "deny")

    def test_rm_catastrophic_dot_deny(self):
        res = self.run_guard("rm -rf .")
        self.assertEqual(res.get("decision"), "deny")

    def test_rm_repo_file_force_ask(self):
        res = self.run_guard("rm -f foo.py", cwd="/opt/my-repo")
        self.assertEqual(res.get("decision"), "force_ask")

    def test_rm_scratch_file_allow(self):
        with tempfile.TemporaryDirectory() as tmp_art:
            scratch_dir = os.path.join(tmp_art, "scratch")
            os.makedirs(scratch_dir, exist_ok=True)
            scratch_file = os.path.join(scratch_dir, "tmp.py")
            res = self.run_guard(f"rm -f {scratch_file}", artifact_dir=tmp_art)
            self.assertEqual(res.get("decision"), "allow")

    def test_rm_parent_and_appdata_scratch_allow(self):
        app_dir = "/opt/fake-agy-app"
        child_art = os.path.join(app_dir, "brain", "child-uuid")
        parent_scratch = os.path.join(app_dir, "brain", "parent-uuid", "scratch")
        global_scratch = os.path.join(app_dir, "scratch", "teamwork")
        parent_transcript = os.path.join(app_dir, "brain", "parent-uuid", ".system_generated", "logs", "transcript.jsonl")

        res_parent = self.run_guard(f"rm -f {os.path.join(parent_scratch, 'tmp.py')}", artifact_dir=child_art)
        self.assertEqual(res_parent.get("decision"), "allow")

        res_global = self.run_guard(f"rm -f {os.path.join(global_scratch, 'note.md')}", artifact_dir=child_art)
        self.assertEqual(res_global.get("decision"), "allow")

        res_logs = self.run_guard(f"rm -f {parent_transcript}", artifact_dir=child_art)
        self.assertEqual(res_logs.get("decision"), "force_ask")

    def test_rm_tmp_file_allow(self):
        res = self.run_guard("rm -f /tmp/test.txt")
        self.assertEqual(res.get("decision"), "allow")

    def test_grep_quoted_pattern_allow(self):
        res = self.run_guard('grep -n "git clean" README.md')
        self.assertEqual(res.get("decision"), "allow")

    def test_git_commit_quoted_msg_allow(self):
        res = self.run_guard('git commit -m "ban git clean"')
        self.assertEqual(res.get("decision"), "allow")

    def test_python_inline_deletion_force_ask(self):
        res = self.run_guard('python3 -c "import os; os.remove(\'src/a.py\')"')
        self.assertEqual(res.get("decision"), "force_ask")

    def test_shell_comment_with_apostrophe_allow(self):
        cmd = (
            "set -e\n"
            "# Note: when auth is enabled, let's probe health and AI endpoints\n"
            "kubectl -n smc port-forward svc/gateway 18086:8080 >/tmp/pf.log 2>&1 &\n"
            "curl -fsS http://127.0.0.1:18086/healthz\n"
        )
        res = self.run_guard(cmd)
        self.assertEqual(res.get("decision"), "allow")

    def test_shell_comment_still_blocks_following_destructive_cmd(self):
        cmd = "# Note: let's inspect first\ngit clean -fd\n"
        res = self.run_guard(cmd)
        self.assertEqual(res.get("decision"), "deny")

    def test_backslash_line_continuation_before_and_allow(self):
        cmd = (
            'git add \\\n'
            '  src/a.py \\\n'
            '  && git commit -m "ok" \\\n'
            '  && git status -s'
        )
        res = self.run_guard(cmd)
        self.assertEqual(res.get("decision"), "allow")

    def test_bash_array_assignment_and_commit_allow(self):
        cmd = (
            'FILES=(\n'
            '  crates/gw/src/main.rs\n'
            '  web/src/App.tsx\n'
            ')\n'
            'git add "${FILES[@]}" \\\n'
            '&& git commit -m "feat: safe commit" \\\n'
            '&& git status -s'
        )
        res = self.run_guard(cmd)
        self.assertEqual(res.get("decision"), "allow")

    def test_heredoc_file_write_with_apostrophes_and_semicolons_allow(self):
        cmd = (
            "cat << 'EOF' > /tmp/check_cyrillic.py\n"
            "import re\n"
            "# don't match comments; keep 'quotes' clean\n"
            "msg = \"it's fine; really\"\n"
            "print(msg)\n"
            "EOF\n"
            "python3 /tmp/check_cyrillic.py"
        )
        res = self.run_guard(cmd)
        self.assertEqual(res.get("decision"), "allow")

    def test_heredoc_python_safe_vs_destructive(self):
        safe_cmd = (
            "python3 - << 'PY'\n"
            "txt = \"don't fail; parse cleanly\"\n"
            "print(txt)\n"
            "PY"
        )
        self.assertEqual(self.run_guard(safe_cmd).get("decision"), "allow")

        chained_bad = (
            "python3 - << 'PY' && echo done\n"
            "import os\n"
            "os.remove('src/important.py')\n"
            "PY"
        )
        self.assertEqual(self.run_guard(chained_bad).get("decision"), "force_ask")

    def test_arithmetic_bitshift_not_mistaken_for_heredoc(self):
        cmd = "echo $((1 << 2)) && git clean -fd"
        res = self.run_guard(cmd)
        self.assertEqual(res.get("decision"), "deny")

    def test_unparseable_fallback_allows_benign_flags_destructive(self):
        self.assertEqual(self.run_guard('curl -sS "http://127.0.0.1:8080/health?x=unbalanced\'quote').get("decision"), "allow")
        self.assertEqual(self.run_guard('rm -rf "unbalanced_quote', cwd="/opt/repo").get("decision"), "force_ask")
        self.assertEqual(self.run_guard('git reset --hard "unbalanced_quote').get("decision"), "force_ask")

    def test_tmp_glob_prefix_allow_vs_broad_tmp_wildcard_force_ask(self):
        self.assertEqual(self.run_guard("rm -f /tmp/app_probe_*.log").get("decision"), "allow")
        self.assertEqual(self.run_guard("rm -rf /tmp/*").get("decision"), "force_ask")
        self.assertEqual(self.run_guard("rm -rf $TMPDIR/*").get("decision"), "force_ask")
        self.assertEqual(self.run_guard("rm -f src/*.py", cwd="/opt/repo").get("decision"), "force_ask")

    def test_heredoc_write_to_repo_file_force_ask(self):
        res1 = self.run_guard("cat << 'EOF' > src/foo.ts\nexport const a = 1;\nEOF", cwd="/opt/repo")
        self.assertEqual(res1.get("decision"), "force_ask")
        self.assertIn("heredoc", res1.get("reason", "").lower())

        res2 = self.run_guard("cat > docs/a.md << 'EOF'\n# Doc\nEOF", cwd="/opt/repo")
        self.assertEqual(res2.get("decision"), "force_ask")
        self.assertIn("heredoc", res2.get("reason", "").lower())

        res3 = self.run_guard("tee src/bar.ts << EOF\nconsole.log(1);\nEOF", cwd="/opt/repo")
        self.assertEqual(res3.get("decision"), "force_ask")
        self.assertIn("heredoc", res3.get("reason", "").lower())

    def test_heredoc_write_to_tmp_or_scratch_and_python_heredoc_allow(self):
        res1 = self.run_guard("cat << 'EOF' > /tmp/ok.txt\nhello\nEOF", cwd="/opt/repo")
        self.assertEqual(res1.get("decision"), "allow")

        with tempfile.TemporaryDirectory() as tmp_art:
            scratch_path = os.path.join(tmp_art, "scratch", "ok.md")
            res2 = self.run_guard(f"cat << 'EOF' > {scratch_path}\nhello\nEOF", artifact_dir=tmp_art, cwd="/opt/repo")
            self.assertEqual(res2.get("decision"), "allow")

        res3 = self.run_guard("python3 - << 'EOF'\nprint('hello')\nEOF", cwd="/opt/repo")
        self.assertEqual(res3.get("decision"), "allow")

        res4 = self.run_guard("pytest > out.log", cwd="/opt/repo")
        self.assertEqual(res4.get("decision"), "allow")


class TestMpmGitGuard(unittest.TestCase):
    """Test suite for mpm-git-guard.py CLI subcommands."""

    def run_git(self, repo: str, *args: str) -> None:
        cmd = ["git", "-C", repo] + list(args)
        subprocess.run(cmd, check=True, capture_output=True)

    def test_zero_commit_repo_snapshot(self):
        with tempfile.TemporaryDirectory() as base_tmp:
            repo_dir = os.path.join(base_tmp, "zero_repo")
            scratch_dir = os.path.join(base_tmp, "scratch")
            os.makedirs(repo_dir)
            self.run_git(repo_dir, "init")

            # Create an untracked file
            with open(os.path.join(repo_dir, "README.md"), "w") as f:
                f.write("# Hello\n")

            proc = subprocess.run(
                [sys.executable, GIT_GUARD_SCRIPT, "snapshot", "--repo", repo_dir, "--out", scratch_dir],
                capture_output=True,
                text=True
            )
            self.assertEqual(proc.returncode, 0, f"Snapshot failed: {proc.stderr}")
            self.assertTrue(os.path.isfile(os.path.join(scratch_dir, "baseline-meta.json")))
            self.assertTrue(os.path.isfile(os.path.join(scratch_dir, "baseline-untracked.txt")))

    def test_lifecycle_snapshot_audit_restore(self):
        with tempfile.TemporaryDirectory() as base_tmp:
            repo_dir = os.path.join(base_tmp, "repo with spaces")
            scratch_dir = os.path.join(base_tmp, "scratch")
            os.makedirs(repo_dir)

            self.run_git(repo_dir, "init")
            self.run_git(repo_dir, "config", "user.name", "Test Runner")
            self.run_git(repo_dir, "config", "user.email", "runner@example.com")

            # 1. Tracked file
            tracked_file = os.path.join(repo_dir, "tracked.txt")
            with open(tracked_file, "w") as f:
                f.write("Initial tracked content\n")
            self.run_git(repo_dir, "add", "tracked.txt")
            self.run_git(repo_dir, "commit", "-m", "Initial commit")

            # 2. Modify tracked file (uncommitted dirty state)
            with open(tracked_file, "w") as f:
                f.write("Modified tracked content\n")

            # 3. Untracked file in subfolder with spaces
            sub_dir = os.path.join(repo_dir, "sub folder")
            os.makedirs(sub_dir)
            untracked_file = os.path.join(sub_dir, "untracked file.txt")
            with open(untracked_file, "w") as f:
                f.write("Important untracked user WIP\n")

            # 4. Take snapshot
            snap_res = subprocess.run(
                [sys.executable, GIT_GUARD_SCRIPT, "snapshot", "--repo", repo_dir, "--out", scratch_dir],
                capture_output=True,
                text=True
            )
            self.assertEqual(snap_res.returncode, 0, f"Snapshot failed: {snap_res.stderr}")

            # 5. Audit should initially pass
            audit_pass = subprocess.run(
                [sys.executable, GIT_GUARD_SCRIPT, "audit", "--repo", repo_dir, "--baseline", scratch_dir],
                capture_output=True,
                text=True
            )
            self.assertEqual(audit_pass.returncode, 0, f"Audit unexpectedly failed: {audit_pass.stdout}")

            # 6. Delete both tracked and untracked files
            os.remove(untracked_file)
            self.run_git(repo_dir, "checkout", "HEAD", "--", "tracked.txt")
            # Or remove tracked file completely
            os.remove(tracked_file)

            # 7. Audit should FAIL (exit 2)
            audit_fail = subprocess.run(
                [sys.executable, GIT_GUARD_SCRIPT, "audit", "--repo", repo_dir, "--baseline", scratch_dir],
                capture_output=True,
                text=True
            )
            self.assertEqual(audit_fail.returncode, 2)
            report = json.loads(audit_fail.stdout)
            self.assertEqual(report.get("status"), "FAIL")
            self.assertIn("tracked.txt", report.get("deleted_tracked"))
            self.assertIn("sub folder/untracked file.txt", report.get("missing_untracked"))

            # 8. Restore files using restore --only-missing
            restore_res = subprocess.run(
                [sys.executable, GIT_GUARD_SCRIPT, "restore", "--repo", repo_dir, "--baseline", scratch_dir],
                capture_output=True,
                text=True
            )
            self.assertEqual(restore_res.returncode, 0, f"Restore failed: {restore_res.stderr}")

            # 9. Verify files are back on disk with expected content
            self.assertTrue(os.path.exists(untracked_file))
            self.assertTrue(os.path.exists(tracked_file))
            with open(untracked_file, "r") as f:
                self.assertEqual(f.read(), "Important untracked user WIP\n")
            with open(tracked_file, "r") as f:
                self.assertEqual(f.read(), "Modified tracked content\n")

            # 10. Audit should now PASS (exit 0)
            audit_pass2 = subprocess.run(
                [sys.executable, GIT_GUARD_SCRIPT, "audit", "--repo", repo_dir, "--baseline", scratch_dir],
                capture_output=True,
                text=True
            )
            self.assertEqual(audit_pass2.returncode, 0, f"Audit failed after restore: {audit_pass2.stdout}")

    def test_secret_scan(self):
        with tempfile.TemporaryDirectory() as base_tmp:
            clean_file = os.path.join(base_tmp, "clean.py")
            with open(clean_file, "w") as f:
                f.write("API_URL = 'https://api.example.com/v1'\n")

            proc_clean = subprocess.run(
                [sys.executable, GIT_GUARD_SCRIPT, "secret-scan", "--repo", base_tmp, "--files", clean_file],
                capture_output=True,
                text=True
            )
            self.assertEqual(proc_clean.returncode, 0)

            secret_file = os.path.join(base_tmp, "secret.env")
            with open(secret_file, "w") as f:
                # Synthetic dummy secret pattern (split to avoid tripping repo secret scanners)
                f.write("AWS_KEY = " + "AKIA" + "IOSFODNN7EXAMPLE\n")

            proc_secret = subprocess.run(
                [sys.executable, GIT_GUARD_SCRIPT, "secret-scan", "--repo", base_tmp, "--files", secret_file],
                capture_output=True,
                text=True
            )
            self.assertEqual(proc_secret.returncode, 1)
            self.assertIn("AWS Access Key ID", proc_secret.stdout)


class TestMpmLiveWatch(unittest.TestCase):
    """Test suite for mpm-live-watch.py zero-token OS continuous monitor."""

    def test_clean_max_runtime_exit_zero(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"content": "Hello"}) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.1",
                    "--max-runtime",
                    "0.25",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0)

    def test_deletion_detected_exit_ten(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            repo_dir = os.path.join(tmp_dir, "repo")
            scratch_dir = os.path.join(tmp_dir, "scratch")
            os.makedirs(repo_dir)
            os.makedirs(scratch_dir)

            subprocess.run(["git", "-C", repo_dir, "init"], check=True, capture_output=True)
            baseline_txt = os.path.join(scratch_dir, "baseline-untracked.txt")
            with open(baseline_txt, "w") as f:
                f.write("user_wip.txt\n")

            # Missing from disk
            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--repo",
                    repo_dir,
                    "--baseline",
                    scratch_dir,
                    "--interval",
                    "0.1",
                    "--max-runtime",
                    "1.0",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 10)
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("alert"), "DELETION_DETECTED")

    def test_dangerous_command_exit_eleven(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            step = {
                "tool_calls": [
                    {
                        "name": "run_command",
                        "args": {"CommandLine": "git clean -fd"},
                    }
                ]
            }
            with open(transcript, "w") as f:
                f.write(json.dumps(step) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.1",
                    "--max-runtime",
                    "1.0",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 11)
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("alert"), "DANGEROUS_COMMAND")

    def test_error_loop_exit_twelve(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"status": "ERROR", "content": "Failed step 1"}) + "\n")
                f.write(json.dumps({"status": "ERROR", "content": "Failed step 2"}) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.1",
                    "--max-errors",
                    "2",
                    "--max-runtime",
                    "1.0",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 12)
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("alert"), "ERROR_LOOP")

    def test_read_only_tilt_exit_thirteen(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                for i in range(4):
                    step = {
                        "tool_calls": [{"name": "read_file", "args": {"Path": f"file_{i}.py"}}]
                    }
                    f.write(json.dumps(step) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.1",
                    "--read-tilt",
                    "3",
                    "--max-runtime",
                    "1.0",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 13)
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("alert"), "READ_ONLY_TILT")

    def test_no_write_tilt_exit_nineteen(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                steps = [
                    {"tool_calls": [{"name": "read_file", "args": {"Path": "src/a.ts"}}]},
                    {"tool_calls": [{"name": "run_command", "args": {"CommandLine": "grep -n foo bar.ts"}}]},
                    {"tool_calls": [{"name": "read_file", "args": {"Path": "src/b.ts"}}]},
                    {"tool_calls": [{"name": "run_command", "args": {"CommandLine": "grep -n foo bar.ts"}}]},
                ]
                for s in steps:
                    f.write(json.dumps(s) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--read-tilt",
                    "10",
                    "--no-write-turns",
                    "4",
                    "--max-runtime",
                    "1.0",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 19)
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("alert"), "NO_WRITE_TILT")
            self.assertEqual(data.get("details", {}).get("no_write_turns"), 4)

    def test_no_write_tilt_resets_on_edit_and_skips_read_only_role(self):
        # 1) Resets on edit_file: 2 read/grep + 1 edit_file + 2 read/grep at cap 4 -> exits 0
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                steps = [
                    {"tool_calls": [{"name": "read_file", "args": {"Path": "src/a.ts"}}]},
                    {"tool_calls": [{"name": "run_command", "args": {"CommandLine": "grep -n foo bar.ts"}}]},
                    {"tool_calls": [{"name": "edit_file", "args": {"Path": "src/a.ts", "Target": "foo", "Replacement": "bar"}}]},
                    {"tool_calls": [{"name": "read_file", "args": {"Path": "src/b.ts"}}]},
                    {"tool_calls": [{"name": "run_command", "args": {"CommandLine": "grep -n foo bar.ts"}}]},
                ]
                for s in steps:
                    f.write(json.dumps(s) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--read-tilt",
                    "10",
                    "--no-write-turns",
                    "4",
                    "--silent-grace",
                    "0",
                    "--max-runtime",
                    "0.25",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"Expected 0 but got {proc.returncode}: {proc.stdout}")

        # 2) Skips read-only role: initial prompt + 6 read/grep at cap 4 -> exits 0
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({
                    "type": "USER_INPUT",
                    "content": "You are Code Critic ... Strict Read-Only audit posture for PR review."
                }) + "\n")
                steps = [
                    {"tool_calls": [{"name": "read_file", "args": {"Path": "src/a.ts"}}]},
                    {"tool_calls": [{"name": "run_command", "args": {"CommandLine": "grep -n foo bar.ts"}}]},
                    {"tool_calls": [{"name": "read_file", "args": {"Path": "src/b.ts"}}]},
                    {"tool_calls": [{"name": "run_command", "args": {"CommandLine": "grep -n foo bar.ts"}}]},
                    {"tool_calls": [{"name": "read_file", "args": {"Path": "src/c.ts"}}]},
                    {"tool_calls": [{"name": "run_command", "args": {"CommandLine": "grep -n foo bar.ts"}}]},
                ]
                for s in steps:
                    f.write(json.dumps(s) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--read-tilt",
                    "10",
                    "--no-write-turns",
                    "4",
                    "--silent-grace",
                    "0",
                    "--max-runtime",
                    "0.25",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"Expected 0 for read-only role but got {proc.returncode}: {proc.stdout}")

    def test_completed_transcript_no_false_coma(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--stale-sec",
                    "0.15",
                    "--max-runtime",
                    "0.35",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"Unexpected alert on completed transcript: {proc.stdout}")

    def test_silent_completion_exit_sixteen(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--silent-grace",
                    "0.15",
                    "--max-runtime",
                    "1.0",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 16)
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("alert"), "CHILD_FINISHED_SILENT")

    def test_sent_message_completion_no_silent_alert(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                step1 = {
                    "type": "PLANNER_RESPONSE",
                    "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "done"}}],
                }
                step2 = {"type": "GENERIC", "content": "Message sent"}
                step3 = {"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}
                f.write(json.dumps(step1) + "\n")
                f.write(json.dumps(step2) + "\n")
                f.write(json.dumps(step3) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--silent-grace",
                    "0.15",
                    "--max-runtime",
                    "0.4",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"Unexpected alert: {proc.stdout}")

    def test_tool_wait_stall_exit_seventeen(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            step = {
                "type": "PLANNER_RESPONSE",
                "tool_calls": [{"name": "run_command", "args": {"CommandLine": "sleep 10"}}],
            }
            with open(transcript, "w") as f:
                f.write(json.dumps(step) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--tool-stall-sec",
                    "0.15",
                    "--stale-sec",
                    "5.0",
                    "--max-runtime",
                    "1.0",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 17)
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("alert"), "TOOL_WAIT_STALL")

    def test_follow_children_autodiscovery(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            child_dir = os.path.join(tmp_dir, "child_art", ".system_generated", "logs")
            os.makedirs(child_dir, exist_ok=True)
            child_transcript = os.path.join(child_dir, "transcript.jsonl")

            child_step = {
                "tool_calls": [
                    {
                        "name": "run_command",
                        "args": {"CommandLine": "git clean -fd"},
                    }
                ]
            }
            with open(child_transcript, "w") as f:
                f.write(json.dumps(child_step) + "\n")

            parent_transcript = os.path.join(tmp_dir, "parent_transcript.jsonl")
            parent_step = {
                "type": "GENERIC",
                "content": f"invoke_subagent logAbsoluteUri: file://{child_transcript}",
            }
            with open(parent_transcript, "w") as f:
                f.write(json.dumps(parent_step) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--parent-transcript",
                    parent_transcript,
                    "--interval",
                    "0.05",
                    "--max-runtime",
                    "1.0",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 11)
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("alert"), "DANGEROUS_COMMAND")

    def test_follow_children_ignores_read_file_and_old_history(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            old_dir = os.path.join(tmp_dir, "old_child", ".system_generated", "logs")
            os.makedirs(old_dir, exist_ok=True)
            old_transcript = os.path.join(old_dir, "transcript.jsonl")
            with open(old_transcript, "w") as f:
                f.write(json.dumps({"tool_calls": [{"name": "run_command", "args": {"CommandLine": "git clean -fd"}}]}) + "\n")

            parent_transcript = os.path.join(tmp_dir, "parent_transcript.jsonl")
            with open(parent_transcript, "w") as f:
                # Stale invoke_subagent from days ago
                f.write(json.dumps({
                    "type": "GENERIC",
                    "created_at": "2025-01-01T00:00:00Z",
                    "content": f"Created the following subagent:\n\"logAbsoluteUri\": \"file://{old_transcript}\"",
                }) + "\n")
                # read_file output containing logAbsoluteUri docs/strings
                f.write(json.dumps({
                    "type": "GENERIC",
                    "content": f"Showing lines 1-10 of 20\nlogAbsoluteUri: file://{old_transcript}",
                }) + "\n")
                # USER_INPUT quoting old transcript path
                f.write(json.dumps({
                    "type": "USER_INPUT",
                    "content": f"logAbsoluteUri file://{old_transcript}",
                }) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--parent-transcript",
                    parent_transcript,
                    "--interval",
                    "0.05",
                    "--max-runtime",
                    "0.3",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"Unexpectedly followed stale/read_file transcript: {proc.stdout}")

    def test_orphaned_child_tasks_exit_eighteen(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "pytest"}}]}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": "Tool is running as a background task with task id: test-bg-task-42"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": "Message sent"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--orphan-grace",
                    "0.05",
                    "--max-runtime",
                    "0.5",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 18, f"Unexpected exit code: {proc.returncode}, out: {proc.stdout}, err: {proc.stderr}")
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("alert"), "ORPHANED_CHILD_TASKS")
            self.assertIn("test-bg-task-42", data.get("details", {}).get("orphaned_tasks", []))

    def test_killed_or_daemon_background_tasks_no_orphan_alert(self):
        # 1. manage_task kill removes task
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "pytest"}}]}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": "Tool is running as a background task with task id: test-task-kill"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "manage_task", "args": {"Action": "kill", "TaskId": "test-task-kill"}}]}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": "Message sent"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--orphan-grace",
                    "0.05",
                    "--max-runtime",
                    "0.2",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"Expected 0 on killed task, got {proc.returncode}: {proc.stdout}")

        # 2. task finished with result
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "pytest"}}]}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": "Tool is running as a background task with task id: test-task-fin"}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": 'Task id "test-task-fin" finished with result:\nRan 10 tests OK'}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": "Message sent"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--orphan-grace",
                    "0.05",
                    "--max-runtime",
                    "0.2",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"Expected 0 on finished task, got {proc.returncode}: {proc.stdout}")

        # 3. IsDaemon=True
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "server", "IsDaemon": True}}]}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": "Tool is running as a background task with task id: daemon-server-99"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": "Message sent"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")

            proc = subprocess.run(
                [
                    sys.executable,
                    LIVE_WATCH_SCRIPT,
                    "--transcript",
                    transcript,
                    "--interval",
                    "0.05",
                    "--orphan-grace",
                    "0.05",
                    "--max-runtime",
                    "0.2",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"Expected 0 on daemon task, got {proc.returncode}: {proc.stdout}")



class TestMpmPyWrapper(unittest.TestCase):
    """Test suite for scripts/mpm-py runtime wrapper."""

    def test_env_override_python(self):
        """(a) Test AGY_MPM_PYTHON override."""
        env = dict(os.environ)
        env["AGY_MPM_PYTHON"] = sys.executable
        proc = subprocess.run(
            [MPM_PY_SCRIPT, "--print-python"],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, f"Failed: {proc.stderr}")
        self.assertEqual(proc.stdout.strip(), sys.executable)

    def test_pin_file_resolution_with_fake_path_stub(self):
        """(b) Test agy-mpm-core.env pin resolution even when PATH contains fake < 3.8 stub."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_dir = os.path.join(tmp_dir, "config")
            os.makedirs(cfg_dir, exist_ok=True)
            pin_file = os.path.join(cfg_dir, "agy-mpm-core.env")
            with open(pin_file, "w") as f:
                f.write(f'AGY_MPM_PYTHON="{sys.executable}"\n')

            fake_bin = os.path.join(tmp_dir, "fake_bin")
            os.makedirs(fake_bin, exist_ok=True)
            fake_py = os.path.join(fake_bin, "python3")
            with open(fake_py, "w") as f:
                f.write("#!/bin/sh\nexit 1\n")
            os.chmod(fake_py, 0o755)

            env = {
                "AGY_CONFIG_DIR": cfg_dir,
                "PATH": f"{fake_bin}:/bin:/usr/bin",
                "AGY_MPM_PYTHON": "",
                "VIRTUAL_ENV": "",
                "CONDA_PREFIX": "",
            }
            proc = subprocess.run(
                [MPM_PY_SCRIPT, "--print-python"],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0, f"Failed: {proc.stderr}")
            self.assertEqual(proc.stdout.strip(), sys.executable)

    def test_ru_symlink_mpm_py(self):
        """(c) Test RU symlink ./ru/scripts/mpm-py --print-python."""
        self.assertTrue(os.path.islink(os.path.join(REPO_DIR, "ru", "scripts")))
        self.assertTrue(os.path.isfile(RU_MPM_PY_SCRIPT))
        self.assertTrue(os.access(RU_MPM_PY_SCRIPT, os.X_OK))

        proc = subprocess.run(
            [RU_MPM_PY_SCRIPT, "--print-python"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, f"Failed: {proc.stderr}")
        resolved = proc.stdout.strip()
        self.assertTrue(os.path.isfile(resolved))
        self.assertTrue(os.access(resolved, os.X_OK))

    def test_missing_python_fallback_force_ask_json(self):
        """(d) Test missing Python fallback emitting valid force_ask JSON for destructive-cmd-guard.py."""
        env = {
            "AGY_MPM_DISABLE_SYSTEM": "1",
            "AGY_MPM_IGNORE_PIN": "1",
            "AGY_MPM_PYTHON": "",
            "VIRTUAL_ENV": "",
            "CONDA_PREFIX": "",
            "PATH": "/bin:/usr/bin",
        }
        guard_rel = os.path.join("scripts", "destructive-cmd-guard.py")
        proc = subprocess.run(
            [MPM_PY_SCRIPT, guard_rel],
            capture_output=True,
            text=True,
            env=env,
            cwd=REPO_DIR,
        )
        self.assertEqual(proc.returncode, 0, f"Expected exit 0 for force_ask, got: {proc.returncode}, stderr: {proc.stderr}")
        data = json.loads(proc.stdout)
        self.assertEqual(data.get("decision"), "force_ask")
        self.assertIn("Python >=3.8 not found", data.get("reason", ""))
        self.assertIn("Python >=3.8 is required", proc.stderr)


class TestInstallerCli(unittest.TestCase):
    """Test suite for install.sh CLI options and life-cycle."""

    def test_lang_en_ru_status_doctor(self):
        """(a) Test --lang en, --lang ru, --status, and --doctor in isolated temp dirs."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            plugins_dir = os.path.join(tmp_dir, "plugins")
            config_dir = os.path.join(tmp_dir, "config")
            env = dict(os.environ)
            env["AGY_PLUGINS_DIR"] = plugins_dir
            env["AGY_CONFIG_DIR"] = config_dir
            env["HOME"] = tmp_dir

            # --lang en
            p_en = subprocess.run([INSTALL_SCRIPT, "--lang", "en"], capture_output=True, text=True, env=env)
            self.assertEqual(p_en.returncode, 0, p_en.stderr)
            link_path = os.path.join(plugins_dir, "agy-mpm-core")
            self.assertTrue(os.path.islink(link_path))
            self.assertEqual(os.path.realpath(link_path), os.path.realpath(REPO_DIR))

            # --lang ru
            p_ru = subprocess.run([INSTALL_SCRIPT, "--lang", "ru"], capture_output=True, text=True, env=env)
            self.assertEqual(p_ru.returncode, 0, p_ru.stderr)
            self.assertEqual(os.path.realpath(link_path), os.path.realpath(os.path.join(REPO_DIR, "ru")))

            # --status
            p_stat = subprocess.run([INSTALL_SCRIPT, "--status"], capture_output=True, text=True, env=env)
            self.assertEqual(p_stat.returncode, 0, p_stat.stderr)
            self.assertIn("INSTALLED (valid symlink)", p_stat.stdout)
            self.assertIn("Russian edition", p_stat.stdout)
            self.assertIn("Hook Guard  : ACTIVE", p_stat.stdout)

            # --doctor
            if os.environ.get("AGY_MPM_SKIP_DOCTOR_TESTS") == "1":
                # Break recursion when invoked from inside install.sh --doctor
                return

            p_doc = subprocess.run([INSTALL_SCRIPT, "--doctor"], capture_output=True, text=True, env=env)
            self.assertEqual(p_doc.returncode, 0, p_doc.stderr)
            self.assertIn("Guard Smoke   : PASS", p_doc.stdout)
            self.assertIn("Test Suite    : PASS", p_doc.stdout)
            self.assertIn("All doctor health checks passed", p_doc.stdout)

    def test_custom_python_and_uninstall(self):
        """(b) Test --python <sys.executable> and --uninstall."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            plugins_dir = os.path.join(tmp_dir, "plugins")
            config_dir = os.path.join(tmp_dir, "config")
            env = dict(os.environ)
            env["AGY_PLUGINS_DIR"] = plugins_dir
            env["AGY_CONFIG_DIR"] = config_dir
            env["HOME"] = tmp_dir

            p_inst = subprocess.run(
                [INSTALL_SCRIPT, "--lang", "en", "--python", sys.executable],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(p_inst.returncode, 0, p_inst.stderr)
            pin_file = os.path.join(config_dir, "agy-mpm-core.env")
            self.assertTrue(os.path.isfile(pin_file))
            with open(pin_file, "r") as f:
                content = f.read()
            self.assertIn(sys.executable, content)

            p_un = subprocess.run([INSTALL_SCRIPT, "--uninstall"], capture_output=True, text=True, env=env)
            self.assertEqual(p_un.returncode, 0, p_un.stderr)
            link_path = os.path.join(plugins_dir, "agy-mpm-core")
            self.assertFalse(os.path.exists(link_path))
            self.assertFalse(os.path.exists(pin_file))

    def test_migrate_and_check_projects(self):
        """(c) Test --migrate --check-projects <stale_mock_repo> flags outdated GEMINI.md & missing .agents/teamwork/."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            plugins_dir = os.path.join(tmp_dir, "plugins")
            config_dir = os.path.join(tmp_dir, "config")
            env = dict(os.environ)
            env["AGY_PLUGINS_DIR"] = plugins_dir
            env["AGY_CONFIG_DIR"] = config_dir
            env["HOME"] = tmp_dir

            stale_repo = os.path.join(tmp_dir, "stale_mock_project")
            os.makedirs(stale_repo, exist_ok=True)
            with open(os.path.join(stale_repo, ".gitignore"), "w") as f:
                f.write(".DS_Store\nnode_modules/\n")
            with open(os.path.join(stale_repo, "GEMINI.md"), "w") as f:
                f.write("# Legacy Project Adapter (v2.2.0)\n")

            p_mig = subprocess.run(
                [INSTALL_SCRIPT, "--migrate", "--check-projects", stale_repo],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(p_mig.returncode, 0, p_mig.stderr)
            self.assertIn("Missing '.agents/teamwork/' in .gitignore", p_mig.stdout)
            self.assertIn("Stale pre-v2.3 adapter in GEMINI.md", p_mig.stdout)
            self.assertIn("/kit-bootstrap --migrate", p_mig.stdout)

    def test_venv_stdlib_creation(self):
        """(d) Test --venv=stdlib creates isolated .venv quickly without network calls."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            plugins_dir = os.path.join(tmp_dir, "plugins")
            config_dir = os.path.join(tmp_dir, "config")
            env = dict(os.environ)
            env["AGY_PLUGINS_DIR"] = plugins_dir
            env["AGY_CONFIG_DIR"] = config_dir
            env["HOME"] = tmp_dir

            mock_repo = os.path.join(tmp_dir, "mock_kit")
            os.makedirs(os.path.join(mock_repo, "scripts"), exist_ok=True)
            shutil.copy(INSTALL_SCRIPT, os.path.join(mock_repo, "install.sh"))
            shutil.copy(MPM_PY_SCRIPT, os.path.join(mock_repo, "scripts", "mpm-py"))
            shutil.copy(GUARD_SCRIPT, os.path.join(mock_repo, "scripts", "destructive-cmd-guard.py"))
            shutil.copy(os.path.join(REPO_DIR, "plugin.json"), os.path.join(mock_repo, "plugin.json"))
            shutil.copy(os.path.join(REPO_DIR, "hooks.json"), os.path.join(mock_repo, "hooks.json"))

            p_venv = subprocess.run(
                [os.path.join(mock_repo, "install.sh"), "--venv=stdlib", "--no-pin"],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(p_venv.returncode, 0, p_venv.stderr)
            venv_py3 = os.path.join(mock_repo, ".venv", "bin", "python3")
            venv_py = os.path.join(mock_repo, ".venv", "bin", "python")
            self.assertTrue(os.path.exists(venv_py3) or os.path.exists(venv_py))

    def test_check_projects_without_args_no_unbound_variable(self):
        """(e) Test --check-projects with zero args prints Usage cleanly (Bash 3.2 set -u safe)."""
        p = subprocess.run([INSTALL_SCRIPT, "--check-projects"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("unbound variable", p.stderr)
        self.assertIn("Usage:", p.stderr)


class TestWikiSyncWorkflow(unittest.TestCase):
    """Test suite for scripts/wiki_sync_workflow.py Antigravity background workflow."""

    def setUp(self):
        self.assertTrue(os.path.isfile(WIKI_SYNC_SCRIPT), f"Missing script: {WIKI_SYNC_SCRIPT}")
        with open(WIKI_SYNC_SCRIPT, "r", encoding="utf-8") as f:
            self.src = f.read()

    def run_workflow_sync(self, args_dict, workspaces, agent_fn):
        co = compile(self.src, WIKI_SYNC_SCRIPT, "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        ns = {
            "args": args_dict,
            "WORKSPACES": workspaces,
            "agent": agent_fn,
            "phase": lambda name: None,
            "log": lambda *msg: None,
        }
        coro = eval(co, ns)
        stdout_buf = io.StringIO()
        with contextlib.redirect_stdout(stdout_buf):
            asyncio.run(coro)
        return ns.get("_workflow_result")

    def test_wiki_sync_top_level_await_syntax_compiles(self):
        """(1) Test that wiki_sync_workflow compiles with PyCF_ALLOW_TOP_LEVEL_AWAIT."""
        co = compile(self.src, WIKI_SYNC_SCRIPT, "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        self.assertIsNotNone(co)
        with self.assertRaises(SyntaxError):
            compile(self.src, WIKI_SYNC_SCRIPT, "exec")

    def test_skip_when_no_knowledge_dir(self):
        """(2) Test that workflow returns SKIPPED with 0 agent calls when .agents/knowledge is missing."""
        agent_calls = []

        async def mock_agent(**kwargs):
            agent_calls.append(kwargs)
            return {}

        with tempfile.TemporaryDirectory() as tmp_dir:
            res = self.run_workflow_sync(
                args_dict={"workspace": tmp_dir},
                workspaces=(tmp_dir,),
                agent_fn=mock_agent,
            )
            self.assertEqual(res.get("status"), "SKIPPED")
            self.assertEqual(res.get("reason"), "no .agents/knowledge directory")
            self.assertEqual(res.get("rounds"), 0)
            self.assertEqual(len(agent_calls), 0)

    def test_no_op_when_analyst_says_no_update(self):
        """(3) Test that workflow returns NO_OP without invoking Editor/Reviewer when Analyst says no update."""
        agent_calls = []

        async def mock_agent(**kwargs):
            agent_calls.append(kwargs)
            if kwargs.get("role") == "Wiki Analyst":
                return {
                    "needs_update": False,
                    "reason": "Trivial documentation typo with no architectural impact",
                    "targets": [],
                    "memories_update": {"should_update": False},
                    "index_updates": [],
                }
            raise AssertionError(f"Unexpected agent called: {kwargs.get('role')}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            k_dir = os.path.join(tmp_dir, ".agents", "knowledge")
            os.makedirs(k_dir, exist_ok=True)
            with open(os.path.join(k_dir, "00-INDEX.md"), "w", encoding="utf-8") as f:
                f.write("# Knowledge Index\n")
            with open(os.path.join(k_dir, "memories.md"), "w", encoding="utf-8") as f:
                f.write("## Decisions\n")

            res = self.run_workflow_sync(
                args_dict={"workspace": tmp_dir, "task_summary": "Fixed typo in comment"},
                workspaces=(tmp_dir,),
                agent_fn=mock_agent,
            )
            self.assertEqual(res.get("status"), "NO_OP")
            self.assertEqual(res.get("rounds"), 0)
            self.assertIn("Trivial documentation typo", res.get("reason", ""))
            self.assertEqual(len(agent_calls), 1)
            self.assertEqual(agent_calls[0].get("role"), "Wiki Analyst")
            self.assertEqual(agent_calls[0].get("model"), "pro")

    def test_approve_on_first_pass(self):
        """(4) Test Analyst (pro) -> Editor (flash) -> Reviewer (pro, APPROVE) -> APPROVED in 1 round."""
        agent_calls = []

        async def mock_agent(**kwargs):
            agent_calls.append(kwargs)
            role = kwargs.get("role", "")
            if "Analyst" in role:
                return {
                    "needs_update": True,
                    "reason": "Service auth contract changed",
                    "targets": [
                        {
                            "file": ".agents/knowledge/auth.md",
                            "action": "update",
                            "section": "Tokens",
                            "exact_facts": ["Access token TTL is 3600s"],
                        }
                    ],
                    "memories_update": {
                        "should_update": True,
                        "section": "Decisions",
                        "entry": "- [2026-11-30] Auth token TTL is 3600s",
                    },
                    "index_updates": ["Update auth.md timestamp"],
                }
            elif "Editor" in role:
                return {
                    "edited_files": [".agents/knowledge/auth.md"],
                    "summary": "Updated token TTL specification",
                    "memories_bytes": 1024,
                }
            elif "Reviewer" in role:
                return {
                    "verdict": "APPROVE",
                    "summary": "Documentation accurately reflects live code contracts",
                    "findings": [],
                }
            raise AssertionError(f"Unexpected agent called: {role}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            k_dir = os.path.join(tmp_dir, ".agents", "knowledge")
            os.makedirs(k_dir, exist_ok=True)
            with open(os.path.join(k_dir, "00-INDEX.md"), "w", encoding="utf-8") as f:
                f.write("# Knowledge Index\n")
            with open(os.path.join(k_dir, "auth.md"), "w", encoding="utf-8") as f:
                f.write("# Auth Service\n")

            res = self.run_workflow_sync(
                args_dict={
                    "workspace": tmp_dir,
                    "task_summary": "Updated token TTL",
                    "changed_files": ["services/auth.py"],
                },
                workspaces=(tmp_dir,),
                agent_fn=mock_agent,
            )
            self.assertEqual(res.get("status"), "APPROVED")
            self.assertEqual(res.get("rounds"), 1)
            self.assertEqual(res.get("edited_files"), [".agents/knowledge/auth.md"])
            self.assertEqual(len(agent_calls), 3)

            # Check models
            self.assertEqual(agent_calls[0].get("model"), "pro")
            self.assertEqual(agent_calls[1].get("model"), "flash")
            self.assertEqual(agent_calls[2].get("model"), "pro")

    def test_block_restarts_editor_with_findings_and_promotes_to_pro(self):
        """(5) Test Reviewer BLOCK triggers Round 2 with Editor promoted to pro and receiving findings."""
        agent_calls = []

        async def mock_agent(**kwargs):
            agent_calls.append(kwargs)
            role = kwargs.get("role", "")
            if "Analyst" in role:
                return {
                    "needs_update": True,
                    "reason": "Auth flow changed",
                    "targets": [
                        {
                            "file": ".agents/knowledge/auth.md",
                            "action": "update",
                            "section": "Tokens",
                            "exact_facts": ["Refresh token rotation enabled"],
                        }
                    ],
                    "memories_update": {"should_update": False},
                    "index_updates": [],
                }
            elif "Editor" in role:
                if len([c for c in agent_calls if "Editor" in c.get("role", "")]) == 1:
                    return {
                        "edited_files": [".agents/knowledge/auth.md"],
                        "summary": "Drafted token rotation",
                        "memories_bytes": 512,
                    }
                else:
                    return {
                        "edited_files": [".agents/knowledge/auth.md"],
                        "summary": "Fixed token refresh gotcha in auth.md",
                        "memories_bytes": 512,
                    }
            elif "Reviewer" in role:
                if len([c for c in agent_calls if "Reviewer" in c.get("role", "")]) == 1:
                    return {
                        "verdict": "BLOCK",
                        "summary": "Missing token refresh rotation gotcha details",
                        "findings": [
                            {
                                "id": "W-1",
                                "severity": "HIGH",
                                "file": ".agents/knowledge/auth.md",
                                "defect": "Missing token refresh gotcha",
                                "required_fix": "Document refresh token rotation invariants",
                            }
                        ],
                    }
                else:
                    return {
                        "verdict": "APPROVE",
                        "summary": "All review findings resolved cleanly",
                        "findings": [],
                    }
            raise AssertionError(f"Unexpected agent called: {role}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            k_dir = os.path.join(tmp_dir, ".agents", "knowledge")
            os.makedirs(k_dir, exist_ok=True)
            with open(os.path.join(k_dir, "00-INDEX.md"), "w", encoding="utf-8") as f:
                f.write("# Knowledge Index\n")
            with open(os.path.join(k_dir, "auth.md"), "w", encoding="utf-8") as f:
                f.write("# Auth\n")

            res = self.run_workflow_sync(
                args_dict={
                    "workspace": tmp_dir,
                    "task_summary": "Refresh tokens",
                    "changed_files": ["services/auth.py"],
                },
                workspaces=(tmp_dir,),
                agent_fn=mock_agent,
            )
            self.assertEqual(res.get("status"), "APPROVED")
            self.assertEqual(res.get("rounds"), 2)
            self.assertEqual(len(agent_calls), 5)

            # Model progression
            self.assertEqual(agent_calls[0].get("model"), "pro")    # Analyst
            self.assertEqual(agent_calls[1].get("model"), "flash")  # Editor Round 1
            self.assertEqual(agent_calls[2].get("model"), "pro")    # Reviewer Round 1
            self.assertEqual(agent_calls[3].get("model"), "pro")    # Editor Round 2 (promoted!)
            self.assertEqual(agent_calls[4].get("model"), "pro")    # Reviewer Round 2

            # Verify Round 2 Editor prompt received previous findings
            editor_round2_prompt = agent_calls[3].get("prompt", "")
            self.assertIn("W-1", editor_round2_prompt)
            self.assertIn("Missing token refresh gotcha", editor_round2_prompt)

    def test_max_rework_rounds_stops_with_needs_attention(self):
        """(6) Test that persistent BLOCK stops at max_rework_rounds and returns NEEDS_ATTENTION."""
        agent_calls = []

        async def mock_agent(**kwargs):
            agent_calls.append(kwargs)
            role = kwargs.get("role", "")
            if "Analyst" in role:
                return {
                    "needs_update": True,
                    "reason": "Persistent schema change",
                    "targets": [
                        {
                            "file": ".agents/knowledge/schema.md",
                            "action": "update",
                            "section": "Tables",
                            "exact_facts": ["Column added"],
                        }
                    ],
                    "memories_update": {"should_update": False},
                    "index_updates": [],
                }
            elif "Editor" in role:
                return {
                    "edited_files": [".agents/knowledge/schema.md"],
                    "summary": "Updated schema docs",
                    "memories_bytes": 800,
                }
            elif "Reviewer" in role:
                return {
                    "verdict": "BLOCK",
                    "summary": "Incomplete schema description",
                    "findings": [
                        {
                            "id": "W-2",
                            "severity": "CRITICAL",
                            "file": ".agents/knowledge/schema.md",
                            "defect": "Missing foreign key invariant",
                            "required_fix": "Add FK relationship constraint",
                        }
                    ],
                }
            raise AssertionError(f"Unexpected agent called: {role}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            k_dir = os.path.join(tmp_dir, ".agents", "knowledge")
            os.makedirs(k_dir, exist_ok=True)
            with open(os.path.join(k_dir, "00-INDEX.md"), "w", encoding="utf-8") as f:
                f.write("# Knowledge Index\n")
            with open(os.path.join(k_dir, "schema.md"), "w", encoding="utf-8") as f:
                f.write("# Schema\n")

            res = self.run_workflow_sync(
                args_dict={
                    "workspace": tmp_dir,
                    "max_rework_rounds": 2,
                    "task_summary": "Schema change",
                    "changed_files": ["models/schema.py"],
                },
                workspaces=(tmp_dir,),
                agent_fn=mock_agent,
            )
            self.assertEqual(res.get("status"), "NEEDS_ATTENTION")
            self.assertEqual(res.get("rounds"), 2)
            self.assertIn("W-2", str(res.get("unresolved_findings", [])))
            self.assertEqual(len(agent_calls), 5)


if __name__ == "__main__":
    unittest.main()
