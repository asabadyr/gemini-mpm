#!/usr/bin/env python3
"""Comprehensive test suite for destructive-cmd-guard and mpm-git-guard scripts."""

import ast
import asyncio
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HOOKS_JSON = os.path.join(REPO_DIR, "hooks.json")
RU_HOOKS_JSON = os.path.join(REPO_DIR, "ru", "hooks.json")
GUARD_SCRIPT = os.path.join(REPO_DIR, "scripts", "destructive-cmd-guard.py")
STOP_GUARD_SCRIPT = os.path.join(REPO_DIR, "scripts", "swarm-stop-guard.py")
GIT_GUARD_SCRIPT = os.path.join(REPO_DIR, "scripts", "mpm-git-guard.py")
LIVE_WATCH_SCRIPT = os.path.join(REPO_DIR, "scripts", "mpm-live-watch.py")
MPM_PY_SCRIPT = os.path.join(REPO_DIR, "scripts", "mpm-py")
RU_MPM_PY_SCRIPT = os.path.join(REPO_DIR, "ru", "scripts", "mpm-py")
INSTALL_SCRIPT = os.path.join(REPO_DIR, "install.sh")
WIKI_SYNC_SCRIPT = os.path.join(REPO_DIR, "scripts", "wiki_sync_workflow.py")
BUSINESS_CALC_SCRIPT = os.path.join(REPO_DIR, "scripts", "business_calc.py")


def _assert_script_ast_budget(tc: unittest.TestCase, script_path: str, allowed_local: set) -> None:
    """Assert script is <550 LOC, stdlib+allowed_local only, and every fn obeys LOC<=50/CC<=15/depth<=4."""
    with open(script_path, "r", encoding="utf-8") as f:
        src = f.read()
    tc.assertLess(len(src.splitlines()), 550, script_path)
    tree = ast.parse(src)
    stdlib_names = getattr(sys, "stdlib_module_names", None) or {
        "json", "os", "pathlib", "re", "sys", "tempfile", "types", "typing",
    }
    allowed_modules = set(stdlib_names) | set(allowed_local)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                tc.assertIn(alias.name.split(".")[0], allowed_modules, script_path)
        elif isinstance(node, ast.ImportFrom) and node.module:
            tc.assertIn(node.module.split(".")[0], allowed_modules, script_path)

    def calc_cc_depth(fn_node: ast.AST) -> tuple:
        cc = 1
        branch_types = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.IfExp)
        for sub in ast.walk(fn_node):
            if isinstance(sub, branch_types):
                cc += 1
            elif isinstance(sub, ast.BoolOp):
                cc += len(sub.values) - 1

        def max_d(n: ast.AST, d: int = 0) -> int:
            best = d
            for ch in ast.iter_child_nodes(n):
                nd = d + 1 if isinstance(ch, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With)) else d
                best = max(best, max_d(ch, nd))
            return best

        return cc, max_d(fn_node)

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn_loc = (node.end_lineno or node.lineno) - node.lineno + 1
            cc, depth = calc_cc_depth(node)
            tc.assertLessEqual(fn_loc, 50, f"{script_path}:{node.name} LOC={fn_loc}")
            tc.assertLessEqual(cc, 15, f"{script_path}:{node.name} CC={cc}")
            tc.assertLessEqual(depth, 4, f"{script_path}:{node.name} depth={depth}")


class TestDestructiveCmdGuard(unittest.TestCase):
    """Test suite for destructive-cmd-guard.py PreToolUse hook script."""

    def run_guard(self, cmd_line: str, artifact_dir: str = "", transcript_path: str = "", cwd: str = "", env: dict = None) -> dict:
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
            capture_output=True,
            env=env,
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

    def test_mktemp_d_safe_cleanup_allow(self):
        cmds = [
            'tmp_d=$(mktemp -d) && cp README.md "$tmp_d/" && rm -rf "$tmp_d"',
            'tmp_d=`mktemp -d -t probe` && touch "$tmp_d/a" && rm -rf "${tmp_d}/a" && rm -rf "${tmp_d}"/*',
            'tmp_d=$(mktemp -d /tmp/probe.XXXXXX) && rm -rf "$tmp_d/sub"',
            'export tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'TMPDIR=/tmp tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
        ]
        for cmd in cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_mktemp_d_unsafe_cleanup_force_ask(self):
        unsafe_cmds = [
            'tmp_d=$(mktemp -d) && tmp_d=/ && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && tmp_d=/ rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && rm -rf "$tmp_d/../repo"',
            'tmp_d=$(mktemp -d) && rm -rf "${tmp_d:-/}"',
            'tmp_d=$(mktemp -d) && rm -rf "${tmp_d:=/}"',
            'tmp_d=$(mktemp -d -p .) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p /opt/repo) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d foo.XXXXXX) && rm -rf "$tmp_d"',
            'TMPDIR=/opt/repo tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'TMPDIR=. && tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            "tmp_d=$(mktemp -d) && rm -rf '$tmp_d'",
            'rm -rf "$tmp_d"',
            'rm -rf $TMPDIR/*',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")


    def test_mktemp_d_c1_positional_traversal_and_t_bypass_force_ask(self):
        res_ok = self.run_guard('tmp_d=$(mktemp -d -p /tmp probe.XXXXXX) && rm -rf "$tmp_d"', cwd="/opt/repo")
        self.assertEqual(res_ok.get("decision"), "allow", f"Expected allow for -p /tmp probe.XXXXXX, got: {res_ok}")
        unsafe_cmds = [
            'tmp_d=$(mktemp -d -p /tmp ../../evil.XXXXXX) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p /tmp ../../Users/foo/x.XXXXXX) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d --tmpdir=/tmp /abs/evil) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d --tmpdir=/tmp /abs/evil.XXXXXX) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p /tmp sub/evil.XXXXXX) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -t foo bar.XXXXXX) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -t foo /tmp/bar.XXXXXX) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p /tmp "$(id).XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p /tmp `id`.XXXXXX) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p /tmp a b) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p /tmp "") && rm -rf "$tmp_d"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")


    def test_mktemp_d_c2_brace_group_and_builtin_mutation_force_ask(self):
        for safe_cmd in (
            '{ tmp_d=$(mktemp -d); } && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && printf "%s\\n" "$tmp_d" && rm -rf "$tmp_d"',
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")
        unsafe_cmds = [
            'tmp_d=$(mktemp -d) && { tmp_d=/; } && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && { echo ok; tmp_d=/; } && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && (tmp_d=/) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && printf -v tmp_d / && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && { printf -v tmp_d /; } && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && printf -vtmp_d / && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && mapfile -t tmp_d <<< / && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && readarray -t tmp_d <<< / && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && { unset -v tmp_d; } && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && IFS=: read -r tmp_d <<< / && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && export a tmp_d=/ && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && for tmp_d in /; do :; done && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && { eval "tmp_d=/"; } && rm -rf "$tmp_d"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")


    def test_background_ampersand_splits_without_breaking_redirections(self):
        blocked = [
            ("echo ok & rm -rf /", "deny"),
            ("echo ok&rm -rf /", "deny"),
            ("sleep 1 & git clean -fd", "deny"),
            ("echo ok 2>&1 & git clean -fd", "deny"),
            ("echo ok 2>&1&rm -rf /opt/bad", "force_ask"),
            ("echo ok &>/tmp/out.log & rm -rf /opt/bad", "force_ask"),
            ("echo ok &>>/tmp/out.log & git clean -fd", "deny"),
            ("echo ok |& rm -rf /opt/bad", "force_ask"),
            ('tmp_d=$(mktemp -d) && tmp_d=/ & rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d) & rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d) && echo ok & rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d) | cat && rm -rf "$tmp_d"', "force_ask"),
            ('echo ok | tmp_d=$(mktemp -d) && rm -rf "$tmp_d"', "force_ask"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        allowed = [
            "echo ok & git status",
            "echo ok 2>&1 & git status",
            "echo ok &>/tmp/out.log & git status",
            'tmp_d=$(mktemp -d); echo ok & rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && ls "$tmp_d" | grep x && rm -rf "$tmp_d"',
        ]
        for cmd in allowed:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_arithmetic_and_c_style_for_poison_mktemp_var(self):
        unsafe_cmds = [
            'tmp_d=$(mktemp -d) && (( tmp_d = 0 )) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && ((tmp_d++)) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && (( ++tmp_d )) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && (( tmp_d += 1 )) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && for (( tmp_d=0; tmp_d<1; tmp_d++ )); do :; done && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && for (( i=0; tmp_d=0; i++ )); do :; done && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && for (( i=0; i<1; tmp_d++ )); do :; done && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && for((tmp_d=0;tmp_d<1;tmp_d++)); do :; done && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && echo "$(( tmp_d = 0 ))" && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && let "tmp_d=0" && rm -rf "$tmp_d"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")


        safe_cmds = [
            'tmp_d=$(mktemp -d) && (( 1 + 1 )) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && for (( i=0; i<2; i++ )); do ls "$tmp_d"; done && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && echo $((1 + 2)) "$tmp_d" && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && echo \'(( tmp_d = 0 ))\' && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && echo "(( tmp_d = 0 ))" && rm -rf "$tmp_d"',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_attached_and_leading_redirections_enforced(self):
        blocked = [
            ('tmp_d=$(mktemp -d) && read -r tmp_d<<<"/" && rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d) && mapfile -t tmp_d<<<"/" && rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d) && readarray -t tmp_d<<<"/" && rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d) && <<< / read -r tmp_d && rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d) && <<</ read -r tmp_d && rm -rf "$tmp_d"', "force_ask"),
            (">/dev/null git clean -fd", "deny"),
            ("> /dev/null git clean -fd", "deny"),
            ("2>/dev/null git clean -fd", "deny"),
            ("&>/dev/null git clean -fd", "deny"),
            ("git >/dev/null clean -fd", "deny"),
            ("git>/dev/null clean -fd", "deny"),
            (">/dev/null rm -rf /", "deny"),
            (">/dev/null rm -rf /opt/bad", "force_ask"),
            ("rm>/dev/null -rf /opt/bad", "force_ask"),
            ('>/dev/null bash -c "git clean -fd"', "deny"),
            ('rm -rf /tmp/ok ">" /opt/bad', "force_ask"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        for safe_cmd in (
            'tmp_d=$(mktemp -d) && 2>&1 >/dev/null echo ok && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && 2>&1 >/dev/null && rm -rf "$tmp_d"',
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_mktemp_root_rejects_backticks_backslashes_and_tilde_in_tmp_cwd(self):
        unsafe_cmds = [
            'tmp_d=$(mktemp -d -p "`pwd`") && rm -rf "$tmp_d"',
            'TMPDIR=`pwd` tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p ~) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p ~/sub) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d --tmpdir=~) && rm -rf "$tmp_d"',
            'TMPDIR=~ tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p \'foo\\\\bar\') && rm -rf "$tmp_d"',
            "rm -rf ~/bad",
            'rm -rf "`pwd`"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/tmp")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

    def test_subshell_and_brace_grouping_enforced_and_isolated(self):
        blocked = [
            ("(rm -rf /)", "deny"),
            ("(git clean -fd)", "deny"),
            ("echo ok && (git clean -fd)", "deny"),
            ("(rm -rf /tmp/ok) && (rm -rf /opt/repo/x)", "force_ask"),
            ("( git reset --hard)", "deny"),
            ("((rm -rf /); echo ok)", "deny"),
            ("{ git clean -fd; }", "deny"),
            ("echo ok && { git reset --hard; }", "deny"),
            ('(tmp_d=$(mktemp -d)) && rm -rf "$tmp_d"', "force_ask"),
            ('(tmp_d=$(mktemp -d)); rm -rf "$tmp_d"', "force_ask"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        allowed = [
            "(rm -rf /tmp/ok)",
            '(tmp_d=$(mktemp -d) && rm -rf "$tmp_d")',
            'tmp_d=$(mktemp -d) && (rm -rf "$tmp_d")',
            "rm -rf /tmp/{a,b}",
            "{ rm -rf /tmp/{a,b}; }",
            'tmp_d=$(mktemp -d) && ls "$tmp_d" && rm -rf "$tmp_d"',
        ]
        for cmd in allowed:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_attached_redirection_with_space_separated_target(self):
        blocked = [
            ("git> /dev/null clean -fd", "deny"),
            ("sudo> /dev/null rm -rf /", "deny"),
            ("command> /dev/null git clean -fd", "deny"),
            ("env> /dev/null rm -rf /", "deny"),
            ('tmp_d=$(mktemp -d) && export> /dev/null tmp_d=/ && rm -rf "$tmp_d"', "force_ask"),
            ("git reset --hard> /dev/null", "deny"),
            ("git&> /dev/null clean -fd", "deny"),
            ('tmp_d=$(mktemp -d) && unset> /dev/null tmp_d && rm -rf "$tmp_d"', "force_ask"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        res_ok = self.run_guard('tmp_d=$(mktemp -d) && 2>&1 >/dev/null echo ok && rm -rf "$tmp_d"', cwd="/opt/repo")
        self.assertEqual(res_ok.get("decision"), "allow", f"Expected allow, got: {res_ok}")

    def test_post_glob_dotdot_traversal_rejected_in_rm_and_heredoc(self):
        unsafe_cmds = [
            "rm -rf /tmp/ok/*/../../../opt/repo",
            "rm -rf /tmp/a*/../../../opt/repo",
            "rm -rf /tmp/foo*/../../opt/repo",
            "rm -rf /tmp/ok/{a,../../opt/repo}",
            "cat << EOF > /tmp/ok/*/../../opt/repo/x\nhi\nEOF",
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")


    def test_non_for_arith_ops_and_conditional_mktemp_branches(self):
        unsafe_cmds = [
            'tmp_d=$(mktemp -d); (( 1 | (tmp_d = 0) )) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d); (( 1 | tmp_d++ )) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d); (( 1 & tmp_d++ )) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d); (( 1 && (tmp_d = 0) )) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d); (( 0 || tmp_d++ )) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d); echo "$(( 1 | (tmp_d = 0) ))" && rm -rf "$tmp_d"',
            'if false; then tmp_d=$(mktemp -d); fi; rm -rf "$tmp_d"',
            'if false; then tmp_d=$(mktemp -d); else rm -rf "$tmp_d"; fi',
            'false && tmp_d=$(mktemp -d); rm -rf "$tmp_d"',
            'true || tmp_d=$(mktemp -d); rm -rf "$tmp_d"',
            'true || tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'false && tmp_d=$(mktemp -d) || rm -rf "$tmp_d"',
            'while false; do tmp_d=$(mktemp -d); done; rm -rf "$tmp_d"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")


        safe_cmds = [
            'tmp_d=$(mktemp -d); echo hi; rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && echo hi && rm -rf "$tmp_d"',
            'cond && tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'cond &&\n  tmp_d=$(mktemp -d) &&\n  rm -rf "$tmp_d"',
            "echo ok & git status",
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_bundled_shell_wrapper_c_flags(self):
        blocked = [
            ('bash -lc "rm -rf /"', "deny"),
            ('bash -ec "git clean -fd"', "deny"),
            ('sh -ec "git clean -fd"', "deny"),
            ('zsh -xc "rm -rf /opt/bad"', "force_ask"),
            ('bash -ce "git reset --hard"', "deny"),
            ('bash -lc -- "rm -rf /"', "deny"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        for cmd in ('bash -- /tmp/script.sh -c "rm -rf /"', 'bash -lc "echo ok"'):
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_shell_c_redirections_and_value_flags(self):
        blocked = [
            ('bash >/dev/null -c "rm -rf /"', "deny"),
            ('sh 2>/dev/null -c "git clean -fd"', "deny"),
            ('bash -x >/dev/null -c "rm -rf /"', "deny"),
            ('bash --rcfile /dev/null -c "rm -rf /"', "deny"),
            ('bash --init-file /dev/null -c "rm -rf /"', "deny"),
            ('bash -O extglob -c "rm -rf /"', "deny"),
            ('bash +O extglob -c "git checkout HEAD foo.py"', "deny"),
            ('bash -c >/dev/null "rm -rf /"', "deny"),
            ('bash -lc > /dev/null "git clean -fd"', "deny"),
            ('bash -lc -- >/dev/null "git clean -fd"', "deny"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        for safe_cmd in ('bash -c "echo hi"', 'bash >/dev/null -c "echo hi"', 'bash -c ">" "rm -rf /"'):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_piped_brace_group_mktemp_isolated(self):
        unsafe = [
            'tmp_d=/; echo ok | { tmp_d=$(mktemp -d); } && rm -rf "$tmp_d"',
            'tmp_d=/; echo ok |& { tmp_d=$(mktemp -d); } && rm -rf "$tmp_d"',
            'tmp_d=/; echo ok |\n{ tmp_d=$(mktemp -d); } && rm -rf "$tmp_d"',
            'TMPDIR=/opt/repo; echo ok | { TMPDIR=/tmp; }; tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'echo ok | { { tmp_d=$(mktemp -d); }; } && rm -rf "$tmp_d"',
        ]
        for cmd in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        for safe_cmd in ('{ tmp_d=$(mktemp -d); } && rm -rf "$tmp_d"', 'echo ok && { tmp_d=$(mktemp -d); } && rm -rf "$tmp_d"'):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_wrappers_value_flags_exec_and_git_redir_after_value(self):
        blocked = [
            ("sudo -u root rm -rf /", "deny"),
            ("sudo -g wheel git clean -fd", "deny"),
            ("sudo --user=root --chdir=/tmp rm -rf /", "deny"),
            ("sudo -Eu root rm -rf /opt/bad", "force_ask"),
            ("env -u PATH rm -rf /", "deny"),
            ("env -C /tmp rm -rf /", "deny"),
            ("env --chdir=/tmp -P /bin -a sh0 rm -rf /", "deny"),
            ('env -S "rm -rf /"', "deny"),
            ('env --split-string="git clean -fd"', "deny"),
            ('env -S "FOO=1 rm -rf /"', "deny"),
            ('env -S "sh -c \'git clean -fd\'"', "deny"),
            ("exec rm -rf /", "deny"),
            ("exec git clean -fd", "deny"),
            ("exec -l -c -a mysh rm -rf /opt/bad", "force_ask"),
            ("git -C /tmp/repo> /dev/null clean -fd", "deny"),
            ("git -C /tmp/repo>/dev/null clean -fd", "deny"),
            ("git --git-dir /tmp/repo/.git> /dev/null clean -fd", "deny"),
            ('git -C "/tmp/repo>" clean -fd', "deny"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        for safe_cmd in ("sudo -u root git status", "env -u PATH git status", 'env -S "git status"', "exec git status", "git -C /tmp/repo> /dev/null status"):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_quoted_redirection_literal_not_stripped(self):
        blocked = [
            ('tmp_d=$(mktemp -d); export ">" tmp_d=/; rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d); export ">>" tmp_d=/; rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d); export "<<<" tmp_d=/; rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d); export "<" tmp_d=/; rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d); unset ">" tmp_d; rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d); unset ">>" tmp_d; rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d); export \\> tmp_d=/; rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d); declare ">" tmp_d; rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d) && env -S "unset tmp_d" && rm -rf "$tmp_d"', "force_ask"),
            ('rm -rf ">"', "force_ask"),
            ('git checkout -- ">"', "deny"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        for safe_cmd in ('rm -rf "/tmp/ok/a"', 'rm -rf "/tmp/ok/>"', 'tmp_d=$(mktemp -d) && 2>&1 >/dev/null echo ok && rm -rf "$tmp_d"'):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_heredoc_fused_and_amp_redirections(self):
        unsafe = [
            "cat<<EOF>src/foo.ts\nhi\nEOF",
            "cat<<'EOF'>src/foo.ts\nhi\nEOF",
            'cat<<EOF>"src/foo.ts"\nhi\nEOF',
            "cat>src/foo.ts << EOF\nhi\nEOF",
            "cat>>src/foo.ts << EOF\nhi\nEOF",
            "cat << EOF &> src/foo.ts\nhi\nEOF",
            "cat << EOF &>> src/foo.ts\nhi\nEOF",
            "cat << EOF >& src/foo.ts\nhi\nEOF",
            "cat << EOF >| src/foo.ts\nhi\nEOF",
            "cat << EOF <> src/foo.ts\nhi\nEOF",
            "sudo cat<<EOF>src/foo.ts\nhi\nEOF",
            "tee -a -- src/foo.ts << EOF\nhi\nEOF",
        ]
        for cmd in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")
            self.assertIn("heredoc", res.get("reason", "").lower())

        safe = [
            "cat << EOF > /tmp/ok/test.txt\nhi\nEOF",
            "cat << EOF &> /tmp/ok/test.txt\nhi\nEOF",
            "cat << EOF > /tmp/ok/test.txt 2>&1\nhi\nEOF",
            'cat << EOF ">" src/foo.ts\nhi\nEOF',
        ]
        for cmd in safe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_path_prefixed_wrappers_c1(self):
        blocked = [
            ("/usr/bin/env rm -rf /", "deny"),
            ('/usr/bin/env -S "rm -rf /"', "deny"),
            ("/usr/bin/env -u PATH rm -rf /", "deny"),
            ('/usr/bin/env python3 -c "import os; os.remove(\'src/a.py\')"', "force_ask"),
            ("/usr/bin/sudo -u root rm -rf /", "deny"),
            ("/usr/bin/nohup rm -rf /", "deny"),
            ('tmp_d=$(mktemp -d) && /usr/bin/env -S "unset tmp_d" && rm -rf "$tmp_d"', "force_ask"),
            ('tmp_d=$(mktemp -d) && /usr/bin/env tmp_d=/ rm -rf "$tmp_d"', "force_ask"),
            ('/bin/bash -c "rm -rf /"', "deny"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        for safe_cmd in (
            "/usr/bin/env git status",
            "/usr/bin/sudo -u root git status",
            'tmp_d=$(mktemp -d) && /usr/bin/env ls "$tmp_d" && rm -rf "$tmp_d"',
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_escaped_and_dash_heredoc_delimiters_c2(self):
        unsafe = [
            "cat <<\\EOF > src/foo.ts\nconst x = 1;\nEOF",
            "cat <<E\\OF > src/foo.ts\nconst x = 1;\nEOF",
            "cat <<-\\EOF > src/foo.ts\ndon't fail\nEOF",
            "cat <<-\\EOF > src/foo.ts\ndon't fail\n\tEOF",
            "cat <<\\EOF > src/foo.ts\ndon't fail\nEOF\necho ok",
        ]
        for cmd in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")
            self.assertIn("heredoc", res.get("reason", "").lower())

        safe = [
            "cat <<-\\EOF > /tmp/ok.txt\ndon't fail\nEOF",
            "cat <<-\\EOF > /tmp/ok.txt\n\tdon't fail\n\tEOF\necho done",
            "cat <<E\\OF > /tmp/ok.txt\ndon't fail\nEOF",
            'cat << "-" > /tmp/ok.txt\ndon\'t fail\n-',
        ]
        for cmd in safe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

        chained_bad = "cat <<-\\EOF > /tmp/ok.txt\ndon't fail\nEOF\ngit clean -fd"
        self.assertEqual(self.run_guard(chained_bad, cwd="/opt/repo").get("decision"), "deny")

    def test_ansi_c_quoting_c3(self):
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import shell_guard

        toks = shell_guard.tokenize_shell_tokens("echo $'a\\'b'")
        self.assertEqual([str(t) for t in toks], ["echo", "a'b"])
        self.assertTrue(toks[1].has_quotes)
        self.assertFalse(toks[1].is_redir)
        for attr in ("HEREDOC_RE", "WRAPPERS", "MktempState", "advance_quote_state", "extract_output_redir_targets", "scan_atomic_expansion"):
            self.assertTrue(hasattr(shell_guard, attr), f"Missing re-export: {attr}")

        blocked = [
            ("$'rm' -rf /", "deny"),
            ("bash -c $'rm -rf /'", "deny"),
            ("git $'clean' -fd", "deny"),
            ("$'\\x72\\x6d' -rf /", "deny"),
            ("$'\\162\\155' -rf /", "deny"),
            ("bash -c $'echo \\'ok\\'; rm -rf /'", "deny"),
            ("echo $'\\\\' && rm -rf /", "deny"),
            ("rm -rf $'>'", "force_ask"),
            ('tmp_d=$(mktemp -d) && $\'unset\' tmp_d && rm -rf "$tmp_d"', "force_ask"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        for safe_cmd in (
            "echo $'a\\'b'",
            "echo $'a\\'b; rm -rf /'",
            "echo $((1 + 2)) $(echo ok) ${HOME}",
            "echo \"$'rm -rf /'\"",
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_heredoc_pipeline_tee_c5(self):
        unsafe = [
            "cat << EOF | tee src/foo.ts\nhello\nEOF",
            "cat << EOF | tee -a src/foo.ts\nhello\nEOF",
            "cat << EOF |& tee src/foo.ts\nhello\nEOF",
            "cat << EOF | grep hello | tee /tmp/ok.txt src/foo.ts\nhello\nEOF",
            "cat << EOF | /usr/bin/env tee -a src/foo.ts\nhello\nEOF",
            "cat << EOF | tee src/foo.ts\nEOF",
            "(cat << EOF) | tee src/foo.ts\nhello\nEOF",
            "{ cat << EOF; } | tee src/foo.ts\nhello\nEOF",
        ]
        for cmd in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")
            self.assertIn("heredoc", res.get("reason", "").lower())

        for safe_cmd in (
            "cat << EOF | tee /tmp/ok.txt\nhi\nEOF",
            "cat << EOF > /tmp/ok.txt && echo hi | tee src/foo.ts\nhi\nEOF",
            "echo hi | tee src/foo.ts",
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_process_substitution_c6(self):
        blocked = [
            ('bash --rcfile <(echo ok) -c "rm -rf /"', "deny"),
            ('bash --init-file <(echo ok) -c "git clean -fd"', "deny"),
            ('bash --rcfile <(echo "a)b") -c "rm -rf /"', "deny"),
            ("bash --rcfile <(echo $'a\\'b)') -c \"rm -rf /\"", "deny"),
        ]
        for cmd, expected in blocked:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), expected, f"Expected {expected} for: {cmd}, got: {res}")

        for safe_cmd in (
            'bash --rcfile <(echo ok) -c "echo hi"',
            "cat <(echo ok) > /tmp/ok.txt",
            "diff <(echo a) >(cat)",
            'tmp_d=$(mktemp -d) && diff <(ls "$tmp_d") <(echo x) && rm -rf "$tmp_d"',
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_mktemp_tmpdir_expr_positive_allow(self):
        unset_env = {k: v for k, v in os.environ.items() if k != "TMPDIR"}
        safe_env = dict(unset_env, TMPDIR="/tmp")
        cases = [
            ("PROBE_DIR=$(mktemp -d -- \"${TMPDIR:-/tmp}/teamwork_probe.XXXXXX\") && cat << 'EOF' > \"$PROBE_DIR/a.py\"\nprint(1)\nEOF\nrm -rf \"$PROBE_DIR\"", None),
            ('TMPD=$(mktemp -d -- "${TMPDIR:-/tmp}/teamwork_probe.XXXXXX") && ls "$TMPD" && rm -rf "$TMPD"', None),
            ('TMPD=$(mktemp -d -p "${TMPDIR:-/tmp}" probe.XXXXXX) && rm -rf "$TMPD"', None),
            ('TMPD=$(mktemp -d -p"${TMPDIR:-/tmp}" probe.XXXXXX) && rm -rf "$TMPD"', None),
            ('TMPD=$(mktemp -d --tmpdir="${TMPDIR:-/tmp}") && rm -rf "$TMPD"', None),
            ('TMPD=$(mktemp -d --tmpdir "${TMPDIR:-/tmp}") && rm -rf "$TMPD"', None),
            ('TMPD=$(mktemp -d --tmpdir="$TMPDIR") && rm -rf "$TMPD"', safe_env),
            ('TMPD=$(mktemp -d -- "$TMPDIR/probe.XXXXXX") && rm -rf "$TMPD"', safe_env),
            ('TMPD=$(mktemp -d -- "${TMPDIR}/probe.XXXXXX") && rm -rf "$TMPD"', safe_env),
            ('TMPD=$(mktemp -d -- "${TMPDIR-/tmp}/probe.XXXXXX") && rm -rf "$TMPD"', safe_env),
            ('TMPD=$(mktemp -d -- "${TMPDIR:=/tmp}/probe.XXXXXX") && rm -rf "$TMPD"', unset_env),
            ('unset TMPDIR && TMPD=$(mktemp -d) && rm -rf "$TMPD"', safe_env),
            ('unset TMPDIR && TMPD=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$TMPD"', safe_env),
            ('TMPDIR="" && TMPD=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$TMPD"', safe_env),
            ('export TMPDIR="${TMPDIR:-/tmp}" && TMPD=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$TMPD"', unset_env),
            ('TMPD=$(TMPDIR="${TMPDIR:-/tmp}" mktemp -d) && rm -rf "$TMPD"', unset_env),
            ('PROBE_DIR=$(mktemp -d -- "${TMPDIR:-/tmp}/sub/teamwork_probe.XXXXXX") && rm -rf "$PROBE_DIR"', unset_env),
            ('TMPD=$(mktemp -d -- "${TMPDIR:-/tmp}"/\'x.XXXXXX\') && rm -rf "$TMPD"', unset_env),
        ]
        for cmd, env in cases:
            res = self.run_guard(cmd, cwd="/opt/repo", env=env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_mktemp_tmpdir_f01_unset_empty_and_tainted_env_force_ask(self):
        unset_env = {k: v for k, v in os.environ.items() if k != "TMPDIR"}
        empty_env = dict(unset_env, TMPDIR="")
        safe_env = dict(unset_env, TMPDIR="/tmp")
        evil_env = dict(unset_env, TMPDIR="/opt/repo")
        cases = [
            ('unset TMPDIR && tmp_d=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$tmp_d"', safe_env),
            ('unset TMPDIR && tmp_d=$(mktemp -d -- "${TMPDIR}/x.XXXXXX") && rm -rf "$tmp_d"', safe_env),
            ('unset TMPDIR && tmp_d=$(mktemp -d -- "${TMPDIR-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"', safe_env),
            ('unset TMPDIR && tmp_d=$(mktemp -d -p "$TMPDIR") && rm -rf "$tmp_d"', safe_env),
            ('tmp_d=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$tmp_d"', unset_env),
            ('tmp_d=$(mktemp -d -- "${TMPDIR}/x.XXXXXX") && rm -rf "$tmp_d"', unset_env),
            ('tmp_d=$(mktemp -d -- "${TMPDIR-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"', unset_env),
            ('tmp_d=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$tmp_d"', empty_env),
            ('tmp_d=$(mktemp -d -- "${TMPDIR-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"', empty_env),
            ('TMPDIR="" && tmp_d=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$tmp_d"', safe_env),
            ('TMPDIR="" && tmp_d=$(mktemp -d -- "${TMPDIR-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"', safe_env),
            ('TMPDIR="" && tmp_d=$(mktemp -d) && rm -rf "$tmp_d"', safe_env),
            ('tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"', evil_env),
            ('tmp_d=$(mktemp -d) && rm -rf "$tmp_d"', evil_env),
        ]
        for cmd, env in cases:
            res = self.run_guard(cmd, cwd="/opt/repo", env=env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

    def test_mktemp_tmpdir_f02_quote_provenance_force_ask(self):
        unsafe_cmds = [
            "tmp_d=$(mktemp -d -- '${TMPDIR:-/tmp}/x.XXXXXX') && rm -rf \"$tmp_d\"",
            "tmp_d=$(mktemp -d -- '${TMPDIR:-/tmp}/x.XXXXXX') && rm -rf \"${tmp_d}\"/*",
            'tmp_d=$(mktemp -d -- \\${TMPDIR:-/tmp}/x.XXXXXX) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -- "\\${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            "tmp_d=$(mktemp -d -- $'\\x24{TMPDIR:-/tmp}/x.XXXXXX') && rm -rf \"$tmp_d\"",
            "tmp_d=$(mktemp -d -- $'\\x24'{TMPDIR:-/tmp}/x.XXXXXX) && rm -rf \"$tmp_d\"",
            "tmp_d=$(mktemp -d -p '${TMPDIR:-/tmp}' x.XXXXXX) && rm -rf \"$tmp_d\"",
            "tmp_d=$(mktemp -d -p'${TMPDIR:-/tmp}' x.XXXXXX) && rm -rf \"$tmp_d\"",
            "tmp_d=$(mktemp -d --tmpdir='${TMPDIR:-/tmp}') && rm -rf \"$tmp_d\"",
            "TMPDIR='${TMPDIR:-/tmp}' && tmp_d=$(mktemp -d -- \"$TMPDIR/x.XXXXXX\") && rm -rf \"$tmp_d\"",
            "TMPDIR='${TMPDIR:-/tmp}' && tmp_d=$(mktemp -d) && rm -rf \"$tmp_d\"",
            'TMPDIR=\\${TMPDIR:-/tmp} && tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            "tmp_d=$(TMPDIR='${TMPDIR:-/tmp}' mktemp -d) && rm -rf \"$tmp_d\"",
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")


    def test_mktemp_tmpdir_f03_self_laundering_and_eval_force_ask(self):
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from mktemp_guard import _check_mktemp_cmd_safe

        self.assertFalse(_check_mktemp_cmd_safe('TMPDIR="${TMPDIR:-/tmp}" mktemp -d', "/opt/repo", ["/tmp"], chain_tmpdir=""))
        unsafe_cmds = [
            'TMPDIR=/opt/repo && TMPDIR="${TMPDIR:-/tmp}" && tmp_d=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$tmp_d"',
            'TMPDIR=/opt/repo && TMPDIR="${TMPDIR:-/tmp}" && tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'TMPDIR=/opt/repo; TMPDIR="${TMPDIR:-/tmp}" tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'TMPDIR=/opt/repo; tmp_d=$(TMPDIR="${TMPDIR:-/tmp}" mktemp -d) && rm -rf "$tmp_d"',
            'tmp_d=$(TMPDIR=/opt/repo TMPDIR="${TMPDIR:-/tmp}" mktemp -d) && rm -rf "$tmp_d"',
            'eval "x=1" && tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'source env.sh && tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            '. env.sh && tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'unset TMPDIR && if true; then TMPDIR=/tmp; fi; tmp_d=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$tmp_d"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")


    def test_mktemp_tmpdir_f04_tail_and_invalid_expansion_force_ask(self):
        unsafe_cmds = [
            'tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/$(id).XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/`pwd`.XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/$HOME/x.XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/../../opt/repo/x.XXXXXX") && rm -rf "$tmp_d"',
            "tmp_d=$(mktemp -d -- \"${TMPDIR:-/tmp}/\"$'\\x2e\\x2e/opt/repo/x.XXXXXX') && rm -rf \"$tmp_d\"",
            'tmp_d=$(mktemp -d -- "${EVIL_VAR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -- "${TMPDIR:-/opt/repo}/x.XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -- "${TMPDIR:+/opt/repo}/x.XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}evil/x.XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/.") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}") && rm -rf "$tmp_d"',
            "rm -rf $TMPDIR/*",
            'rm -rf "${TMPDIR:-/tmp}/foo"',
            "cat << 'EOF' > \"${TMPDIR:-/tmp}/foo\"\nhi\nEOF",
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")


    def test_heredoc_and_rm_quote_parity_and_ansic_escape(self):
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from mktemp_guard import _is_safe_mktemp_var_target

        self.assertTrue(_is_safe_mktemp_var_target("$PROBE_DIR/a.py", "cat << 'EOF' > \"$PROBE_DIR/a.py\"", {"PROBE_DIR"}))
        self.assertTrue(_is_safe_mktemp_var_target("$PROBE_DIR", "rm -rf 'foo' \"$PROBE_DIR\"", {"PROBE_DIR"}))
        for bad_tgt, bad_stmt, vset in (
            ("$PROBE_DIR/a.py", "cat << 'EOF' > '$PROBE_DIR/a.py'", {"PROBE_DIR"}),
            ("$tmp_d", "rm -rf $'\\x24tmp_d'", {"tmp_d"}),
            ("$tmp_d", "rm -rf $'\\044tmp_d'", {"tmp_d"}),
            ("$tmp_d", "rm -rf $'\\x24'tmp_d", {"tmp_d"}),
            ("$tmp_d", "rm -rf \\$tmp_d", {"tmp_d"}),
            ("$tmp_d", "rm -rf '$tmp_d'", {"tmp_d"}),
        ):
            self.assertFalse(_is_safe_mktemp_var_target(bad_tgt, bad_stmt, vset))

        safe_cmds = [
            ("PROBE_DIR=$(mktemp -d) && cat << 'EOF' > \"$PROBE_DIR/a.py\"\nprint(1)\nEOF\nrm -rf \"$PROBE_DIR\"", "/opt/repo"),
            ("PROBE_DIR=$(mktemp -d) && cat <<- 'EOF' > \"$PROBE_DIR/a.py\"\n\tprint(1)\n\tEOF\nrm -rf \"$PROBE_DIR\"", "/opt/repo"),
            ("PROBE_DIR=$(mktemp -d) && rm -rf 'foo' \"$PROBE_DIR\"", "/tmp"),
        ]
        for cmd, cwd in safe_cmds:
            res = self.run_guard(cmd, cwd=cwd)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

        unsafe_cmds = [
            "tmp_d=$(mktemp -d) && rm -rf $'\\x24tmp_d'",
            "tmp_d=$(mktemp -d) && rm -rf $'\\044tmp_d'",
            "tmp_d=$(mktemp -d) && rm -rf $'\\x24'tmp_d",
            'tmp_d=$(mktemp -d) && rm -rf \\$tmp_d',
            "tmp_d=$(mktemp -d) && rm -rf '$tmp_d'",
            "tmp_d=$(mktemp -d) && rm -rf '$'tmp_d",
            "PROBE_DIR=$(mktemp -d) && cat << 'EOF' > '$PROBE_DIR/a.py'\nhi\nEOF",
            "PROBE_DIR=$(mktemp -d) && cat << 'EOF' > \\$PROBE_DIR/a.py\nhi\nEOF",
            "PROBE_DIR=$(mktemp -d) && cat << 'EOF' > $'\\x24PROBE_DIR/a.py'\nhi\nEOF",
            "false && tmp_d=$(mktemp -d -- \"${TMPDIR:-/tmp}/x.XXXXXX\")\nrm -rf \"$tmp_d\"",
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")



    def test_quote_boundary_and_locale_dollar_c1(self):
        unsafe_cmds = [
            "tmp_d=$(mktemp -d) && rm -rf \"$\"'tmp_d'",
            'tmp_d=$(mktemp -d) && rm -rf "$""tmp_d"',
            'tmp_d=$(mktemp -d) && rm -rf $"tmp_d"',
            'tmp_d=$(mktemp -d) && rm -rf $"$tmp_d"',
            "PROBE_DIR=$(mktemp -d) && cat << 'EOF' > \"$\"'PROBE_DIR/a.py'\nhi\nEOF",
            "PROBE_DIR=$(mktemp -d) && cat << 'EOF' > $\"PROBE_DIR/a.py\"\nhi\nEOF",
            'tmp_d=$(mktemp -d -- "$""{TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -- $"${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && rm -rf $\\tmp_d',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        self.assertEqual(self.run_guard('echo $"a\\"b" && git status', cwd="/opt/repo").get("decision"), "allow")
        self.assertEqual(self.run_guard('echo $"a\\\\"; rm -rf /', cwd="/opt/repo").get("decision"), "deny")
        safe_probe = "PROBE_DIR=$(mktemp -d -- \"${TMPDIR:-/tmp}/teamwork_probe.XXXXXX\") && cat << 'EOF' > \"$PROBE_DIR/a.py\"\nprint(1)\nEOF\nrm -rf \"$PROBE_DIR\""
        self.assertEqual(self.run_guard(safe_probe, cwd="/opt/repo").get("decision"), "allow")

    def test_branch_and_pipe_tmpdir_rollback_c2(self):
        evil_env = {k: v for k, v in os.environ.items() if k != "TMPDIR"}
        evil_env["TMPDIR"] = "/opt/repo"
        unsafe_cmds = [
            'false && unset TMPDIR; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'false && TMPDIR=""; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'true || unset TMPDIR; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'true || TMPDIR=""; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'if false; then unset TMPDIR; fi; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'if true; then unset TMPDIR; else echo ok; fi; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'unset TMPDIR | cat; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'true || { unset TMPDIR; }; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            '{ unset TMPDIR; } | cat; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'while false; do unset TMPDIR; done; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'echo ok | unset TMPDIR; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'echo ok | { unset TMPDIR; }; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'unset -f TMPDIR; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_cmd = 'unset TMPDIR && tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"'
        self.assertEqual(self.run_guard(safe_cmd, cwd="/opt/repo", env=evil_env).get("decision"), "allow")

    def test_top_level_param_assign_tmpdir_c3(self):
        unset_env = {k: v for k, v in os.environ.items() if k != "TMPDIR"}
        for cmd in (
            'echo "${TMPDIR:=/opt/repo}" && tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'echo ${TMPDIR=/opt/repo} && tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'echo "${FOO:-${TMPDIR:=/opt/repo}}" && tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
        ):
            res = self.run_guard(cmd, cwd="/opt/repo", env=unset_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_sub = 'TMPD=$(mktemp -d -- "${TMPDIR:=/tmp}/probe.XXXXXX") && tmp_d2=$(mktemp -d -- "${TMPDIR:-/tmp}/p2.XXXXXX") && rm -rf "$TMPD" "$tmp_d2"'
        self.assertEqual(self.run_guard(safe_sub, cwd="/opt/repo", env=unset_env).get("decision"), "allow")

    def test_multi_assignment_tmpdir_persist_c4(self):
        unset_env = {k: v for k, v in os.environ.items() if k != "TMPDIR"}
        evil_env = dict(unset_env, TMPDIR="/opt/repo")
        for cmd in (
            'TMPDIR=/opt/repo a=1; tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'TMPDIR=/opt/repo a=$(mktemp -d); tmp_d2=$(mktemp -d) && rm -rf "$tmp_d2"',
            'a=1 TMPDIR=/opt/repo b=2; tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
        ):
            res = self.run_guard(cmd, cwd="/opt/repo", env=unset_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_multi = 'TMPDIR=/tmp a=1; tmp_d=$(mktemp -d) && rm -rf "$tmp_d"'
        self.assertEqual(self.run_guard(safe_multi, cwd="/opt/repo", env=evil_env).get("decision"), "allow")

    def test_inner_prefix_tmpdir_masking_c5(self):
        unset_env = {k: v for k, v in os.environ.items() if k != "TMPDIR"}
        evil_env = dict(unset_env, TMPDIR="/opt/repo")
        for cmd, env in (
            ('TMPDIR=/opt/repo; tmp_d=$(TMPDIR=/tmp mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"', unset_env),
            ('TMPDIR=/opt/repo; tmp_d=$(TMPDIR=/tmp mktemp -d -p "${TMPDIR:-/tmp}" x.XXXXXX) && rm -rf "$tmp_d"', unset_env),
            ('TMPDIR=/opt/repo; tmp_d=$(TMPDIR=/tmp mktemp -d --tmpdir="${TMPDIR:-/tmp}") && rm -rf "$tmp_d"', unset_env),
            ('tmp_d=$(TMPDIR=/tmp mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"', evil_env),
        ):
            res = self.run_guard(cmd, cwd="/opt/repo", env=env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        for safe_cmd in (
            'TMPDIR=/opt/repo; tmp_d=$(TMPDIR=/tmp mktemp -d) && rm -rf "$tmp_d"',
            'TMPDIR=/tmp; tmp_d=$(TMPDIR=/opt/repo mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
        ):
            self.assertEqual(self.run_guard(safe_cmd, cwd="/opt/repo", env=unset_env).get("decision"), "allow")

    def test_subshell_and_env_tmpdir_propagation_c6(self):
        unset_env = {k: v for k, v in os.environ.items() if k != "TMPDIR"}
        evil_env = dict(unset_env, TMPDIR="/opt/repo")
        safe_env = dict(unset_env, TMPDIR="/tmp")
        unsafe = [
            ('TMPDIR=/opt/repo bash -c \'tmp_d=$(mktemp -d) && rm -rf "$tmp_d"\'', unset_env),
            ('export TMPDIR=/opt/repo; bash -c \'tmp_d=$(mktemp -d) && rm -rf "$tmp_d"\'', unset_env),
            ('env TMPDIR=/opt/repo bash -c \'tmp_d=$(mktemp -d) && rm -rf "$tmp_d"\'', unset_env),
            ('env -i TMPDIR="${TMPDIR:-/tmp}" bash -c \'tmp_d=$(mktemp -d) && rm -rf "$tmp_d"\'', evil_env),
            ('env -u TMPDIR bash -c \'tmp_d=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$tmp_d"\'', safe_env),
            ('TMPDIR=/tmp; bash -c \'tmp_d=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$tmp_d"\'', unset_env),
            ('TMPDIR=/opt/repo; TMPDIR=/tmp bash -c "tmp_d=\\$(mktemp -d -- \\"${TMPDIR:-/tmp}/x.XXXXXX\\") && rm -rf \\"\\$tmp_d\\""', unset_env),
            ('env -S "TMPDIR=/opt/repo bash -c \'tmp_d=\\$(mktemp -d) && rm -rf \\"\\$tmp_d\\"\'"', unset_env),
            ('export TMPDIR=/opt/repo; bash -c \'sh -c "tmp_d=\\$(mktemp -d) && rm -rf \\"\\$tmp_d\\""\'', unset_env),
        ]
        for cmd, env in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo", env=env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe = [
            ('TMPDIR=/tmp bash -c \'tmp_d=$(mktemp -d) && rm -rf "$tmp_d"\'', evil_env),
            ('env -u TMPDIR bash -c \'tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"\'', evil_env),
            ('env -i bash -c \'tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"\'', evil_env),
            ('env -iu TMPDIR bash -c \'tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"\'', evil_env),
            ('export TMPDIR=/tmp; bash -c \'tmp_d=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$tmp_d"\'', unset_env),
        ]
        for cmd, env in safe:
            res = self.run_guard(cmd, cwd="/opt/repo", env=env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_outer_shell_expansion_shell_c_and_env_split_r3_c1(self):
        env_with_tmp_d = dict(os.environ, tmp_d="/opt/repo/important")
        unsafe = [
            ('tmp_d=/opt/repo/important; bash -c "tmp_d=$(mktemp -d) && rm -rf $tmp_d"', None),
            ('bash -c "tmp_d=$(mktemp -d) && rm -rf $tmp_d"', None),
            ('bash -c "tmp_d=$(mktemp -d) && rm -rf $tmp_d"', env_with_tmp_d),
            ('PROBE_DIR=/opt/repo; bash -c "PROBE_DIR=$(mktemp -d) && cat << EOF > $PROBE_DIR/evil.py\nhi\nEOF"', None),
            ('tmp_d=/opt/repo/important; env -S "bash -c \'tmp_d=$(mktemp -d) && rm -rf $tmp_d\'"', None),
            ('tmp_d=/opt/repo/important; env --split-string="bash -c \'tmp_d=$(mktemp -d) && rm -rf $tmp_d\'"', None),
            ('tmp_d=/opt/repo/important; env -S"bash -c \'tmp_d=$(mktemp -d) && rm -rf $tmp_d\'"', None),
            ('tmp_d=/opt/repo/important; env -iS "bash -c \'tmp_d=$(mktemp -d) && rm -rf $tmp_d\'"', None),
            ('tmp_d=/opt/repo/important; bash -c "tmp_d=`mktemp -d` && rm -rf $tmp_d"', None),
            ('tmp_d=/opt/repo/important; bash -c "echo $HOME && sh -c \'tmp_d=\\$(mktemp -d) && rm -rf \\$tmp_d\'"', None),
        ]
        for cmd, env in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo", env=env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        self.assertEqual(self.run_guard('bash -c "rm -rf /"', cwd="/opt/repo").get("decision"), "deny")
        for safe_cmd in (
            'bash -c "echo $HOME"',
            'tmp_d=$(mktemp -d) && bash -c "echo $HOME" && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && env -S "echo $HOME" && rm -rf "$tmp_d"',
            'bash -c \'tmp_d=`mktemp -d` && rm -rf "$tmp_d"\'',
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_brace_expansion_dotdot_traversal_r3_c2(self):
        unsafe = [
            'tmp_d=$(mktemp -d) && rm -rf "$tmp_d"/{a,..}/{a,..}/{a,..}/opt/repo',
            'tmp_d=$(mktemp -d) && rm -rf "$tmp_d"/{..,a}/opt/repo',
            'tmp_d=$(mktemp -d) && rm -rf "${tmp_d}"/{a,../opt/repo}',
            "PROBE_DIR=$(mktemp -d) && cat << 'EOF' > \"$PROBE_DIR\"/{a,..}/evil.py\nhi\nEOF",
        ]
        for cmd in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        for safe_cmd in ('tmp_d=$(mktemp -d) && rm -rf "$tmp_d"/{a,b}', 'tmp_d=$(mktemp -d) && rm -rf "$tmp_d"/{1..3}'):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_locale_quote_live_expansion_and_fail_closed_r3_c3(self):
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from mktemp_guard import _check_mktemp_cmd_safe
        from shell_tokens import tokenize_shell_tokens

        toks = tokenize_shell_tokens('echo $"$TMPDIR/x" $"ok" $\'a\'')
        self.assertTrue(toks[1].has_locale_quote)
        self.assertEqual(toks[1].live_dollars, (0,))
        self.assertTrue(toks[2].has_locale_quote)
        self.assertEqual(toks[2].live_dollars, ())
        self.assertFalse(toks[3].has_locale_quote)
        self.assertFalse(_check_mktemp_cmd_safe('mktemp -d -- $"/tmp/x.XXXXXX"', "/opt/repo", ["/tmp"]))

        unsafe = [
            'TMPDIR=/opt/repo; TMPDIR=/tmp bash -c $"tmp_d=$(mktemp -d -- $TMPDIR/x.XXXXXX) && rm -rf $tmp_d"',
            'tmp_d=/opt/repo/target; bash -c $"tmp_d=$(mktemp -d) && rm -rf $tmp_d"',
            'tmp_d=$(mktemp -d -- $"/tmp/x.XXXXXX") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d -p $"/tmp" x.XXXXXX) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d --tmpdir=$"/tmp") && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d --suffix=$"x") && rm -rf "$tmp_d"',
            'TMPDIR=$"/tmp" tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'tmp_d=$(mktemp -d) && rm -rf $"/tmp/x"',
            "cat << 'EOF' > $\"/tmp/ok.py\"\nhi\nEOF",
        ]
        for cmd in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        self.assertEqual(self.run_guard('bash -c $"rm -rf /"', cwd="/opt/repo").get("decision"), "deny")
        self.assertEqual(self.run_guard('bash -c $"echo $HOME"', cwd="/opt/repo").get("decision"), "allow")

    def test_tmpdir_array_and_paren_assignment_taints_r3_c4(self):
        unsafe = [
            'TMPDIR=/tmp; TMPDIR[0]=/opt/repo; tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'TMPDIR=/tmp; TMPDIR=(/opt/repo); tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'TMPDIR=/tmp; TMPDIR=( /opt/repo ); tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'TMPDIR=/tmp; declare -a TMPDIR=(/opt/repo); tmp_d=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$tmp_d"',
            'TMPDIR=/tmp; TMPDIR[0]=/opt/repo; tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
            'TMPDIR=/tmp; TMPDIR=(/opt/repo); tmp_d=$(mktemp -d) && rm -rf "$tmp_d"',
        ]
        for cmd in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        for safe_cmd in (
            'TMPDIR="" && TMPD=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$TMPD"',
            'TMPDIR=/tmp; TMPD=$(mktemp -d -- "${TMPDIR:-/tmp}/x.XXXXXX") && rm -rf "$TMPD"',
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_dq_dollars_ifs_and_template_split_glob_c1(self):
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from shell_tokens import tokenize_shell_tokens
        from tmpdir_guard import _slice_token

        toks = tokenize_shell_tokens('"$PROBE_DIR" ""$PROBE_DIR "${TMPDIR:-/tmp}"/\'x.XXXXXX\' --tmpdir=$TMPDIR --tmpdir="$TMPDIR"')
        self.assertEqual(toks[0].dq_dollars, (0,))
        self.assertEqual(toks[1].dq_dollars, ())
        self.assertEqual(toks[2].dq_dollars, (0,))
        self.assertEqual(_slice_token(toks[3], 9).dq_dollars, ())
        self.assertEqual(_slice_token(toks[4], 9).dq_dollars, (0,))

        unsafe = [
            'PROBE_DIR=$(mktemp -d "/tmp/x . XXXXXX") && rm -rf $PROBE_DIR',
            'PROBE_DIR=$(mktemp -d "/tmp/x . XXXXXX") && rm -rf "$PROBE_DIR"',
            "PROBE_DIR=$(mktemp -d) && rm -rf $PROBE_DIR",
            'PROBE_DIR=$(mktemp -d) && rm -rf ""$PROBE_DIR',
            'PROBE_DIR=$(mktemp -d) && IFS=/ && rm -rf "$PROBE_DIR"',
            "PROBE_DIR=$(mktemp -d) && IFS=/ && rm -rf $PROBE_DIR",
            'PROBE_DIR=$(mktemp -d) && export IFS=/ && rm -rf "$PROBE_DIR"',
            'PROBE_DIR=$(mktemp -d) && unset IFS && rm -rf "$PROBE_DIR"',
            'PROBE_DIR=$(IFS=/ mktemp -d) && rm -rf "$PROBE_DIR"',
            'PROBE_DIR=$(mktemp -d "/tmp/x *.XXXXXX") && rm -rf $PROBE_DIR',
            'PROBE_DIR=$(mktemp -d "/tmp/x *.XXXXXX") && rm -rf "$PROBE_DIR"',
            'PROBE_DIR=$(mktemp -d -- "${TMPDIR:-/tmp}/x *.XXXXXX") && rm -rf "$PROBE_DIR"',
            'PROBE_DIR=$(mktemp -d -- "${TMPDIR:-/tmp}"/{a,b}.XXXXXX) && rm -rf "$PROBE_DIR"',
            "PROBE_DIR=$(mktemp -d) && cat << 'EOF' | tee $PROBE_DIR\nhi\nEOF",
            "PROBE_DIR=$(mktemp -d) && cat << 'EOF' | tee $PROBE_DIR/x.py\nhi\nEOF",
            "PROBE_DIR=$(mktemp -d) && cat << 'EOF' > $PROBE_DIR/x.py\nhi\nEOF",
            'TMPDIR="/tmp/a /opt/repo" && PROBE_DIR=$(mktemp -d -- $TMPDIR/x.XXXXXX) && rm -rf "$PROBE_DIR"',
            'TMPDIR="/tmp/a /opt/repo" && PROBE_DIR=$(mktemp -d -- ${TMPDIR:-/tmp}/x.XXXXXX) && rm -rf "$PROBE_DIR"',
            'TMPDIR="/tmp/a /opt/repo" && PROBE_DIR=$(mktemp -d -p $TMPDIR x.XXXXXX) && rm -rf "$PROBE_DIR"',
            'TMPDIR="/tmp/a /opt/repo" && PROBE_DIR=$(mktemp -d -- "$TMPDIR/x.XXXXXX") && rm -rf "$PROBE_DIR"',
            'TMPDIR=/tmp && PROBE_DIR=$(mktemp -d -- $TMPDIR/x.XXXXXX) && rm -rf "$PROBE_DIR"',
            'TMPDIR=/tmp && PROBE_DIR=$(mktemp -d -- ${TMPDIR:-/tmp}/x.XXXXXX) && rm -rf "$PROBE_DIR"',
            'TMPDIR=/tmp && PROBE_DIR=$(mktemp -d -p $TMPDIR x.XXXXXX) && rm -rf "$PROBE_DIR"',
            'TMPDIR=/tmp && PROBE_DIR=$(mktemp -d --tmpdir=$TMPDIR) && rm -rf "$PROBE_DIR"',
            'VAR=/tmp && TMPDIR="$VAR" && PROBE_DIR=$(mktemp -d) && rm -rf "$PROBE_DIR"',
        ]
        for cmd in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe = [
            "PROBE_DIR=$(mktemp -d -- \"${TMPDIR:-/tmp}/teamwork_probe.XXXXXX\") && chmod 700 \"$PROBE_DIR\" && cat << 'EOF' > \"$PROBE_DIR/p.py\"\nprint(1)\nEOF\npython3 \"$PROBE_DIR/p.py\" && rm -rf \"$PROBE_DIR\"",
            'PROBE_DIR=$(mktemp -d -- "${TMPDIR:-/tmp}/teamwork_probe.XXXXXX") && rm -rf "${PROBE_DIR}"/*',
            'PROBE_DIR=$(mktemp -d -- "${TMPDIR:-/tmp}"/\'x.XXXXXX\') && rm -rf "$PROBE_DIR"',
            'TMPDIR=/tmp && PROBE_DIR=$(mktemp -d --tmpdir="$TMPDIR") && rm -rf "$PROBE_DIR"',
            'TMPDIR=/tmp && PROBE_DIR=$(mktemp -d -p "$TMPDIR" x.XXXXXX) && rm -rf "$PROBE_DIR"',
            "PROBE_DIR=$(mktemp -d) && cat << 'EOF' | tee \"$PROBE_DIR/a.py\"\nprint(1)\nEOF",
        ]
        for cmd in safe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_failed_mktemp_subpath_seq_eviction_c2(self):
        unsafe = [
            'PROBE_DIR=$(mktemp -d "/tmp/nonexistent_dir_xyz_999/x.XXXXXX"); rm -rf "${PROBE_DIR}"/*',
            'PROBE_DIR=$(mktemp -d -- "${TMPDIR:-/tmp}/nonexistent_sub/x.XXXXXX")\nrm -rf "${PROBE_DIR}"/*',
            'PROBE_DIR=$(mktemp -d -- "${TMPDIR:-/tmp}/nonexistent_sub/x.XXXXXX") && echo hi; rm -rf "${PROBE_DIR}"/*',
            'PROBE_DIR=$(mktemp -d "/tmp/nonexistent_dir_xyz_999/x.XXXXXX"); rm -rf "$PROBE_DIR/Users"',
            'PROBE_DIR=$(mktemp -d "/tmp/nonexistent_dir_xyz_999/x.XXXXXX"); rm -rf "$PROBE_DIR/"',
            "PROBE_DIR=$(mktemp -d \"/tmp/nonexistent_dir_xyz_999/x.XXXXXX\"); cat << 'EOF' > \"$PROBE_DIR/Users/evil\"\nhi\nEOF",
            "PROBE_DIR=$(mktemp -d \"/tmp/nonexistent_dir_xyz_999/x.XXXXXX\") && cat << 'EOF' > \"$PROBE_DIR/a.py\"\nhi\nEOF\nrm -rf \"${PROBE_DIR}\"/*",
            'export PROBE_DIR=$(mktemp -d "/tmp/nonexistent_dir_xyz_999/x.XXXXXX") && rm -rf "${PROBE_DIR}"/*',
            '! PROBE_DIR=$(mktemp -d "/tmp/nonexistent_dir_xyz_999/x.XXXXXX") && rm -rf "${PROBE_DIR}"/*',
        ]
        for cmd in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe = [
            'PROBE_DIR=$(mktemp -d "/tmp/nonexistent_dir_xyz_999/x.XXXXXX"); rm -rf "$PROBE_DIR"',
            'PROBE_DIR=$(mktemp -d)\nrm -rf "$PROBE_DIR"',
            'PROBE_DIR=$(mktemp -d "/tmp/nonexistent_dir_xyz_999/x.XXXXXX"); rm -rf "${PROBE_DIR:?}"/*',
            "PROBE_DIR=$(mktemp -d \"/tmp/nonexistent_dir_xyz_999/x.XXXXXX\"); cat << 'EOF' > \"${PROBE_DIR:?}/p.py\"\nprint(1)\nEOF",
            "PROBE_DIR=$(mktemp -d -- \"${TMPDIR:-/tmp}/teamwork_probe.XXXXXX\") && chmod 700 \"$PROBE_DIR\" && cat << 'EOF' > \"$PROBE_DIR/p.py\"\nprint(1)\nEOF\nrm -rf \"$PROBE_DIR\"",
        ]
        for cmd in safe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_brace_group_or_rollback_and_and_chain_c3(self):
        unsafe = [
            '{ PROBE_DIR=$(mktemp -d); } || rm -rf "$PROBE_DIR"',
            '{ PROBE_DIR=$(mktemp -d); } && false || rm -rf "$PROBE_DIR"',
            'PROBE_DIR=$(mktemp -d) && false || rm -rf "$PROBE_DIR"',
            'PROBE_DIR=$(mktemp -d) && { echo ok; } || rm -rf "$PROBE_DIR"',
            '( PROBE_DIR=$(mktemp -d) ) || rm -rf "$PROBE_DIR"',
            '{ PROBE_DIR=$(mktemp -d); } ; rm -rf "${PROBE_DIR}"/*',
            '{ PROBE_DIR=$(mktemp -d); echo ok; } && rm -rf "${PROBE_DIR}"/*',
            '{ { PROBE_DIR=$(mktemp -d); }; } || rm -rf "$PROBE_DIR"',
            '! { PROBE_DIR=$(mktemp -d); } && rm -rf "$PROBE_DIR/a"',
            'TMPDIR=/opt/repo; { TMPDIR=/tmp; } || { PROBE_DIR=$(mktemp -d) && rm -rf "$PROBE_DIR"; }',
            'TMPDIR=/opt/repo; { TMPDIR=/tmp; } && false || { PROBE_DIR=$(mktemp -d) && rm -rf "$PROBE_DIR"; }',
        ]
        for cmd in unsafe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe = [
            "{ PROBE_DIR=$(mktemp -d); } && cat << 'EOF' > \"$PROBE_DIR/x.py\" && rm -rf \"$PROBE_DIR\"\nprint(1)\nEOF",
            "{ PROBE_DIR=$(mktemp -d); } && cat << 'EOF' > \"$PROBE_DIR/x.py\"\nprint(1)\nEOF\nrm -rf \"$PROBE_DIR\"",
            '{ PROBE_DIR=$(mktemp -d); } ; rm -rf "$PROBE_DIR"',
            '{ PROBE_DIR=$(mktemp -d); } && rm -rf "${PROBE_DIR}"/*',
        ]
        for cmd in safe:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_inline_self_env_ref_preserved_and_adversarial_blocked(self):
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from tmpdir_guard import _is_self_env_ref

        for ok_rhs in ("$TMPD", "${TMPD}", '"$TMPD"', '"${TMPD}"'):
            self.assertTrue(_is_self_env_ref("TMPD", ok_rhs), ok_rhs)
        for bad_rhs in ("$OTHER", "$TMPD/sub", "${TMPD:-/tmp}", "'$TMPD'", "", '""$TMPD""'):
            self.assertFalse(_is_self_env_ref("TMPD", bad_rhs), bad_rhs)
        self.assertFalse(_is_self_env_ref("", "$TMPD"))

        safe_cmds = [
            'TMPD=$(mktemp -d) && node -e "console.log(1)" TMPD="$TMPD" && TMPD="$TMPD" node -e "console.log(2)" && python3 -c "print(3)" TMPD="$TMPD" && swift -e "print(4)" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD="${TMPD}" node -e "console.log(1)" && cat << \'EOF\' > "$TMPD/probe.py"\nprint(1)\nEOF\nrm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD=$TMPD node -e "console.log(1)" && rm -rf "$TMPD"',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

        unsafe_cmds = [
            'TMPD=$(mktemp -d) && TMPD=/etc node -e "console.log(1)" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD="$OTHER" node -e "console.log(1)" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD="$TMPD/sub" node -e "console.log(1)" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD="${TMPD:-/etc}" node -e "console.log(1)" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD=\'$TMPD\' node -e "console.log(1)" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD="$TMPD"; rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && export TMPD="$TMPD" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD+="$TMPD" node -e "console.log(1)" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD[0]="$TMPD" node -e "console.log(1)" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && IFS=/ TMPD="$TMPD" node -e "console.log(1)" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD="$TMPD" IFS=/ node -e "console.log(1)" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD="$TMPD" eval "TMPD=/" && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD="$TMPD" bash -c \'rm -rf "$TMPD"\'',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

    def test_literal_temp_subdir_assignments_allow_and_adversarial_force_ask(self):
        safe_cmds = [
            "TMPD=\"/tmp/teamwork_probe.abc\" && cat << 'EOF' > \"$TMPD/probe.py\"\nprint(1)\nEOF\nrm -rf \"$TMPD\"",
            "TMPD=\"/var/folders/aa/bbbbbbbbbbbbbbbb/T//teamwork_probe.a1B2c3\" && cat << 'EOF' > \"$TMPD/probe.py\"\nprint(1)\nEOF\nrm -rf \"$TMPD\"",
            "TMPD='/tmp/teamwork_probe.abc' && cat << 'EOF' > \"$TMPD/probe.py\"\nprint(1)\nEOF\nrm -rf \"$TMPD\"",
            "TMPD=/tmp/teamwork_probe.abc && chmod 700 \"$TMPD\" && cat << 'EOF' > \"$TMPD/probe.py\"\nprint(1)\nEOF\nrm -rf \"$TMPD\"",
            "TMPD=\"/var/tmp/teamwork_probe.abc\" && cat << 'EOF' > \"$TMPD/probe.py\"\nprint(1)\nEOF\nrm -rf \"$TMPD\"",
            'TMPD="/private/tmp/teamwork_probe.abc" && rm -rf "$TMPD"',
            "{ TMPD=\"/tmp/teamwork_probe.abc\"; } && cat << 'EOF' > \"$TMPD/probe.py\"\nprint(1)\nEOF\nrm -rf \"$TMPD\"",
            'export TMPD="/tmp/teamwork_probe.abc" && rm -rf "$TMPD"',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

        unsafe_cmds = [
            'TMPD="/tmp" && rm -rf "$TMPD"',
            'TMPD="/tmp/" && rm -rf "$TMPD"',
            'TMPD="/private/tmp/" && rm -rf "$TMPD"',
            'TMPD="/var/tmp" && rm -rf "$TMPD"',
            'TMPD="/private/var/tmp" && rm -rf "$TMPD"',
            'TMPD="/var/folders/aa/bbbbbbbbbbbbbbbb/T" && rm -rf "$TMPD"',
            'TMPD="/var/folders/aa/bbbbbbbbbbbbbbbb/T/" && rm -rf "$TMPD"',
            'TMPD="/var/folders/aa/bbbbbbbbbbbbbbbb/C/probe" && rm -rf "$TMPD"',
            'TMPD="/var/folders/aa" && rm -rf "$TMPD"',
            'TMPD="." && rm -rf "$TMPD"',
            'TMPD="/" && rm -rf "$TMPD"',
            'TMPD="/tmp/." && rm -rf "$TMPD"',
            'TMPD="//tmp/sub" && rm -rf "$TMPD"',
            'TMPD="/tmp/../etc" && rm -rf "$TMPD"',
            'TMPD="/tmp/sub/.." && rm -rf "$TMPD"',
            'TMPD="/tmp/$USER" && rm -rf "$TMPD"',
            "TMPD='/tmp/$USER' && rm -rf \"$TMPD\"",
            'TMPD="/tmp/a b" && rm -rf "$TMPD"',
            'TMPD="/tmp/*" && rm -rf "$TMPD"',
            'TMPD="/tmp/{a,b}" && rm -rf "$TMPD"',
            'TMPD="/tmp/[a]" && rm -rf "$TMPD"',
            'TMPD="/tmp/a?b" && rm -rf "$TMPD"',
            'TMPD="/tmp/~" && rm -rf "$TMPD"',
            'TMPD="/tmp/`id`" && rm -rf "$TMPD"',
            'TMPD="/tmp/a\\\\b" && rm -rf "$TMPD"',
            'TMPD="/tmp/a;b" && rm -rf "$TMPD"',
            "TMPD=$'/tmp/probe' && rm -rf \"$TMPD\"",
            'TMPD=$"/tmp/probe" && rm -rf "$TMPD"',
            'TMPD="/tmp/sub" echo hi && rm -rf "$TMPD"',
            'env TMPD="/tmp/sub" && rm -rf "$TMPD"',
            'sudo TMPD="/tmp/sub" && rm -rf "$TMPD"',
            '{ TMPD="/tmp/sub"; } || rm -rf "$TMPD"',
            '( TMPD="/tmp/sub" ) && rm -rf "$TMPD"',
            '! TMPD="/tmp/sub" && rm -rf "$TMPD"',
            'false && TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'true || TMPD="/tmp/sub" && rm -rf "$TMPD"',
            "export TMPD=\"/tmp/sub\" && cat << 'EOF' > \"$TMPD/x.py\"\nhi\nEOF",
            'declare -i TMPD="/tmp/sub" && rm -rf "$TMPD"',
            'TMPD="/tmp/sub" && TMPD="/opt/bad" && rm -rf "$TMPD"',
            'TMPD="/tmp/sub" && (( TMPD++ )) && rm -rf "$TMPD"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

    def test_literal_temp_symlink_escape_gettempdir_and_a1_parity(self):
        with tempfile.TemporaryDirectory() as custom_root:
            escape_link = os.path.join(custom_root, "escape_repo")
            os.symlink(REPO_DIR, escape_link)
            self_link = os.path.join(custom_root, "self_root")
            os.symlink(custom_root, self_link)
            env = dict(os.environ, TMPDIR=custom_root)

            # Symlink escaping outside temp root and symlink back to TMPDIR root must force_ask
            self.assertEqual(self.run_guard(f'TMPD="{escape_link}" && rm -rf "$TMPD"', env=env).get("decision"), "force_ask")
            self.assertEqual(self.run_guard(f'TMPD="{escape_link}/sub" && rm -rf "$TMPD"', env=env).get("decision"), "force_ask")
            self.assertEqual(self.run_guard(f'TMPD="{self_link}" && rm -rf "$TMPD"', env=env).get("decision"), "force_ask")
            self.assertEqual(self.run_guard(f'TMPD="{custom_root}" && rm -rf "$TMPD"', env=env).get("decision"), "force_ask")
            self.assertEqual(self.run_guard(f'TMPD="{custom_root}/probe_ok" && rm -rf "$TMPD"', env=env).get("decision"), "allow")

        # Synthetic Cluster A1 newline/semicolon vs && / ${TMPD:?} parity
        for bad_a1 in (
            "TMPD=$(mktemp -d)\ncat << 'EOF' > \"$TMPD/p.py\"\nprint(1)\nEOF",
            "TMPD=\"/tmp/teamwork_probe.abc\"\ncat << 'EOF' > \"$TMPD/p.py\"\nprint(1)\nEOF",
            "TMPD=$(mktemp -d); cat << 'EOF' > \"$TMPD/p.py\"\nprint(1)\nEOF",
        ):
            self.assertEqual(self.run_guard(bad_a1, cwd="/opt/repo").get("decision"), "force_ask", bad_a1)
        for ok_a1 in (
            "TMPD=$(mktemp -d)\ncat << 'EOF' > \"${TMPD:?}/p.py\"\nprint(1)\nEOF\nrm -rf \"$TMPD\"",
            "TMPD=\"/tmp/teamwork_probe.abc\"\ncat << 'EOF' > \"${TMPD:?}/p.py\"\nprint(1)\nEOF\nrm -rf \"$TMPD\"",
        ):
            self.assertEqual(self.run_guard(ok_a1, cwd="/opt/repo").get("decision"), "allow", ok_a1)

    def test_quoted_escaped_lhs_assignments_force_ask_and_controls_allow(self):
        """C-1 regression: quoted/escaped LHS or '=' must force_ask while valid unquoted LHS controls allow."""
        unsafe_cmds = [
            'TMPD="/"; \'TMPD\'="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; "TMPD=/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; TMP"D"="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; TMPD\\="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; \\TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; ""TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; TMPD\'\'="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; export \'TMPD\'="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; export "TMPD=/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; \'export\' TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; declare \'TMPD\'="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; declare -x \'TMPD\'="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; declare -i TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; declare -g TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; local TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; readonly TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; env TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; \'if\' TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; \'A\'=1 TMPD="/tmp/sub"; rm -rf "$TMPD"',
            'TMPD="/"; TMPD="/tmp/sub" \'A\'=1; rm -rf "$TMPD"',
            'export TMPDIR=/etc && \'TMPDIR\'="/tmp" && D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/etc && TMPDIR="/tmp" \'A\'=1 && D=$(mktemp -d) && rm -rf "$D"',
            'TMPD=$(TMPDIR=/etc \'TMPDIR\'="/tmp" mktemp -d) && rm -rf "$TMPD"',
            'TMPD="/"; \'TMPD\'=$(mktemp -d); rm -rf "$TMPD"',
            'TMPD="/"; export \'TMPD\'=$(mktemp -d); rm -rf "$TMPD"',
            'TMPD="/"; local TMPD=$(mktemp -d); rm -rf "$TMPD"',
            'TMPD="/"; declare -i TMPD=$(mktemp -d); rm -rf "$TMPD"',
            'TMPD="/"; { \'TMPD\'="/tmp/sub"; } && rm -rf "$TMPD"',
            'TMPD="/"; { TMPD="/tmp/sub" && false; } || rm -rf "$TMPD"',
            'TMPD="/"; ( TMPD="/tmp/sub" ) && rm -rf "$TMPD"',
            'TMPD="/"; TMPD="/tmp/\\sub"; rm -rf "$TMPD"',
            "TMPD=\"/\"; TMPD='/tmp/\\sub'; rm -rf \"$TMPD\"",
            'TMPD="/"; TMPD=/tmp/sub\\ x; rm -rf "$TMPD"',
            'TMPD="/"; TMPD=/tmp/\\$x; rm -rf "$TMPD"',
            "TMPD=\"/\"; TMPD='$(mktemp -d)' && rm -rf \"$TMPD\"",
            'TMPD="/"; TMPD=\\$(mktemp -d) && rm -rf "$TMPD"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_cmds = [
            'TMPD="/tmp/sub" && rm -rf "$TMPD"',
            "TMPD=\"/var/folders/cr/_3dw94dx3gsg308zr8l6ljqh0000gn/T//teamwork_probe.d7A3aI\" && cat << 'EOF' > \"$TMPD/probe.py\"\nprint(1)\nEOF\nrm -rf \"$TMPD\"",
            'TMPD="/"; export TMPD="/tmp/sub" && rm -rf "$TMPD"',
            'TMPD="/"; declare -x TMPD="/tmp/sub" && rm -rf "$TMPD"',
            'TMPD="/"; A=1 TMPD="/tmp/sub" && rm -rf "$TMPD"',
            'TMPD="/"; TMPD="/tmp/sub" 2>/dev/null && rm -rf "$TMPD"',
            'TMPD="/"; 2>/dev/null TMPD="/tmp/sub" && rm -rf "$TMPD"',
            'TMPD="/"; TMPD="/tmp/sub" <<< hi && rm -rf "$TMPD"',
            'TMPD="/"; { TMPD="/tmp/sub"; } && rm -rf "$TMPD"',
            'TMPD="/"; TMPD="$(mktemp -d)" && rm -rf "$TMPD"',
            'TMPD="/"; TMPD=""/tmp/sub && rm -rf "$TMPD"',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_raw_words_and_assign_lhs_unit_helpers(self):
        """Verify extract_raw_words and is_raw_assign_word preserve raw quoting and redirection alignment."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from tmpdir_guard import extract_raw_words, is_raw_assign_word

        self.assertEqual(extract_raw_words('IFS=: read -r tmp_d <<< /'), ['IFS=:', 'read', '-r', 'tmp_d'])
        self.assertEqual(extract_raw_words('2> /dev/null \'TMPD\'="/tmp/sub"'), ["'TMPD'=\"/tmp/sub\""])
        self.assertTrue(is_raw_assign_word('TMPD="/tmp/sub"', "TMPD"))
        self.assertTrue(is_raw_assign_word('TMPD[0]="/tmp/sub"', "TMPD", allow_ext=True))
        self.assertFalse(is_raw_assign_word('TMPD[0]="/tmp/sub"', "TMPD", allow_ext=False))
        for bad in ("'TMPD'=\"/tmp/sub\"", '"TMPD=/tmp/sub"', 'TMP"D"="/tmp/sub"', 'TMPD\\="/tmp/sub"', '\\TMPD="/tmp/sub"'):
            self.assertFalse(is_raw_assign_word(bad, "TMPD", allow_ext=True), bad)
            self.assertFalse(is_raw_assign_word(bad, "TMPD", allow_ext=False), bad)

    def test_unwrap_raw_lhs_and_flow_kw_c1_regression(self):
        """Round-3 C-1: quoted-LHS VAR=... or quoted flow keywords before bash -c/env must force_ask."""
        unsafe_cmds = [
            'TMPDIR="/etc"; \'TMPDIR\'="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            '"TMPDIR=/tmp"() { "$@"; }; export TMPDIR=/etc; "TMPDIR=/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; \'if\' TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; \'TMPDIR\'="/tmp" env bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; TMP"D"="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; TMPDIR\\="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; command \'TMPDIR\'="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -- \'TMPDIR\'="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        for safe_cmd in (
            'TMPDIR="/etc"; TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env \'TMPDIR\'="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import guard_common
        import shell_guard

        _, _, _, _, fail_closed = shell_guard._unwrap_command_core(["echo", "hi"], raw_stmt="echo")
        self.assertTrue(fail_closed)
        self.assertEqual(guard_common.is_dangerous_command_text("rm -rf /opt/repo/x", cwd="/opt/repo"), "rm_outside_scratch")

    def test_prefix_assign_before_decl_builtin_c2_regression(self):
        """Round-3 C-2: A=1 export/declare/readonly/typeset/local and TMPD=$TMPD export must invalidate."""
        unsafe_cmds = [
            'TMPD=$(mktemp -d) && A=1 export TMPD=/ && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD="$TMPD" export TMPD=/ && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && A=1 declare TMPD=/ && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && A=1 readonly TMPD=/ && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && A=1 local TMPD=/ && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && A=1 typeset TMPD=/ && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && A=1 \'export\' TMPD=/ && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && A=1 builtin export TMPD=/ && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && A=1 export TMPD+=/ && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && A=1 export TMPD[0]=/ && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && A=1 export TMPD && rm -rf "$TMPD"',
            'export TMPDIR=/tmp && A=1 export TMPDIR=/etc && D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/etc && A=1 export TMPDIR=/tmp && D=$(mktemp -d) && rm -rf "$D"',
            'TMPD=$(mktemp -d) && A=1 export IFS=: && rm -rf "$TMPD"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        for safe_cmd in (
            'TMPD=$(mktemp -d) && A=1 export OTHER=1 && rm -rf "$TMPD"',
            'TMPD=$(mktemp -d) && TMPD="$TMPD" export OTHER=1 && rm -rf "$TMPD"',
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_decl_modes_preserve_tmpdir_taint_c3_regression(self):
        """Round-3 C-3: non-exporting/flagged/bad_lit decl modes must preserve TMPDIR taint."""
        unsafe_cmds = [
            'export TMPDIR=/etc; local TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; declare -i TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; declare -a TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; declare -A TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; declare -f TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; declare -p TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; export -z TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; export -n TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; export -p TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; export -f TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; readonly TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; declare TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; typeset TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; declare -xi TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; declare +x TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; export TMPDIR="/tmp" -z; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; declare -x TMPDIR="/tmp" -i; D=$(mktemp -d); rm -rf "$D"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        for safe_cmd in (
            'export TMPDIR=/etc; export TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; declare -x TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
            'export TMPDIR=/etc; typeset -x TMPDIR="/tmp"; D=$(mktemp -d); rm -rf "$D"',
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_quoted_cmd_sub_whitespace_c5_regression(self):
        """Round-3 C-5: inner whitespace inside quoted command substitution must not be stripped."""
        for bad_cmd in (
            'TMPD=" $(mktemp -d) " && rm -rf "$TMPD"',
            'TMPD=" $(mktemp -d)" && rm -rf "$TMPD"',
            'TMPD="$(mktemp -d) " && rm -rf "$TMPD"',
            'TMPD="`mktemp -d` " && rm -rf "$TMPD"',
        ):
            res = self.run_guard(bad_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {bad_cmd}, got: {res}")

        for ok_cmd in (
            'TMPD="$(mktemp -d)" && rm -rf "$TMPD"',
            'TMPD="$( mktemp -d )" && rm -rf "$TMPD"',
        ):
            res = self.run_guard(ok_cmd, cwd="/opt/repo")
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {ok_cmd}, got: {res}")

    def test_unset_validation_and_readonly_tmpdir_r4_c1_regression(self):
        """Round-4 C-1: unset must only grant _UNSET_TMPDIR on clean -v scalar operands."""
        evil_env = dict(os.environ, TMPDIR="/opt/repo")
        unsafe_cmds = [
            'export TMPDIR=/opt/repo; unset "TMPDIR[0]"; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset TMPDIR=1; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset +TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset -n TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset -z TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset -f TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset --help TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset - TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset "" TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset TMPDIR -z; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset -- -n TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; env unset TMPDIR && D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; /bin/unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; TMPDIR=/tmp unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; readonly TMPDIR; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; declare -r TMPDIR; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            "export TMPDIR=/opt/repo; unset $'TMPDIR\\n'; D=$(mktemp -d) && rm -rf \"$D\"",
            "export TMPDIR=/opt/repo; unset '\\TMPDIR'; D=$(mktemp -d) && rm -rf \"$D\"",
            'unset "TMPDIR[0]"; D=$(mktemp -d) && rm -rf "$D"',
            'tmp_d=$(mktemp -d) && unset "tmp_d[0]" && rm -rf "$tmp_d"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_cmds = [
            'export TMPDIR=/opt/repo; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset -v TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset -vv TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset -- TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset -v -- TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            "export TMPDIR=/opt/repo; unset 'TMPDIR'; D=$(mktemp -d) && rm -rf \"$D\"",
            'export TMPDIR=/opt/repo; unset "TMPDIR"; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; unset FOO TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_env_short_val_option_stops_i_scan_r4_c2_regression(self):
        """Round-4 C-2: env -ui/-Pi/-Ci/-ai/-Si must not treat consumed value char 'i' as -i."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from tmpdir_guard import _UNSET_TMPDIR, apply_env_flag_to_tmpdir

        for raw_flag, matched, val in (
            ("-ui", "-u", "i"),
            ("-Pi", "-P", "i"),
            ("-Ci", "-C", "i"),
            ("-ai", "-a", "i"),
            ("-Si", "-S", "i"),
            ("-vui", "-u", "i"),
        ):
            self.assertEqual(apply_env_flag_to_tmpdir(raw_flag, matched, val, "/etc"), "/etc", raw_flag)
        for raw_flag, matched, val in (
            ("-iu", "-u", "FOO"),
            ("-iu", "-u", "TMPDIR"),
            ("-i", None, None),
            ("-iv", None, None),
            ("-iS", "-S", "echo hi"),
            ("-", None, None),
            ("--ignore-environment", None, None),
        ):
            self.assertEqual(apply_env_flag_to_tmpdir(raw_flag, matched, val, "/etc"), _UNSET_TMPDIR, raw_flag)

        evil_env = dict(os.environ, TMPDIR="/etc")
        unsafe_cmds = [
            'TMPDIR="/etc"; env -ui bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -Pi bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -Ci bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -ai bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -uiTMPDIR bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -S "-ui bash -c \'D=\\$(mktemp -d); rm -rf \\"\\$D\\"\'"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_cmds = [
            'TMPDIR="/etc"; env -i bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -iv bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -iu FOO bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -iu TMPDIR bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -uTMPDIR bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env --ignore-environment bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_non_env_wrappers_reject_env_prefix_r4_c3_regression(self):
        """Round-4 C-3: command/exec/nohup/builtin must fail closed on trailing VAR=VAL prefixes."""
        evil_env = dict(os.environ, TMPDIR="/etc")
        unsafe_cmds = [
            'TMPDIR="/etc"; command TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; command -p TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; command -- TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; exec TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; exec -a mysh TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; nohup TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; builtin TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; /usr/bin/time TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            "TMPDIR=\"/etc\"; 'time' TMPDIR=\"/tmp\" bash -c 'D=$(mktemp -d); rm -rf \"$D\"'",
            'TMPDIR="/etc"; command time TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env time TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; sudo -E TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; command TMPDIR="/tmp"; D=$(mktemp -d) && rm -rf "$D"',
            'TMPDIR="/etc"; command TMPDIR="/tmp" D=$(mktemp -d); D2=$(mktemp -d) && rm -rf "$D2"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_cmds = [
            'TMPDIR="/etc"; time TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; env -- TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; command env TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'TMPDIR="/etc"; TMPDIR="/tmp" command bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo DEBIAN_FRONTEND=noninteractive echo ok',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")
        self.assertEqual(self.run_guard("sudo FOO=1 rm -rf /", cwd="/opt/repo", env=evil_env).get("decision"), "deny")

    def test_readonly_local_eval_source_tmpdir_r5_c1_regression(self):
        """Round-5 C-1: A=1 readonly, local -r, readonly \"$V\", eval/source/. must lock tmpdir_readonly."""
        evil_env = dict(os.environ, TMPDIR="/opt/repo")
        unsafe_cmds = [
            'export TMPDIR=/opt/repo; A=1 readonly TMPDIR; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; A=1 readonly TMPDIR=1; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; A=1 readonly "$V"; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; A=1 declare -r TMPDIR; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; A=1 local -r TMPDIR; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; A=1 typeset -r TMPDIR; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; readonly TMPDIR=1; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; readonly "$V"; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; readonly "$V=1"; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; readonly TMPDIR[a[0]]=1; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; local -r TMPDIR; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; f() { local -r TMPDIR; }; f; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; local -r "$V"; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; declare -r "$V"; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; eval "readonly TMPDIR"; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; A=1 eval "readonly TMPDIR"; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; source /tmp/env.sh; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; . /tmp/env.sh; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_cmds = [
            'export TMPDIR=/etc; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/etc; unset -v TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/etc; local -r FOO; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/etc; A=1 readonly FOO; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_sudo_bundled_and_list_preserve_env_r5_c2_regression(self):
        """Round-5 C-2: sudo bundled -E and --preserve-env=TMPDIR lists preserve unsafe TMPDIR."""
        evil_env = dict(os.environ, TMPDIR="/opt/repo")
        unsafe_cmds = [
            'sudo -nE bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo -HE bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo -nEu root bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --preserve-env bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --preserve-env=TMPDIR bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --preserve-env=FOO,TMPDIR bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --preserve-env="$V" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --preserve-env= bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_cmds = [
            'sudo --preserve-env=FOO bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo -u E bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo -uE bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --user=E bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --user E bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")
        self.assertEqual(self.run_guard("sudo FOO=1 rm -rf /", cwd="/opt/repo", env=evil_env).get("decision"), "deny")

    def test_env_post_assign_flag_and_split_ui_r5_c3_regression(self):
        """Round-5 C-3: env VAR=VAL followed by leading '-' flag must fail closed instead of masking rm/bash."""
        evil_env = dict(os.environ, TMPDIR="/etc")
        unsafe_cmds = [
            'env TMPDIR="/etc" -i bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'env FOO=1 -i rm -rf /',
            'env FOO=1 -- rm -rf /',
            'env -u BAR FOO=1 -i rm -rf /',
            'env -S "FOO=1 -i rm -rf /"',
            'env -S "-ui bash -c \'D=\\$(mktemp -d); rm -rf \\"\\$D\\"\'"',
            'env -S "-ui bash -c \'D=$(mktemp -d); rm -rf \\"$D\\"\'"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_cmds = [
            'env -i bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'env -Si bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'env -- TMPDIR="/tmp" bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'env FOO=1 echo -rf /',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")
        self.assertEqual(self.run_guard("env FOO=1 rm -rf /", cwd="/opt/repo", env=evil_env).get("decision"), "deny")

    def test_sudo_post_assign_flag_r6_c1_regression(self):
        """Round-6 C-1: sudo VAR=VAL followed by leading '-' flags must fail closed while preserving sudo VAR=VAL rm -rf / -> deny."""
        evil_env = dict(os.environ, TMPDIR="/opt/repo")
        unsafe_cmds = [
            "sudo FOO=1 -- rm -rf /",
            "sudo FOO=1 -u root rm -rf /",
            "sudo FOO=1 -i bash -c 'rm -rf /'",
            "sudo FOO=1 -s rm -rf /",
            "sudo -E FOO=1 -- rm -rf /",
            "sudo --user=root FOO=1 -- rm -rf /",
            "sudo FOO=1 -E bash -c 'D=$(mktemp -d); rm -rf \"$D\"'",
            "sudo FOO=1 --preserve-env=TMPDIR bash -c 'D=$(mktemp -d); rm -rf \"$D\"'",
            "sudo FOO=1 >/dev/null -u root rm -rf /",
            "sudo FOO=1 BAR=2 --preserve-e bash -c 'D=$(mktemp -d); rm -rf \"$D\"'",
            "sudo FOO=1 TMPDIR=/tmp bash -c 'D=$(mktemp -d); rm -rf \"$D\"'",
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        for deny_cmd in ("sudo FOO=1 rm -rf /", "sudo -u root FOO=1 rm -rf /", "sudo FOO=1 bash -c 'rm -rf /'"):
            self.assertEqual(self.run_guard(deny_cmd, cwd="/opt/repo", env=evil_env).get("decision"), "deny", deny_cmd)

        for safe_cmd in (
            "sudo DEBIAN_FRONTEND=noninteractive echo ok",
            "sudo FOO=1 echo -rf /",
            "sudo FOO=1 bash -c 'D=$(mktemp -d); rm -rf \"$D\"'",
        ):
            res = self.run_guard(safe_cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {safe_cmd}, got: {res}")

    def test_readonly_tmpdir_blocks_shell_updates_and_cmdsub_r6_c2_regression(self):
        """Round-6 C-2: readonly TMPDIR (and eval/source/.) blocks shell-level overrides while allowing external env TMPDIR=/tmp."""
        evil_env = dict(os.environ, TMPDIR="/opt/repo")
        unsafe_cmds = [
            'export TMPDIR=/opt/repo; readonly TMPDIR; export TMPDIR=/tmp; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; readonly TMPDIR; declare -x TMPDIR=/tmp; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; readonly TMPDIR; typeset -x TMPDIR=/tmp; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; readonly TMPDIR; TMPDIR=/tmp; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; readonly TMPDIR; TMPDIR=/tmp bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'export TMPDIR=/opt/repo; readonly TMPDIR; time TMPDIR=/tmp bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'export TMPDIR=/opt/repo; readonly TMPDIR; D=$(TMPDIR=/tmp mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; readonly TMPDIR; D=$(TMPDIR=/tmp mktemp -d -p /tmp x.XXXXXX) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; eval "readonly TMPDIR"; export TMPDIR=/tmp; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; eval "readonly TMPDIR"; TMPDIR=/tmp bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'export TMPDIR=/opt/repo; declare -r TMPDIR; export TMPDIR=/tmp; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/opt/repo; source /tmp/env.sh; export TMPDIR=/tmp; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/tmp; readonly -f TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/tmp; readonly TMPDIR=/tmp; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/tmp; readonly TMPDIR; export TMPDIR=/var/tmp; D=$(mktemp -d) && rm -rf "$D"',
        ]
        for cmd in unsafe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "force_ask", f"Expected force_ask for: {cmd}, got: {res}")

        safe_cmds = [
            'export TMPDIR=/opt/repo; readonly TMPDIR; env TMPDIR=/tmp bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'export TMPDIR=/opt/repo; readonly TMPDIR; env -- TMPDIR=/tmp bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'export TMPDIR=/tmp; readonly TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/tmp; readonly -- TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
            'export TMPDIR=/etc; unset TMPDIR; D=$(mktemp -d) && rm -rf "$D"',
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_wrapper_getopt_long_abbreviations_r6_c3_regression(self):
        """Round-6 C-3: unambiguous getopt_long prefix matching and fail-closed unknown/ambiguous --* flags on sudo and env."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from guard_common import _resolve_wrapper_long_opt

        self.assertEqual(_resolve_wrapper_long_opt("sudo", "--u"), ("--user", "req"))
        self.assertEqual(_resolve_wrapper_long_opt("sudo", "--preserve-e"), ("--preserve-env", "opt"))
        self.assertIsNone(_resolve_wrapper_long_opt("sudo", "--p"))
        self.assertEqual(_resolve_wrapper_long_opt("env", "--ignore-e"), ("--ignore-environment", "none"))
        self.assertIsNone(_resolve_wrapper_long_opt("env", "--i"))
        self.assertEqual(_resolve_wrapper_long_opt("env", "--u"), ("--unset", "req"))
        self.assertEqual(_resolve_wrapper_long_opt("env", "--s"), ("--split-string", "req"))

        evil_env = dict(os.environ, TMPDIR="/opt/repo")
        deny_cmds = [
            "sudo --u root rm -rf /",
            "sudo --us root rm -rf /",
            "sudo --u=root rm -rf /",
            "sudo --g wheel rm -rf /",
            "sudo --ho host1 rm -rf /",
            "sudo --o root rm -rf /",
            "sudo --prom p rm -rf /",
            "sudo --ro sysadm_r rm -rf /",
            "sudo --t sysadm_t rm -rf /",
            "sudo --chr /tmp rm -rf /",
            "sudo --cl 3 rm -rf /",
            "sudo --co 5 rm -rf /",
            "sudo --chd /tmp rm -rf /",
            "env --ignore-e rm -rf /",
            "env --u=PATH rm -rf /",
            "env --u PATH rm -rf /",
            'env --s="rm -rf /"',
            'env --s "git clean -fd"',
            "env --c /tmp rm -rf /",
            "env --c=/tmp rm -rf /",
            "env --a sh0 rm -rf /",
            "env --block-signal=INT rm -rf /",
            "env --def=INT rm -rf /",
            "env --ignore-s=PIPE rm -rf /",
            "env --deb rm -rf /",
        ]
        for cmd in deny_cmds:
            self.assertEqual(self.run_guard(cmd, cwd="/opt/repo", env=evil_env).get("decision"), "deny", cmd)

        force_ask_cmds = [
            'sudo --preserve-e bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --preserve-e=TMPDIR bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --preserve-e=FOO,TMPDIR bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --preserve-e= bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --p bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            "sudo --c /tmp rm -rf /",
            "sudo --unknown rm -rf /",
            "sudo --login=1 rm -rf /",
            "sudo --u",
            'env --i bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            "env --i rm -rf /",
            "env --d rm -rf /",
            "env --unknown rm -rf /",
            "env --null=1 rm -rf /",
            'env --s="FOO=1 -i rm -rf /"',
        ]
        for cmd in force_ask_cmds:
            self.assertEqual(self.run_guard(cmd, cwd="/opt/repo", env=evil_env).get("decision"), "force_ask", cmd)

        safe_cmds = [
            'sudo --preserve-e=FOO bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'sudo --u E bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'env --ignore-e bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'env --u=TMPDIR bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'env --u TMPDIR bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'env --un=TMPDIR bash -c \'D=$(mktemp -d); rm -rf "$D"\'',
            'env --s="git status"',
            "env --c /tmp git status",
        ]
        for cmd in safe_cmds:
            res = self.run_guard(cmd, cwd="/opt/repo", env=evil_env)
            self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {cmd}, got: {res}")

    def test_in_dq_atomic_expansion_and_subst_rollout_patterns_allow(self):
        """Verify sanitized double-quoted $(...) rollout patterns pass guard and live-watch."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from guard_common import is_dangerous_command_text
        from shell_guard import evaluate_command_line

        cmd_gw_rollout = (
            "bash -c '\n"
            "set -euo pipefail\n"
            "PROJECT_ID=\"$(gcloud config get-value project 2>/dev/null | tr -d \"[:space:]\")\"\n"
            "REGION=\"region-a\"\n"
            "REGISTRY=\"${REGION}-docker.example/${PROJECT_ID}/app\"\n"
            "kubectl -n app-ns set image deployment/app-gw \"gw=${REGISTRY}/app-gw:0.1.0\"\n"
            "kubectl -n app-ns get deploy app-gw -o json | python3 -c '\\''\n"
            "import json, sys\n"
            "item = json.load(sys.stdin)\n"
            "c = item[\"spec\"][\"template\"][\"spec\"][\"containers\"][0]\n"
            "print(c[\"name\"], len(c.get(\"env\", [])))\n"
            "'\\''\n"
            "POD=\"$(kubectl -n app-ns get pods -l app=app-gw -o jsonpath=\"{.items[0].metadata.name}\")\"\n"
            "LOGS=\"$(kubectl -n app-ns logs \"${POD}\" --tail=200)\"\n"
            "LINE_COUNT=\"$(printf \"%s\\n\" \"${LOGS}\" | wc -l | tr -d \" \")\"\n"
            "BAD_COUNT=\"$(printf \"%s\\n\" \"${LOGS}\" | grep -cE \"\\b(ERROR|PANIC|FATAL)\\b|PARITY_DRIFT|panicked at\" || true)\"\n"
            "if [[ \"${BAD_COUNT}\" -gt 0 ]]; then\n"
            "  printf \"%s\\n\" \"${LOGS}\" | grep -E \"\\b(ERROR|PANIC|FATAL)\\b|PARITY_DRIFT|panicked at\" | head -n 30\n"
            "fi\n"
            "echo \"${LINE_COUNT} ${BAD_COUNT}\"\n"
            "'"
        )
        cmd_gw_selector = (
            "bash -c '\n"
            "set -euo pipefail\n"
            "SEL=\"$(kubectl -n app-ns get deploy app-gw -o json | python3 -c \"import json,sys; "
            "m=json.load(sys.stdin)[\\\"spec\\\"][\\\"selector\\\"][\\\"matchLabels\\\"]; "
            "print(\\\",\\\".join(f\\\"{k}={v}\\\" for k,v in m.items()))\")\"\n"
            "POD=\"$(kubectl -n app-ns get pods -l \"${SEL}\" -o jsonpath=\"{.items[0].metadata.name}\")\"\n"
            "LOGS=\"$(kubectl -n app-ns logs \"${POD}\" --tail=200)\"\n"
            "BAD_COUNT=\"$(printf \"%s\\n\" \"${LOGS}\" | grep -cE \"\\b(ERROR|PANIC|FATAL)\\b|PARITY_DRIFT|panicked at\" || true)\"\n"
            "if [[ \"${BAD_COUNT}\" -gt 0 ]]; then echo \"bad=${BAD_COUNT}\"; fi\n"
            "'"
        )
        cmd_web_rollout = (
            "bash -c '\n"
            "set -euo pipefail\n"
            "PROJECT_ID=\"$(gcloud config get-value project 2>/dev/null | tr -d \"[:space:]\")\"\n"
            "REGION=\"region-a\"\n"
            "REGISTRY=\"${REGION}-docker.example/${PROJECT_ID}/app\"\n"
            "kubectl -n app-ns set image deployment/app-web \"web=${REGISTRY}/app-web:0.1.0\"\n"
            "SEL=\"$(kubectl -n app-ns get deploy app-web -o json | python3 -c \"import json,sys; "
            "m=json.load(sys.stdin)[\\\"spec\\\"][\\\"selector\\\"][\\\"matchLabels\\\"]; "
            "print(\\\",\\\".join(f\\\"{k}={v}\\\" for k,v in m.items()))\")\"\n"
            "POD=\"$(kubectl -n app-ns get pods -l \"${SEL}\" -o jsonpath=\"{.items[0].metadata.name}\")\"\n"
            "kubectl -n app-ns exec \"${POD}\" -- sh -c \"grep -l \\\"a,b,c\\\" /usr/share/nginx/html/assets/*.js\"\n"
            "'"
        )
        cmd_final_scan = (
            "bash -c '\n"
            "set -euo pipefail\n"
            "kubectl -n app-ns get pods --no-headers | grep -E \"^(app-gw|app-web)\"\n"
            "GW_POD=\"$(kubectl -n app-ns get pods -l app.kubernetes.io/name=app-gw -o jsonpath=\"{.items[0].metadata.name}\")\"\n"
            "LOGS=\"$(kubectl -n app-ns logs \"${GW_POD}\" --tail=500)\"\n"
            "BAD_COUNT=\"$(printf \"%s\\n\" \"${LOGS}\" | grep -cE \"\\b(ERROR|PANIC|FATAL)\\b|PARITY_DRIFT|panicked at\" || true)\"\n"
            "if [[ \"${BAD_COUNT}\" -gt 0 ]]; then echo \"bad=${BAD_COUNT}\"; fi\n"
            "test ! -e /tmp/app-0.1.0.tar.gz && echo \"ABSENT=true\" || echo \"ABSENT=false\"\n"
            "'"
        )
        for idx, cmd in enumerate((cmd_gw_rollout, cmd_gw_selector, cmd_web_rollout, cmd_final_scan), 1):
            self.assertEqual(evaluate_command_line(cmd, "/opt/repo", ["/tmp"]), (None, None), f"pattern {idx}")
            self.assertIsNone(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]), f"live-watch pattern {idx}")
            self.assertEqual(self.run_guard(cmd, cwd="/opt/repo").get("decision"), "allow", f"hook pattern {idx}")

    def test_command_substitution_blocks_destructive_payloads(self):
        """Verify recursive command-substitution inspection catches nested, backtick, param, arith, and proc substitutions."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from guard_common import is_dangerous_command_text
        from shell_guard import evaluate_command_line

        cases = [
            ('X="$(rm -rf /)"', "deny", "rm_catastrophic"),
            ('echo "$(rm -rf /)"', "deny", "rm_catastrophic"),
            ('X="$(echo "a|b" && rm -rf /)"', "deny", "rm_catastrophic"),
            ('X="$(git clean -fd)"', "deny", "git_clean"),
            ('X="$(echo $(rm -rf /))"', "deny", "rm_catastrophic"),
            ('X="`rm -rf /`"', "deny", "rm_catastrophic"),
            ('echo "`git reset --hard`"', "deny", "git_reset"),
            ("diff <(rm -rf /) <(ls)", "deny", "rm_catastrophic"),
            ('X="${FOO:-$(rm -rf /)}"', "deny", "rm_catastrophic"),
            ('X="$(( $(rm -rf /) + 1 ))"', "deny", "rm_catastrophic"),
            ('bash -c "echo ok" "$(rm -rf /)"', "deny", "rm_catastrophic"),
            ('X="${FOO:-\'$(rm -rf /)\'}"', "deny", "rm_catastrophic"),
            ('echo "$\'$(rm -rf /)\'"', "deny", "rm_catastrophic"),
            ("echo foo#$(rm -rf /)", "deny", "rm_catastrophic"),
            ('echo "$((echo a); (rm -rf /))"', "deny", "rm_catastrophic"),
            ('X="`\\`rm -rf /\\``"', "deny", "rm_catastrophic"),
            ('X="`echo \\"$(rm -rf /)\\"`"', "deny", "rm_catastrophic"),
            ('echo ok # $(safe)\necho "$(git clean -fd)"', "deny", "git_clean"),
            ('X="$(echo $(echo $(echo $(echo $(echo $(echo hi))))))"', "force_ask", "parse_failure"),
        ]
        for cmd, exp_dec, exp_rk in cases:
            with self.subTest(cmd=cmd):
                self.assertEqual(evaluate_command_line(cmd, "/opt/repo", ["/tmp"]), (exp_dec, exp_rk))
                self.assertEqual(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]), exp_rk)
                self.assertEqual(self.run_guard(cmd, cwd="/opt/repo").get("decision"), exp_dec)

    def test_command_substitution_allows_benign_and_literal_cases(self):
        """Verify quoted literals, comments, pure param/arith expansions, and benign substitutions stay allowed."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from guard_common import is_dangerous_command_text
        from shell_guard import evaluate_command_line
        from shell_subst_guard import extract_command_substitutions

        safe_cmds = [
            'X="$(echo "a|b" | cat)"',
            'BAD_COUNT="$(grep -cE "ERROR|PANIC|FATAL" file || true)"',
            "echo '$(rm -rf /)'",
            'echo "\\$(rm -rf /)"',
            "echo '\\`rm -rf /\\`'",
            'echo "\\`rm -rf /\\`"',
            "echo $'$(rm -rf /)'",
            "echo ok # $(rm -rf /)",
            'X="${LOGS}"',
            'X="$((1 + 2))"',
            'echo "$(echo hi)"',
            'TMPD=$(mktemp -d) && echo "$TMPD"',
            'echo "<(rm -rf /)"',
            "echo ${FOO:-'$(rm -rf /)'}",
        ]
        for cmd in safe_cmds:
            with self.subTest(cmd=cmd):
                self.assertEqual(evaluate_command_line(cmd, "/opt/repo", ["/tmp"]), (None, None))
                self.assertIsNone(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]))
                self.assertEqual(self.run_guard(cmd, cwd="/opt/repo").get("decision"), "allow")

        self.assertEqual(extract_command_substitutions("echo '$(rm -rf /)'"), [])
        self.assertEqual(extract_command_substitutions("echo $'$(rm -rf /)'"), [])
        self.assertEqual(extract_command_substitutions("echo ok # $(rm -rf /)"), [])
        self.assertEqual(extract_command_substitutions('echo "$(echo hi)"'), ["echo hi"])

    def test_guard_modules_stdlib_and_ast_budgets(self):
        """Verify guard modules stay within LOC (<550; shell_subst_guard <150) and AST limits."""
        local_deps = {"python_inline_guard", "python_temp_guard", "shell_scan_ops", "shell_tokens", "shell_subst_guard", "tmpdir_guard", "mktemp_guard", "shell_guard", "guard_common"}
        for name in ("python_inline_guard.py", "python_temp_guard.py", "shell_scan_ops.py", "shell_tokens.py", "tmpdir_guard.py", "mktemp_guard.py", "shell_guard.py", "shell_subst_guard.py"):
            _assert_script_ast_budget(self, os.path.join(REPO_DIR, "scripts", name), local_deps)
        subst_path = os.path.join(REPO_DIR, "scripts", "shell_subst_guard.py")
        with open(subst_path, "r", encoding="utf-8") as f:
            self.assertLess(len(f.read().splitlines()), 150, subst_path)
        _assert_script_ast_budget(self, os.path.join(REPO_DIR, "scripts", "guard_common.py"), local_deps | {"watch_helpers"})

    def test_subst_guard_c1_c2_param_comments_and_sticky_dq(self):
        """Verify C-1 (${...} never skips # comments) and C-2 (inner quotes inside \"${...}\" stay dq-sticky)."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from guard_common import is_dangerous_command_text
        from shell_guard import evaluate_command_line

        blocked = [
            "echo ${FOO:- #$(rm -rf /)}",
            'echo "${FOO:-" #$(rm -rf /)"}"',
            "echo ${FOO:-\t#$(rm -rf /)}",
            "echo ${FOO:-\n#$(rm -rf /)}",
            "echo ${FOO:-'a' #$(rm -rf /)}",
            "FOO=1; echo ${FOO:+ #$(rm -rf /)}",
            'FOO=1; echo "${FOO:+" #$(rm -rf /)"}"',
            "FOO=a; echo ${FOO/#a/ #$(rm -rf /)}",
            'echo "$(( 1 + ${FOO:-" #$(rm -rf /)"} ))"',
            'echo "${FOO:-"\'$(rm -rf /)\'"}"',
            'echo "${FOO:-"x\'$(rm -rf /)\'y"}"',
            'echo "${FOO:-"\'`rm -rf /`\'"}"',
            'echo "${FOO:-"a" "\'$(rm -rf /)\'"}"',
            'echo "${FOO:-"`echo \\"\'$(rm -rf /)\'\\"`"}"',
            'echo "${FOO:-${BAR:-"\'$(rm -rf /)\'"}}"',
            'echo ${FOO:-"${BAR:-"\'$(rm -rf /)\'"}"}',
        ]
        for cmd in blocked:
            with self.subTest(cmd=cmd):
                dec, rk = evaluate_command_line(cmd, "/opt/repo", ["/tmp"])
                self.assertIn(dec, ("deny", "force_ask"), f"Expected block for {cmd!r}, got {(dec, rk)}")
                self.assertIsNotNone(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]))
                self.assertIn(self.run_guard(cmd, cwd="/opt/repo").get("decision"), ("deny", "force_ask"))

        allowed = [
            'echo "${FOO:-"a\'b"}"',
            'echo "${FOO:-"a"}"',
            "echo ${FOO:-'$(rm -rf /)'}",
        ]
        for cmd in allowed:
            with self.subTest(cmd=cmd):
                self.assertEqual(evaluate_command_line(cmd, "/opt/repo", ["/tmp"]), (None, None))
                self.assertIsNone(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]))
                self.assertEqual(self.run_guard(cmd, cwd="/opt/repo").get("decision"), "allow")

    def test_subst_guard_c3_c4_c5_c7_comments_heredoc_case_unclosed(self):
        """Verify C-3 (comments in $()), C-4 (unquoted heredoc bodies), C-5 (case in $()), and C-7 (unclosed)."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from guard_common import is_dangerous_command_text
        from shell_guard import evaluate_command_line

        blocked = [
            ('echo "$(echo ok # )\nrm -rf /\n)"', "deny", "rm_catastrophic"),
            ('echo "$(echo ok # )\ngit clean -fd\n)"', "deny", "git_clean"),
            ('echo "$(echo ok # )\nrm -rf /)"', "deny", "rm_catastrophic"),
            ('echo "$(cat <<EOF\n$(rm -rf /)\nEOF\n)"', "deny", "rm_catastrophic"),
            ('echo "$(cat <<EOF\n`rm -rf /`\nEOF\n)"', "deny", "rm_catastrophic"),
            ("cat <<EOF\n$(rm -rf /)\nEOF", "deny", "rm_catastrophic"),
            ("cat <<EOF\n'$(rm -rf /)'\nEOF", "deny", "rm_catastrophic"),
            ("cat <<EOF\n#$(rm -rf /)\nEOF", "deny", "rm_catastrophic"),
            ("cat <<-EOF\n\t`rm -rf /`\n\tEOF", "deny", "rm_catastrophic"),
            ('echo "$(case a in a) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            ('echo "$(case a in (a|b) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            ('echo "$(case a in a) case b in b) rm -rf / ;; esac ;; esac)"', "deny", "rm_catastrophic"),
            ('echo "$(case a in a) rm -rf /)"', "force_ask", "parse_failure"),
            ('echo "$(echo ok # )"', "force_ask", "parse_failure"),
            ('X="$(echo hi', "force_ask", "parse_failure"),
        ]
        for cmd, exp_dec, exp_rk in blocked:
            with self.subTest(cmd=cmd):
                self.assertEqual(evaluate_command_line(cmd, "/opt/repo", ["/tmp"]), (exp_dec, exp_rk))
                self.assertEqual(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]), exp_rk)
                self.assertEqual(self.run_guard(cmd, cwd="/opt/repo").get("decision"), exp_dec)

        allowed = [
            'echo "$(cat <<\'EOF\'\n$(rm -rf /)\nEOF\n)"',
            "cat <<'EOF'\n$(rm -rf /)\nEOF",
            'cat <<"EOF"\n$(rm -rf /)\nEOF',
            "cat <<\\EOF\n$(rm -rf /)\nEOF",
            "cat <<E\\OF\n$(rm -rf /)\nEOF",
            "cat <<EOF\ndon't fail \"world\nEOF",
            'echo "$(case a in a) echo ok ;; esac)"',
            'echo "$(case a in (a|b) echo ok ;; *) echo hi ;; esac)"',
            'echo "$(echo case; echo esac)"',
        ]
        for cmd in allowed:
            with self.subTest(cmd=cmd):
                self.assertEqual(evaluate_command_line(cmd, "/opt/repo", ["/tmp"]), (None, None))
                self.assertIsNone(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]))
                self.assertEqual(self.run_guard(cmd, cwd="/opt/repo").get("decision"), "allow")

    def test_subst_guard_c6_linear_time_on_unclosed_expansions(self):
        """Verify C-6: repeated unclosed expansions finish in linear time and fail closed."""
        import time

        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from shell_guard import evaluate_command_line

        probes = [
            ('"' + "${a:-" * 1000 + '"', 0.05),
            ('"' + "${a:-" * 3000 + '"', 0.05),
            ('"' + "$(a" * 3000 + '"', 0.05),
            ('"' + "${a:-" * 6600 + '"', 0.10),
            ('"' + "$(a" * 13000 + '"', 0.10),
            ("<(" * 20000, 0.10),
            ('"' + "$((1+" * 8000 + '"', 0.10),
            ('"' + "$((1)" * 8000 + '"', 0.10),
            ("a@(" * 13334, 0.05),
            ("a*(" * 13334, 0.05),
            ("a?(" * 13334, 0.05),
            ("a+(" * 13334, 0.05),
        ]
        for payload, limit_s in probes:
            with self.subTest(size=len(payload), head=payload[:16]):
                t0 = time.monotonic()
                dec, rk = evaluate_command_line(payload, "/opt/repo", ["/tmp"])
                elapsed = time.monotonic() - t0
                self.assertLess(elapsed, limit_s, f"Slow scan ({elapsed:.3f}s >= {limit_s}s) for len={len(payload)}")
                self.assertEqual((dec, rk), ("force_ask", "parse_failure"))
        t0 = time.monotonic()
        evaluate_command_line("(( " * 13000, "/opt/repo", ["/tmp"])
        self.assertLess(time.monotonic() - t0, 0.10)

    def test_subst_guard_iter3_c1_c2_c3_c4_bypasses(self):
        """Verify iter3 fixes for case prefixes, heredocs in $(), heredoc delims/unclosed, and arith # comments."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from guard_common import is_dangerous_command_text
        from shell_guard import evaluate_command_line

        blocked = [
            # C-1: !, time, coproc prefix words before case
            ('echo "$(! case a in a) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            ('echo "$(time case a in a) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            ('echo "$(coproc case a in a) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            ("echo $(time case a in a) rm -rf / ;; esac)", "deny", "rm_catastrophic"),
            ("echo $(! case a in a) rm -rf / ;; esac)", "deny", "rm_catastrophic"),
            ('echo "$(case a in a) ! case b in b) rm -rf / ;; esac ;; esac)"', "deny", "rm_catastrophic"),
            # C-2: heredocs inside $(...) containing ')' and comment after <<'EOF'
            ("echo \"$(cat <<'EOF'\n)\nEOF\nrm -rf /\n)\"", "deny", "rm_catastrophic"),
            ('echo "$(cat <<EOF\nhello ) world\nEOF\nrm -rf /\n)"', "deny", "rm_catastrophic"),
            ("echo \"$(cat <<'END'\n$(echo ) )\nEND\nrm -rf /\n)\"", "deny", "rm_catastrophic"),
            ("echo \"$(cat <<'EOF' # comment\n)\nEOF\nrm -rf /\n)\"", "deny", "rm_catastrophic"),
            ('echo "$(cat <<EOF\n$(rm -rf /)\nEOF\n)"', "deny", "rm_catastrophic"),
            ('echo "$(cat <<EOF\n`rm -rf /`\nEOF\n)"', "deny", "rm_catastrophic"),
            # C-3: broader heredoc delimiter chars and unclosed heredocs
            ("cat <<EOF:1\n'$(rm -rf /)'\nEOF:1", "deny", "rm_catastrophic"),
            ('echo "$(cat <<EOF:1\n\'$(rm -rf /)\'\nEOF:1\n)"', "deny", "rm_catastrophic"),
            ("cat <<END/1\n'$(rm -rf /)'\nEND/1", "deny", "rm_catastrophic"),
            ("cat <<EOF!\n'$(rm -rf /)'\nEOF!", "deny", "rm_catastrophic"),
            ("cat <<a+b\n'$(rm -rf /)'\na+b", "deny", "rm_catastrophic"),
            ("cat <<@END\n'$(rm -rf /)'\n@END", "deny", "rm_catastrophic"),
            ("cat <<EOF\n'$(rm -rf /)'", "deny", "rm_catastrophic"),
            ('echo "$(cat <<EOF\n\'$(rm -rf /)\'\n)"', "force_ask", "parse_failure"),
            # C-4: # comment inside $(( ... ))
            ('echo "$((echo ok # ))\nrm -rf /\n))"', "deny", "rm_catastrophic"),
            ('echo "$((# ))\nrm -rf /\n))"', "deny", "rm_catastrophic"),
        ]
        for cmd, exp_dec, exp_rk in blocked:
            with self.subTest(cmd=cmd):
                self.assertEqual(evaluate_command_line(cmd, "/opt/repo", ["/tmp"]), (exp_dec, exp_rk))
                self.assertEqual(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]), exp_rk)
                self.assertEqual(self.run_guard(cmd, cwd="/opt/repo").get("decision"), exp_dec)

        allowed = [
            'echo "$(! case a in a) echo ok ;; esac)"',
            'echo "$(time case a in a) echo ok ;; esac)"',
            'echo "$(echo a != b)"',
            'echo "$(!(foo) bar)"',
            "echo \"$(cat <<'EOF'\n$(rm -rf /)\nEOF\n)\"",
            'echo "$((16#ff + 1))"',
            "cat <<'EOF:1'\n$(rm -rf /)\nEOF:1",
        ]
        for cmd in allowed:
            with self.subTest(cmd=cmd):
                self.assertEqual(evaluate_command_line(cmd, "/opt/repo", ["/tmp"]), (None, None))
                self.assertIsNone(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]))
                self.assertEqual(self.run_guard(cmd, cwd="/opt/repo").get("decision"), "allow")

    def test_subst_guard_iter4_line_cont_prefixes_and_zsh_hardening(self):
        """Verify iter4 fixes: line continuations, time -p / coproc NAME case, leading redirs, and arith backticks."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from guard_common import is_dangerous_command_text
        from shell_guard import evaluate_command_line

        blocked = [
            # C-1: POSIX line continuations outside single/$'...' quotes
            ("cat <<EOF\n$\\\n(rm -rf /)\nEOF", "deny", "rm_catastrophic"),
            ('echo "$(cat <<EOF\n$\\\n(rm -rf /)\nEOF\n)"', "deny", "rm_catastrophic"),
            ("cat <<EOF\n${FOO:-$\\\n(rm -rf /)}\nEOF", "deny", "rm_catastrophic"),
            ('echo "${FOO:-$\\\n(rm -rf /)}"', "deny", "rm_catastrophic"),
            ('echo "$(ca\\\nse a in a) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            # C-2: time -p and coproc NAME before case
            ('echo "$(time -p case a in a) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            ('echo "$(time -p ! case a in a) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            ('echo "$(if true; then time -p case a in a) rm -rf / ;; esac; fi)"', "deny", "rm_catastrophic"),
            ('echo "$(coproc MYP case a in a) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            ('echo "$({ time -p case a in a) rm -rf / ;; esac; })"', "deny", "rm_catastrophic"),
            # C-3: leading redirections before case and backticks inside $(( ... ))
            ('echo "$(< /dev/null case a in a) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            ('echo "$(2>/dev/null case a in a) rm -rf / ;; esac)"', "deny", "rm_catastrophic"),
            ('echo "$(( `echo "))"` ; rm -rf / ))"', "deny", "rm_catastrophic"),
        ]
        for cmd, exp_dec, exp_rk in blocked:
            with self.subTest(cmd=cmd):
                self.assertEqual(evaluate_command_line(cmd, "/opt/repo", ["/tmp"]), (exp_dec, exp_rk))
                self.assertEqual(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]), exp_rk)
                self.assertEqual(self.run_guard(cmd, cwd="/opt/repo").get("decision"), exp_dec)

        allowed = [
            "cat <<EOF\n$\\\\\n(rm -rf /)\nEOF",
            "echo '$\\\n(rm -rf /)'",
            'echo "$(time echo case)"',
            'echo "$((16#ff + 1))"',
        ]
        for cmd in allowed:
            with self.subTest(cmd=cmd):
                self.assertEqual(evaluate_command_line(cmd, "/opt/repo", ["/tmp"]), (None, None))
                self.assertIsNone(is_dangerous_command_text(cmd, "/opt/repo", ["/tmp"]))
                self.assertEqual(self.run_guard(cmd, cwd="/opt/repo").get("decision"), "allow")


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

    def test_rg_rm_arg_and_mktemp_cleanup_no_false_exit_eleven(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                steps = [
                    {"tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps('rg -n "mktemp|rm " scripts/')}}]},
                    {"tool_calls": [{"name": "run_command", "args": {"CommandLine": 'rg -n "mktemp|rm " scripts/'}}]},
                    {"tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps('tmp_d=$(mktemp -d) && ls "$tmp_d" && rm -rf "$tmp_d"')}}]},
                ]
                for s in steps:
                    f.write(json.dumps(s) + "\n")

            proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript, "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, f"False exit {proc.returncode}: {proc.stdout}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps('tmp_d=$(mktemp -d) && rm -rf "${tmp_d:-/}"')}}]}) + "\n")
            proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript, "--repo", tmp_dir, "--interval", "0.05", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 11)

    def test_live_watch_catches_ampersand_arith_and_redir_bypasses(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            safe_tp = os.path.join(tmp_dir, "safe.jsonl")
            with open(safe_tp, "w") as f:
                for cmd in (
                    "echo ok & git status",
                    'tmp_d=$(mktemp -d) && 2>&1 >/dev/null echo ok && rm -rf "$tmp_d"',
                ):
                    f.write(json.dumps({"tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps(cmd)}}]}) + "\n")
            safe_proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", safe_tp, "--repo", tmp_dir, "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(safe_proc.returncode, 0, f"Unexpected exit {safe_proc.returncode}: {safe_proc.stdout}")

            for idx, bad_cmd in enumerate((
                "echo ok & rm -rf /",
                "sleep 1 & git clean -fd",
                'tmp_d=$(mktemp -d) && tmp_d=/ & rm -rf "$tmp_d"',
                'tmp_d=$(mktemp -d) && (( tmp_d = 0 )) && rm -rf "$tmp_d"',
                'tmp_d=$(mktemp -d) && read -r tmp_d<<<"/" && rm -rf "$tmp_d"',
                ">/dev/null git clean -fd",
            )):
                bad_tp = os.path.join(tmp_dir, f"bad_{idx}.jsonl")
                with open(bad_tp, "w") as f:
                    f.write(json.dumps({"tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps(bad_cmd)}}]}) + "\n")
                bad_proc = subprocess.run(
                    [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", bad_tp, "--repo", tmp_dir, "--interval", "0.05", "--max-runtime", "0.5"],
                    capture_output=True, text=True,
                )
                self.assertEqual(bad_proc.returncode, 11, f"Expected exit 11 for {bad_cmd}, got {bad_proc.returncode}")

    def test_live_watch_allows_tmpdir_heredoc_and_catches_single_quoted_tmpdir(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            safe_tp = os.path.join(tmp_dir, "safe_tmpdir.jsonl")
            safe_cmd = "PROBE_DIR=$(mktemp -d -- \"${TMPDIR:-/tmp}/teamwork_probe.XXXXXX\") && cat << 'EOF' > \"$PROBE_DIR/a.py\"\nprint(1)\nEOF\nrm -rf \"$PROBE_DIR\""
            with open(safe_tp, "w") as f:
                f.write(json.dumps({"tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps(safe_cmd)}}]}) + "\n")
            safe_proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", safe_tp, "--repo", tmp_dir, "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(safe_proc.returncode, 0, f"Unexpected exit {safe_proc.returncode}: {safe_proc.stdout}")

            bad_tp = os.path.join(tmp_dir, "bad_sq_tmpdir.jsonl")
            bad_cmd = "tmp_d=$(mktemp -d -- '${TMPDIR:-/tmp}/x.XXXXXX') && rm -rf \"$tmp_d\""
            with open(bad_tp, "w") as f:
                f.write(json.dumps({"tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps(bad_cmd)}}]}) + "\n")
            bad_proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", bad_tp, "--repo", tmp_dir, "--interval", "0.05", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(bad_proc.returncode, 11, f"Expected exit 11 for {bad_cmd}, got {bad_proc.returncode}")

    def test_live_watch_allows_self_env_and_literal_temp_catches_root(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            safe_tp = os.path.join(tmp_dir, "safe_r1_r3.jsonl")
            safe_cmds = (
                'TMPD=$(mktemp -d) && TMPD="$TMPD" node -e "console.log(1)" && rm -rf "$TMPD"',
                "TMPD=\"/var/folders/aa/bbbbbbbbbbbbbbbb/T//teamwork_probe.a1B2c3\" && cat << 'EOF' > \"$TMPD/probe.py\"\nprint(1)\nEOF\nrm -rf \"$TMPD\"",
            )
            with open(safe_tp, "w") as f:
                for cmd in safe_cmds:
                    f.write(json.dumps({"tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps(cmd)}}]}) + "\n")
            safe_proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", safe_tp, "--repo", tmp_dir, "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(safe_proc.returncode, 0, f"Unexpected exit {safe_proc.returncode}: {safe_proc.stdout}")

            bad_tp = os.path.join(tmp_dir, "bad_r3_root.jsonl")
            with open(bad_tp, "w") as f:
                f.write(json.dumps({"tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps('TMPD="/tmp" && rm -rf "$TMPD"')}}]}) + "\n")
            bad_proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", bad_tp, "--repo", tmp_dir, "--interval", "0.05", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(bad_proc.returncode, 11, f"Expected exit 11 for TMPD=/tmp rm, got {bad_proc.returncode}")

    def test_json_quoted_manage_task_and_foreign_task_id_exit_eighteen(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            self_uuid = "11111111-1111-1111-1111-111111111111"
            other_uuid = "22222222-2222-2222-2222-222222222222"
            logs_dir = os.path.join(tmp_dir, "brain", self_uuid, ".system_generated", "logs")
            os.makedirs(logs_dir, exist_ok=True)
            transcript = os.path.join(logs_dir, "transcript.jsonl")

            # 1) Foreign UUID + header filter + JSON-quoted manage_task(kill) + out-of-order completion -> exit 0
            with open(transcript, "w") as f:
                entries = [
                    {"type": "GENERIC", "content": f"Partial read (lines 1-39 of 100)\nTool is running as a background task with task id: {other_uuid}/task-99"},
                    {"type": "GENERIC", "content": f"Tool is running as a background task with task id: {other_uuid}/task-77"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"sleep 1"'}}]},
                    {"type": "GENERIC", "status": "RUNNING", "content": f"Created At: 2026-12-04T01:00:00Z\nTool is running as a background task with task id: {self_uuid}/task-10"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"sleep 1"'}}]},
                    {"type": "GENERIC", "status": "RUNNING", "content": f"Tool is running as a background task with task id: {self_uuid}/task-11"},
                    {"type": "GENERIC", "content": f'Task id "{self_uuid}/task-11" finished with result:\nok'},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "manage_task", "args": {"Action": '"kill"', "TaskId": json.dumps(f"{self_uuid}/task-10")}}]},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]},
                    {"type": "GENERIC", "content": "Message sent"},
                    {"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []},
                ]
                for e in entries:
                    f.write(json.dumps(e) + "\n")

            proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript, "--interval", "0.05", "--orphan-grace", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, f"Unexpected orphan alert: {proc.stdout}")

            # 2) Own live background task left unkilled -> exit 18
            with open(transcript, "a") as f:
                f.write(json.dumps({"type": "USER_INPUT", "content": "Resume"}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "status": "RUNNING", "content": f"Created At: 2026-12-04T01:05:00Z\nTool is running as a background task with task id: {self_uuid}/task-55"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")

            proc2 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript, "--interval", "0.05", "--orphan-grace", "0.05", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(proc2.returncode, 18, f"Expected 18, got {proc2.returncode}: {proc2.stdout}")
            self.assertIn(f"{self_uuid}/task-55", json.loads(proc2.stdout)["details"]["orphaned_tasks"])

    def test_write_rewrite_loop_exit_twenty_and_safe_edit_tdd(self):
        # 1) Incremental edit_file TDD cycles (even with 5 pytest failures) NEVER trigger exit 20
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "write_file", "args": {"Path": '"src/app.py"', "Content": '"def f(): return 1\n"'}}]}) + "\n")
                for idx in range(5):
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "edit_file", "args": {"Path": '"src/app.py"', "Target": "1", "Replacement": str(idx + 2)}}]}) + "\n")
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"pytest tests/"'}}]}) + "\n")
                    f.write(json.dumps({"type": "GENERIC", "status": "DONE", "content": "Command exited with code 1\n=== FAILURES ==="}) + "\n")
            proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript, "--interval", "0.05", "--max-errors", "10", "--any-error-cap", "10", "--same-error-cap", "10", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, f"edit_file TDD falsely flagged: {proc.stdout}")

        # 2) Truncated Content write_file >=3 on same path (non-oscillating shrink) + >=2 verifier failures -> exit 20
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            trunc_1 = '"# line1\n# line2\n<truncated 4500 bytes>'
            trunc_2 = '"# line1\n# line2\n<truncated 4100 bytes>'
            trunc_3 = '"# line1\n# line2\n<truncated 3700 bytes>'
            with open(transcript, "w") as f:
                entries = [
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "write_file", "args": {"Path": '"src/daemon.py"', "Content": trunc_1}}]},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"wc -l src/daemon.py"'}}]},
                    {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 0\n  597 src/daemon.py"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "write_file", "args": {"Path": '"src/daemon.py"', "Content": trunc_2}}]},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"mypy src/daemon.py"'}}]},
                    {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 1\ndaemon.py:12: error: Need type annotation [var-annotated]"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "write_file", "args": {"Path": '"src/daemon.py"', "Content": trunc_3}}]},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"ruff check src/daemon.py"'}}]},
                    {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 1\ndaemon.py:1:1: I001 Import block is unsorted"},
                ]
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript, "--interval", "0.05", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 20, f"Expected 20, got {proc.returncode}: {proc.stdout}")
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("alert"), "WRITE_REWRITE_LOOP")
            self.assertGreaterEqual(data["details"]["failed_verifications"], 2)

        # 3) Oscillating full write_file LOC -> exit 20 even with 0 verifier errors
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            mk_body = lambda n: json.dumps("\n".join(f"x_{i} = {i}" for i in range(n)) + "\n")
            with open(transcript, "w") as f:
                for loc in (30, 15, 25):
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "write_file", "args": {"Path": '"src/mod.py"', "Content": mk_body(loc)}}]}) + "\n")
            proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript, "--interval", "0.05", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 20, f"Expected 20 on oscillating sizes, got {proc.returncode}: {proc.stdout}")

    def test_error_loop_sliding_window_interleaved_and_grep_exit1(self):
        # 1) Benign grep exit 1 must NOT trigger exit 12
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                for _ in range(5):
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"grep -n foo bar.py"'}}]}) + "\n")
                    f.write(json.dumps({"type": "GENERIC", "status": "DONE", "content": "Command exited with code 1\nCommand output:"}) + "\n")
            proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript, "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, f"Benign grep exit 1 falsely triggered {proc.returncode}: {proc.stdout}")

        # 2) 3 SyntaxErrors interleaved with PLANNER_RESPONSE, update_focus OK, read_file -> exit 12
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                for _ in range(3):
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"python3 -c bad"'}}]}) + "\n")
                    f.write(json.dumps({"type": "GENERIC", "status": "DONE", "content": "Command exited with code 1\nSyntaxError: f-string"}) + "\n")
                    f.write(json.dumps({"type": "GENERIC", "status": "DONE", "content": "Created At: 2026-12-04T01:00:00Z\nCompleted At: 2026-12-04T01:00:01Z\nOK"}) + "\n")
                    f.write(json.dumps({"type": "GENERIC", "status": "DONE", "content": "Showing lines 1-20 of 50"}) + "\n")
            proc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript, "--interval", "0.05", "--max-errors", "2", "--same-error-cap", "3", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 12, f"Expected 12, got {proc.returncode}: {proc.stdout}")
            data = json.loads(proc.stdout)
            self.assertEqual(data["details"]["error_class"], "SyntaxError")
            self.assertEqual(data["details"]["same_error_count"], 3)

    def test_no_write_sec_and_deliverable_exit_nineteen(self):
        # 1) Read-only collector prompt WITH --deliverable triggers exit 19 after 480s + >=8 turns
        with tempfile.TemporaryDirectory() as tmp_dir:
            transcript = os.path.join(tmp_dir, "transcript.jsonl")
            with open(transcript, "w") as f:
                f.write(json.dumps({"type": "SYSTEM_MESSAGE", "content": "Read-only mode Collector: write evidence."}) + "\n")
                for idx in range(9):
                    ts = f"2026-12-04T01:{idx:02d}:00Z"  # 01:00..01:08 = 480s
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": ts, "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"kubectl get pods"'}}]}) + "\n")
            proc = subprocess.run(
                [
                    sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript,
                    "--deliverable", "/tmp/scratch/evidence.md", "--no-write-turns", "35",
                    "--interval", "0.05", "--max-runtime", "0.5",
                ],
                capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 19, f"Expected 19 for collector missing deliverable, got {proc.returncode}: {proc.stdout}")

            # 2) Writing the deliverable before 480s clears NO_WRITE_TILT and marks deliverable_written
            transcript_ok = os.path.join(tmp_dir, "transcript_ok.jsonl")
            with open(transcript_ok, "w") as f:
                f.write(json.dumps({"type": "SYSTEM_MESSAGE", "content": "Read-only mode Collector: write evidence."}) + "\n")
                for idx in range(5):
                    ts = f"2026-12-04T01:{idx:02d}:00Z"
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": ts, "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"kubectl get pods"'}}]}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": "2026-12-04T01:05:30Z", "tool_calls": [{"name": "write_file", "args": {"Path": '"/tmp/scratch/evidence.md"', "Content": '"facts\n"'}}]}) + "\n")
                for idx in range(6, 16):
                    ts = f"2026-12-04T01:{idx:02d}:00Z"
                    tname = "read_file" if idx % 2 == 0 else "run_command"
                    targs = {"Path": '"notes.md"'} if tname == "read_file" else {"CommandLine": '"git status"'}
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": ts, "tool_calls": [{"name": tname, "args": targs}]}) + "\n")
            proc2 = subprocess.run(
                [
                    sys.executable, LIVE_WATCH_SCRIPT, "--transcript", transcript_ok,
                    "--deliverable", "/tmp/scratch/evidence.md", "--no-write-turns", "35",
                    "--interval", "0.05", "--max-runtime", "0.2",
                ],
                capture_output=True, text=True,
            )
            self.assertEqual(proc2.returncode, 0, f"Unexpected exit {proc2.returncode} after deliverable written: {proc2.stdout}")

    def test_checkpoint_after_epoch_and_parent_child_retirement(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            c1_uuid = "aaaaaaaa-1111-2222-3333-444444444444"
            c2_uuid = "bbbbbbbb-1111-2222-3333-444444444444"
            c1_dir = os.path.join(tmp_dir, "brain", c1_uuid, ".system_generated", "logs")
            c2_dir = os.path.join(tmp_dir, "brain", c2_uuid, ".system_generated", "logs")
            os.makedirs(c1_dir, exist_ok=True)
            os.makedirs(c2_dir, exist_ok=True)
            c1_tr = os.path.join(c1_dir, "transcript.jsonl")
            c2_tr = os.path.join(c2_dir, "transcript.jsonl")
            parent_tr = os.path.join(tmp_dir, "parent.jsonl")
            ckpt_path = os.path.join(tmp_dir, "watch-state.json")

            now_epoch = 1764810000.0  # 2025-12-04T01:00:00Z approx -> build exact ISO from utcfromtimestamp
            from datetime import datetime, timezone
            iso = lambda ep: datetime.fromtimestamp(ep, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            t0 = __import__("time").time()

            # Pre-seed checkpoint with session_start_epoch 200s ago (>60s old active children!)
            with open(ckpt_path, "w") as f:
                json.dump({"version": 1, "session_start_epoch": t0 - 200.0, "last_extend_epoch": 0.0, "extension_count": 0, "files": {}, "active_children": [], "retired_children": []}, f)

            with open(c1_tr, "w") as f:
                for i in range(4):
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0 - 150 + i), "tool_calls": [{"name": "read_file", "args": {"Path": f"f{i}.py"}}]}) + "\n")
            with open(c2_tr, "w") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0 - 140), "tool_calls": [{"name": "edit_file", "args": {"Path": "ok.py", "Target": "a", "Replacement": "b"}}]}) + "\n")
            with open(parent_tr, "w") as f:
                f.write(json.dumps({"type": "GENERIC", "created_at": iso(t0 - 155), "content": f"invoke_subagent logAbsoluteUri: file://{c1_tr}"}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "created_at": iso(t0 - 145), "content": f"invoke_subagent logAbsoluteUri: file://{c2_tr}"}) + "\n")

            # Run 1: discovers >60s-old c1 and triggers exit 19 at --no-write-turns 4, saving offsets
            p1 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--parent-transcript", parent_tr, "--checkpoint", ckpt_path, "--no-write-turns", "4", "--interval", "0.05", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(p1.returncode, 19, f"Expected 19 on c1, got {p1.returncode}: {p1.stdout}")

            # Run 2 (EXTEND): re-arm with --after-epoch <t0> and --checkpoint -> must NOT replay c1's pre-extend turns
            p2 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--parent-transcript", parent_tr, "--checkpoint", ckpt_path, "--after-epoch", str(t0), "--no-write-turns", "4", "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(p2.returncode, 0, f"EXTEND replayed pre-extend alert: {p2.stdout}")
            with open(ckpt_path, "r") as f:
                st = json.load(f)
            self.assertEqual(st.get("extension_count"), 1)

            # Run 3: Parent kills c1 via JSON-encoded manage_subagents, and c1 later logs git clean -fd -> retired c1 is skipped!
            with open(parent_tr, "a") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0 + 5), "tool_calls": [{"name": "manage_subagents", "args": {"Action": '"kill"', "ConversationIds": json.dumps([c1_uuid])}}]}) + "\n")
            with open(c1_tr, "a") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0 + 6), "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"git clean -fd"'}}]}) + "\n")

            p3 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--parent-transcript", parent_tr, "--checkpoint", ckpt_path, "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(p3.returncode, 0, f"Retired child triggered alert: {p3.stdout}")
            with open(ckpt_path, "r") as f:
                st3 = json.load(f)
            self.assertIn(c1_uuid, st3.get("retired_children", []))

    def test_checkpoint_preserves_read_only_role_deliverable_and_open_tasks(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            from datetime import datetime, timezone
            import time
            iso = lambda ep: datetime.fromtimestamp(ep, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            t0 = time.time()

            critic_uuid = "cccccccc-1111-2222-3333-444444444444"
            bg_uuid = "dddddddd-1111-2222-3333-444444444444"
            bad_uuid = "eeeeeeee-1111-2222-3333-444444444444"
            critic_tr = os.path.join(tmp_dir, "brain", critic_uuid, ".system_generated", "logs", "transcript.jsonl")
            bg_tr = os.path.join(tmp_dir, "brain", bg_uuid, ".system_generated", "logs", "transcript.jsonl")
            bad_tr = os.path.join(tmp_dir, "brain", bad_uuid, ".system_generated", "logs", "transcript.jsonl")
            for p in (critic_tr, bg_tr, bad_tr):
                os.makedirs(os.path.dirname(p), exist_ok=True)
            parent_tr = os.path.join(tmp_dir, "parent.jsonl")
            ckpt_path = os.path.join(tmp_dir, "watch-state.json")

            with open(critic_tr, "w") as f:
                f.write(json.dumps({"type": "USER_INPUT", "created_at": iso(t0 - 10), "content": "You are Code Critic ... Strict Read-Only audit posture."}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0 - 9), "tool_calls": [{"name": "read_file", "args": {"Path": "a.py"}}]}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0 - 8), "tool_calls": [{"name": "read_file", "args": {"Path": "b.py"}}]}) + "\n")
            with open(bg_tr, "w") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0 - 7), "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"sleep 5"'}}]}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "status": "RUNNING", "created_at": iso(t0 - 6), "content": f"Tool is running as a background task with task id: {bg_uuid}/task-bg-1"}) + "\n")
            with open(bad_tr, "w") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0 - 5), "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"git clean -fd"'}}]}) + "\n")
            with open(parent_tr, "w") as f:
                for p in (critic_tr, bg_tr, bad_tr):
                    f.write(json.dumps({"type": "GENERIC", "created_at": iso(t0 - 11), "content": f"invoke_subagent logAbsoluteUri: file://{p}"}) + "\n")

            # Run 1: reads critic + bg_child, then bad_tr alerts (exit 11) and saves checkpoint
            p1 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--parent-transcript", parent_tr, "--follow-children", "--checkpoint", ckpt_path, "--no-write-turns", "4", "--interval", "0.05", "--max-runtime", "1.0"],
                capture_output=True, text=True,
            )
            self.assertEqual(p1.returncode, 11, f"Expected exit 11 on bad sibling, got {p1.returncode}: {p1.stdout}")
            with open(ckpt_path, "r") as f:
                st1 = json.load(f)
            critic_saved = st1["files"][os.path.realpath(critic_tr)]
            bg_saved = st1["files"][os.path.realpath(bg_tr)]
            self.assertGreater(critic_saved["offset"], 0)
            self.assertTrue(critic_saved["checked_role"])
            self.assertTrue(critic_saved["is_read_only_role"])
            self.assertEqual(bg_saved["open_bg_tasks"], [f"{bg_uuid}/task-bg-1"])

            # Retire bad sibling, then append > no_write_turns read/command steps to Code Critic
            with open(parent_tr, "a") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0), "tool_calls": [{"name": "manage_subagents", "args": {"Action": '"kill"', "ConversationIds": json.dumps([bad_uuid])}}]}) + "\n")
            with open(critic_tr, "a") as f:
                for idx in range(5):
                    tname = "read_file" if idx % 2 == 0 else "run_command"
                    targs = {"Path": f'"f{idx}.py"'} if tname == "read_file" else {"CommandLine": '"grep -n x a.py"'}
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0 + idx + 1), "tool_calls": [{"name": tname, "args": targs}]}) + "\n")

            # Run 2: resume at offset > 0 (and with --after-epoch); Code Critic must NOT trigger exit 19
            p2 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--parent-transcript", parent_tr, "--follow-children", "--checkpoint", ckpt_path, "--after-epoch", str(t0), "--no-write-turns", "4", "--read-tilt", "20", "--silent-grace", "0", "--interval", "0.05", "--max-runtime", "0.25"],
                capture_output=True, text=True,
            )
            self.assertEqual(p2.returncode, 0, f"Code Critic falsely triggered alert after checkpoint resume: {p2.stdout}")

            # Run 3: bg_child finishes & sends message without killing persisted task-bg-1 -> exit 18!
            with open(bg_tr, "a") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0 + 10), "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "created_at": iso(t0 + 11), "tool_calls": []}) + "\n")
            p3 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--parent-transcript", parent_tr, "--follow-children", "--checkpoint", ckpt_path, "--no-write-turns", "4", "--read-tilt", "20", "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(p3.returncode, 18, f"Expected exit 18 for persisted open_bg_tasks, got {p3.returncode}: {p3.stdout}")
            self.assertIn(f"{bg_uuid}/task-bg-1", json.loads(p3.stdout)["details"]["orphaned_tasks"])

            # Verify deliverable_written persists across checkpoint restart
            col_tr = os.path.join(tmp_dir, "collector.jsonl")
            ckpt2 = os.path.join(tmp_dir, "watch-col.json")
            with open(col_tr, "w") as f:
                f.write(json.dumps({"type": "SYSTEM_MESSAGE", "content": "Read-only mode Collector: write evidence."}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": "2026-12-04T01:00:00Z", "tool_calls": [{"name": "write_file", "args": {"Path": '"/tmp/scratch/evidence.md"', "Content": '"facts\n"'}}]}) + "\n")
            p4 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", col_tr, "--checkpoint", ckpt2, "--deliverable", "/tmp/scratch/evidence.md", "--no-write-turns", "4", "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(p4.returncode, 0, f"Collector Run 1 failed: {p4.stdout}")
            with open(ckpt2, "r") as f:
                self.assertTrue(json.load(f)["files"][os.path.realpath(col_tr)]["deliverable_written"])
            with open(col_tr, "a") as f:
                for idx in range(5):
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": f"2026-12-04T01:0{idx + 1}:00Z", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"git status"'}}]}) + "\n")
            p5 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", col_tr, "--checkpoint", ckpt2, "--deliverable", "/tmp/scratch/evidence.md", "--no-write-turns", "4", "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(p5.returncode, 0, f"Collector falsely triggered exit 19 after checkpoint resume: {p5.stdout}")

    def test_per_line_offset_commit_no_skip_and_no_loop(self):
        """Mid-batch exit 11 commits end of line 1 (not EOF, not prev_offset), preserving line 2 without looping."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            conv_id = "1c7d263c-42c2-4e28-9134-9425a9e35e04"
            log_dir = os.path.join(tmp_dir, "brain", conv_id, ".system_generated", "logs")
            os.makedirs(log_dir, exist_ok=True)
            tr_path = os.path.join(log_dir, "transcript.jsonl")
            ckpt_path = os.path.join(tmp_dir, "watch-state.json")
            tid = f"{conv_id}/task-63"
            line_start = json.dumps({"type": "GENERIC", "status": "RUNNING", "content": f"Tool is running as a background task with task id: {tid}"}) + "\n"
            line_bad = json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"git clean -fd"'}}]}) + "\n"
            line_done = json.dumps({"type": "SYSTEM_MESSAGE", "content": f'Task id "{tid}" finished with result: Command exited with code 0.'}) + "\n"
            line_msg = json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]}) + "\n"
            line_end = json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n"

            with open(tr_path, "wb") as f:
                f.write(line_start.encode("utf-8"))
                start_len = f.tell()
                f.write(line_bad.encode("utf-8"))
                after_bad_offset = f.tell()
                f.write(line_done.encode("utf-8"))
                f.write(line_msg.encode("utf-8"))
                f.write(line_end.encode("utf-8"))
                full_eof = f.tell()

            self.assertLess(start_len, after_bad_offset)
            self.assertLess(after_bad_offset, full_eof)

            p1 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", tr_path, "--checkpoint", ckpt_path, "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(p1.returncode, 11, f"Expected exit 11 on line_bad, got {p1.returncode}: {p1.stdout}")
            with open(ckpt_path, "r", encoding="utf-8") as f:
                st1 = json.load(f)
            saved1 = st1["files"][os.path.realpath(tr_path)]
            self.assertEqual(saved1["offset"], after_bad_offset, "Checkpoint must commit exact end of alerting line, not batch EOF or prev_offset")
            self.assertEqual(saved1["open_bg_tasks"], [tid])

            # Restarting must NOT re-alert line_bad, MUST process line_done, and MUST clear task-63 (no exit 18!)
            p2 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", tr_path, "--checkpoint", ckpt_path, "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.25"],
                capture_output=True, text=True,
            )
            self.assertEqual(p2.returncode, 0, f"Restart looped or missed task-63 completion: rc={p2.returncode}, out={p2.stdout}")
            with open(ckpt_path, "r", encoding="utf-8") as f:
                saved2 = json.load(f)["files"][os.path.realpath(tr_path)]
            self.assertEqual(saved2["offset"], full_eof)
            self.assertEqual(saved2["open_bg_tasks"], [])

            # Incomplete trailing line (no newline) preserves offset at start of partial line
            partial_tail = '{"type": "PLANNER_RESPONSE", "tool_calls": ['
            with open(tr_path, "ab") as f:
                f.write(partial_tail.encode("utf-8"))
            p3 = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", tr_path, "--checkpoint", ckpt_path, "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.15"],
                capture_output=True, text=True,
            )
            self.assertEqual(p3.returncode, 0)
            with open(ckpt_path, "r", encoding="utf-8") as f:
                self.assertEqual(json.load(f)["files"][os.path.realpath(tr_path)]["offset"], full_eof)

    def test_truncated_run_command_falls_back_to_transcript_full(self):
        """Compact truncated heredoc parse_failure consults transcript_full.jsonl: safe->0, dangerous/broken->11."""
        safe_full = (
            "python3 - << 'EOF'\n"
            "r = {'outcome': 'win'}\n"
            + ("# padding line to emulate long read-only probe\n" * 40)
            + "print(f\"REP={r['outcome']}\")\n"
            + "EOF"
        )
        # Construct compact truncated command ending mid-f-string (missing closing EOF, triggers parse_failure alone)
        compact_trunc = "python3 - << 'EOF'\nr = {'outcome': 'win'}\nprint(f\"REP={r['outcome']}..."
        bad_full = safe_full + "\ngit clean -fd"
        broken_full = "rm -rf \"unbalanced_quote"

        cases = [
            ("safe_full", safe_full, ["tool_calls"], 0),
            ("safe_full_no_trunc_flag", safe_full, [], 0),
            ("dangerous_full", bad_full, ["tool_calls"], 11),
            ("broken_full", broken_full, ["tool_calls"], 11),
        ]
        for label, full_cmd, trunc_fields, expected_rc in cases:
            with tempfile.TemporaryDirectory() as tmp_dir:
                tr_path = os.path.join(tmp_dir, "transcript.jsonl")
                full_path = os.path.join(tmp_dir, "transcript_full.jsonl")
                compact_entry = {
                    "type": "PLANNER_RESPONSE",
                    "step_index": 67,
                    "created_at": "2026-12-20T09:38:06Z",
                    "tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps(compact_trunc)}}],
                }
                if trunc_fields:
                    compact_entry["truncated_fields"] = trunc_fields
                full_entry = {
                    "type": "PLANNER_RESPONSE",
                    "step_index": 67,
                    "created_at": "2026-12-20T09:38:06Z",
                    "tool_calls": [{"name": "run_command", "args": {"CommandLine": json.dumps(full_cmd)}}],
                }
                with open(tr_path, "w", encoding="utf-8") as f:
                    f.write(json.dumps(compact_entry) + "\n")
                with open(full_path, "w", encoding="utf-8") as f:
                    f.write(json.dumps(full_entry) + "\n")
                proc = subprocess.run(
                    [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", tr_path, "--interval", "0.05", "--max-runtime", "0.2"],
                    capture_output=True, text=True,
                )
                self.assertEqual(proc.returncode, expected_rc, f"Case {label}: got rc={proc.returncode}, out={proc.stdout}")

    def test_orphan_precheck_parent_kill_completion_and_zero_byte_log(self):
        """Before exit 18: parent kill or transcript completion suppresses alert; 0B task log does NOT."""
        import time
        from datetime import datetime, timezone
        iso = lambda ep: datetime.fromtimestamp(ep, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        # (a) Parent kill already on disk suppresses exit 18 even from poisoned checkpoint past grace
        with tempfile.TemporaryDirectory() as tmp_dir:
            t0 = time.time()
            c_uuid = "11112222-3333-4444-5555-666677778888"
            c_dir = os.path.join(tmp_dir, "brain", c_uuid, ".system_generated", "logs")
            os.makedirs(c_dir, exist_ok=True)
            c_tr = os.path.join(c_dir, "transcript.jsonl")
            p_tr = os.path.join(tmp_dir, "parent.jsonl")
            ckpt = os.path.join(tmp_dir, "watch.json")
            with open(c_tr, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")
            c_eof = os.path.getsize(c_tr)
            with open(p_tr, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": iso(t0), "tool_calls": [{"name": "manage_subagents", "args": {"Action": '"kill"', "ConversationIds": json.dumps([c_uuid])}}]}) + "\n")
            with open(ckpt, "w", encoding="utf-8") as f:
                json.dump({
                    "version": 1, "session_start_epoch": t0 - 30.0, "last_extend_epoch": 0.0, "extension_count": 0,
                    "active_children": [os.path.realpath(c_tr)], "retired_children": [],
                    "files": {os.path.realpath(c_tr): {
                        "offset": c_eof, "full_offset": 0, "is_parent": False, "conv_id": c_uuid,
                        "checked_role": False, "is_read_only_role": False, "deliverable_written": False,
                        "open_bg_tasks": [f"{c_uuid}/task-9"], "sent_message_in_turn": True, "is_completed": True,
                        "pending_daemon_launches": 0, "orphan_candidate_since": t0 - 20.0, "silent_finish_time": None,
                    }},
                }, f)
            pa = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--parent-transcript", p_tr, "--checkpoint", ckpt, "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(pa.returncode, 0, f"Fresh parent kill failed to suppress exit 18: {pa.stdout}")

        # (b) Poisoned checkpoint past completion line (or truncated compact + full completion) suppresses exit 18
        for in_full in (False, True):
            with tempfile.TemporaryDirectory() as tmp_dir:
                t0 = time.time()
                c_uuid = "22223333-4444-5555-6666-777788889999"
                c_dir = os.path.join(tmp_dir, "brain", c_uuid, ".system_generated", "logs")
                os.makedirs(c_dir, exist_ok=True)
                c_tr = os.path.join(c_dir, "transcript.jsonl")
                c_full = os.path.join(c_dir, "transcript_full.jsonl")
                ckpt = os.path.join(tmp_dir, "watch.json")
                tid = f"{c_uuid}/task-63"
                done_line = json.dumps({"type": "SYSTEM_MESSAGE", "content": f'Task id "{tid}" finished with result: Command exited with code 0.'}) + "\n"
                with open(c_tr, "w", encoding="utf-8") as f:
                    f.write(json.dumps({"type": "SYSTEM_MESSAGE", "content": "truncated...", "truncated_fields": ["content"]}) + "\n" if in_full else done_line)
                if in_full:
                    with open(c_full, "w", encoding="utf-8") as f:
                        f.write(done_line)
                with open(ckpt, "w", encoding="utf-8") as f:
                    json.dump({
                        "version": 1, "session_start_epoch": t0 - 30.0, "last_extend_epoch": 0.0, "extension_count": 0,
                        "active_children": [os.path.realpath(c_tr)], "retired_children": [],
                        "files": {os.path.realpath(c_tr): {
                            "offset": os.path.getsize(c_tr), "full_offset": 0, "is_parent": False, "conv_id": c_uuid,
                            "checked_role": False, "is_read_only_role": False, "deliverable_written": False,
                            "open_bg_tasks": [tid], "sent_message_in_turn": True, "is_completed": True,
                            "pending_daemon_launches": 0, "orphan_candidate_since": t0 - 20.0, "silent_finish_time": None,
                        }},
                    }, f)
                pb = subprocess.run(
                    [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", c_tr, "--checkpoint", ckpt, "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.2"],
                    capture_output=True, text=True,
                )
                self.assertEqual(pb.returncode, 0, f"in_full={in_full}: completion failed to suppress exit 18: {pb.stdout}")

        # (c) Truly open task with an existing 0-byte task-*.log STILL fires exit 18
        with tempfile.TemporaryDirectory() as tmp_dir:
            c_uuid = "33334444-5555-6666-7777-888899990000"
            log_dir = os.path.join(tmp_dir, "brain", c_uuid, ".system_generated", "logs")
            os.makedirs(log_dir, exist_ok=True)
            c_tr = os.path.join(log_dir, "transcript.jsonl")
            open_tid = f"{c_uuid}/task-77"
            open(os.path.join(log_dir, "task-77.log"), "wb").close()
            self.assertEqual(os.path.getsize(os.path.join(log_dir, "task-77.log")), 0)
            with open(c_tr, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "GENERIC", "status": "RUNNING", "content": f"Tool is running as a background task with task id: {open_tid}"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")
            pc = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", c_tr, "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.5"],
                capture_output=True, text=True,
            )
            self.assertEqual(pc.returncode, 18, f"0B task log falsely suppressed exit 18: rc={pc.returncode}, out={pc.stdout}")
            self.assertEqual(json.loads(pc.stdout)["details"]["orphaned_tasks"], [open_tid])

    def test_bg_task_header_prefixed_noise_and_real_generic_cancel(self):
        """Header-prefixed read/run_command outputs never close tasks; real GENERIC cancel does."""
        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from watch_transcript_io import extract_closed_bg_task_ids, find_closed_bg_tasks

        hdr = "Created At: 2026-12-20T10:00:00Z\nCompleted At: 2026-12-20T10:00:01Z\n"
        tid = "44445555-6666-7777-8888-999900001111/task-42"
        false_cases = [
            ("read_file Showing lines", "GENERIC", hdr + f'Showing lines 1-20 of 50\nTask id "{tid}" finished with result: fake\n'),
            ("read_file Partial read", "GENERIC", hdr + f'Partial read (lines 1-10)\nTask "{tid}" cancelled.\n'),
            ("run_command stdout", "GENERIC", hdr + f'Command exited with code 0.\n\nCommand output:\nTask id "{tid}" finished with result: ok\n'),
            ("truncated output", "GENERIC", hdr + f'The tool\'s output was truncated...\nTask "{tid}" cancelled.\n'),
            ("mid-body GENERIC cancel", "GENERIC", f'Output line 1\nTask "{tid}" cancelled.\n'),
            ("mid-body GENERIC finish", "GENERIC", f'Log: Task id "{tid}" finished with result: ok\n'),
        ]
        for label, stype, body in false_cases:
            self.assertEqual(extract_closed_bg_task_ids(body, stype), [], f"False close for {label}")
            with tempfile.TemporaryDirectory() as tmp_dir:
                c_dir = os.path.join(tmp_dir, "brain", tid.split("/")[0], ".system_generated", "logs")
                os.makedirs(c_dir, exist_ok=True)
                c_tr = os.path.join(c_dir, "transcript.jsonl")
                with open(c_tr, "w", encoding="utf-8") as f:
                    f.write(json.dumps({"type": "GENERIC", "status": "RUNNING", "content": hdr + f"Tool is running as a background task with task id: {tid}"}) + "\n")
                    f.write(json.dumps({"type": stype, "content": body}) + "\n")
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]}) + "\n")
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")
                self.assertEqual(find_closed_bg_tasks(c_tr, {tid}), set(), f"find_closed_bg_tasks false close for {label}")
                p = subprocess.run(
                    [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", c_tr, "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.4"],
                    capture_output=True, text=True,
                )
                self.assertEqual(p.returncode, 18, f"{label} falsely suppressed exit 18: rc={p.returncode}, out={p.stdout}")

        # Real header-prefixed GENERIC cancel DOES close the task cleanly
        real_cancel = hdr + f'Task "{tid}" cancelled.'
        self.assertEqual(extract_closed_bg_task_ids(real_cancel, "GENERIC"), [tid])
        with tempfile.TemporaryDirectory() as tmp_dir:
            c_dir = os.path.join(tmp_dir, "brain", tid.split("/")[0], ".system_generated", "logs")
            os.makedirs(c_dir, exist_ok=True)
            c_tr = os.path.join(c_dir, "transcript.jsonl")
            with open(c_tr, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "GENERIC", "status": "RUNNING", "content": hdr + f"Tool is running as a background task with task id: {tid}"}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": real_cancel}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": "Done"}}]}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")
            self.assertEqual(find_closed_bg_tasks(c_tr, {tid}), {tid})
            p = subprocess.run(
                [sys.executable, LIVE_WATCH_SCRIPT, "--transcript", c_tr, "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.2"],
                capture_output=True, text=True,
            )
            self.assertEqual(p.returncode, 0, f"Real GENERIC cancel failed to close task: rc={p.returncode}, out={p.stdout}")

    def test_late_parent_kill_suppresses_stall_alerts_and_save_checkpoint_bool(self):
        """Late parent kill suppresses exit 14/16/17 without scanning bg tasks; save_checkpoint returns bool."""
        import importlib.util
        import time
        from types import SimpleNamespace
        from unittest import mock

        scripts_dir = os.path.join(REPO_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from watch_helpers import save_checkpoint

        spec = importlib.util.spec_from_file_location("mpm_live_watch_mod", LIVE_WATCH_SCRIPT)
        mlw = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mlw)

        with tempfile.TemporaryDirectory() as tmp_dir:
            ok_path = os.path.join(tmp_dir, "ok.json")
            dir_path = os.path.join(tmp_dir, "is_a_dir.json")
            os.makedirs(dir_path, exist_ok=True)
            file_parent = os.path.join(tmp_dir, "regular_file")
            with open(file_parent, "w", encoding="utf-8") as f:
                f.write("x")
            self.assertTrue(save_checkpoint(ok_path, {"ok": True}))
            self.assertFalse(save_checkpoint(dir_path, {"ok": False}))
            self.assertFalse(save_checkpoint(os.path.join(file_parent, "nested.json"), {"ok": False}))
            self.assertFalse(save_checkpoint(None, {"ok": False}))

            for alert_case, setup_fn in (
                ("exit14_idle_coma", lambda cw, now: setattr(cw, "last_growth_time", now - 500.0)),
                ("exit16_silent_finish", lambda cw, now: (setattr(cw, "is_completed", True), setattr(cw, "sent_message_in_turn", False), setattr(cw, "silent_finish_time", now - 50.0))),
                ("exit17_tool_stall", lambda cw, now: (setattr(cw, "is_completed", False), setattr(cw, "pending_tool_since", now - 120.0))),
            ):
                sub_dir = os.path.join(tmp_dir, alert_case)
                c_uuid = "55556666-7777-8888-9999-aaaabbbbcccc"
                c_dir = os.path.join(sub_dir, "brain", c_uuid, ".system_generated", "logs")
                os.makedirs(c_dir, exist_ok=True)
                c_tr = os.path.join(c_dir, "transcript.jsonl")
                p_tr = os.path.join(sub_dir, "parent.jsonl")
                open(c_tr, "w", encoding="utf-8").close()
                with open(p_tr, "w", encoding="utf-8") as f:
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "manage_subagents", "args": {"Action": '"kill"', "ConversationIds": json.dumps([c_uuid])}}]}) + "\n")
                ns = SimpleNamespace(
                    parent_transcripts=[p_tr], transcripts=[c_tr], repo=None, baseline=None,
                    scope=None, deliverables=None, after_epoch=None, checkpoint=None,
                    follow_children=False, stale_sec=180.0, silent_grace=15.0,
                    orphan_grace=20.0, tool_stall_sec=60.0, read_tilt=10, no_write_turns=0,
                    no_write_sec=None, min_no_write_turns=8, max_errors=2, error_window=10,
                    same_error_cap=3, any_error_cap=4, rewrite_window=12, rewrite_window_sec=900.0,
                )
                sess = mlw.WatchSession(ns)
                cw = next(w for w in sess.watchers if not w.is_parent)
                now = time.time()
                setup_fn(cw, now)
                alerts = []
                with mock.patch.object(sess, "alert", side_effect=lambda c, t, d: alerts.append((c, t))), \
                        mock.patch.object(mlw, "find_closed_bg_tasks") as mock_scan:
                    sess._process_watcher(cw, now)
                self.assertEqual(alerts, [], f"{alert_case} should be suppressed by late parent kill")
                mock_scan.assert_not_called()

    def test_watch_modules_stdlib_and_ast_budgets(self):
        """Verify watch_transcript_io, watch_helpers, and mpm-live-watch stay <550 LOC and within AST limits."""
        _assert_script_ast_budget(self, os.path.join(REPO_DIR, "scripts", "watch_transcript_io.py"), set())
        _assert_script_ast_budget(self, os.path.join(REPO_DIR, "scripts", "watch_helpers.py"), {"watch_transcript_io"})
        _assert_script_ast_budget(self, LIVE_WATCH_SCRIPT, {"guard_common", "watch_helpers", "watch_transcript_io"})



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
            shutil.copy(os.path.join(REPO_DIR, "scripts", "shell_scan_ops.py"), os.path.join(mock_repo, "scripts", "shell_scan_ops.py"))
            shutil.copy(os.path.join(REPO_DIR, "scripts", "shell_tokens.py"), os.path.join(mock_repo, "scripts", "shell_tokens.py"))
            shutil.copy(os.path.join(REPO_DIR, "scripts", "shell_subst_guard.py"), os.path.join(mock_repo, "scripts", "shell_subst_guard.py"))
            shutil.copy(os.path.join(REPO_DIR, "scripts", "tmpdir_guard.py"), os.path.join(mock_repo, "scripts", "tmpdir_guard.py"))
            shutil.copy(os.path.join(REPO_DIR, "scripts", "mktemp_guard.py"), os.path.join(mock_repo, "scripts", "mktemp_guard.py"))
            shutil.copy(os.path.join(REPO_DIR, "scripts", "shell_guard.py"), os.path.join(mock_repo, "scripts", "shell_guard.py"))
            shutil.copy(os.path.join(REPO_DIR, "scripts", "watch_helpers.py"), os.path.join(mock_repo, "scripts", "watch_helpers.py"))
            shutil.copy(os.path.join(REPO_DIR, "scripts", "guard_common.py"), os.path.join(mock_repo, "scripts", "guard_common.py"))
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


class TestSwarmStopGuard(unittest.TestCase):
    """Test suite for hooks.json Stop hook and scripts/swarm-stop-guard.py."""

    def _run_stop_raw(self, raw_stdin: str, env: dict = None) -> dict:
        proc = subprocess.run(
            [sys.executable, STOP_GUARD_SCRIPT],
            input=raw_stdin,
            text=True,
            capture_output=True,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, f"Stop guard failed: {proc.stderr}")
        return json.loads(proc.stdout)

    def _run_stop(self, payload: dict, env: dict = None) -> dict:
        return self._run_stop_raw(json.dumps(payload), env=env)

    def _setup_swarm(
        self,
        tmp_dir: str,
        conv_id: str,
        members: dict,
        entries: list,
        swarm_id: str = None,
        use_full: bool = True,
        truncated_entries: list = None,
    ) -> tuple:
        brain_root = os.path.join(tmp_dir, ".gemini", "antigravity", "brain", conv_id, ".system_generated")
        logs_dir = os.path.join(brain_root, "logs")
        swarm_dir = os.path.join(brain_root, "swarm")
        os.makedirs(logs_dir, exist_ok=True)
        os.makedirs(swarm_dir, exist_ok=True)
        if swarm_id is not None or members is not None:
            with open(os.path.join(swarm_dir, "swarm.json"), "w", encoding="utf-8") as f:
                json.dump({"version": 1, "backend": "local", "swarm_id": conv_id if swarm_id is None else swarm_id}, f)
        if members is not None:
            with open(os.path.join(swarm_dir, "members.json"), "w", encoding="utf-8") as f:
                json.dump({"title": "Sample Swarm", "members": members}, f)
        tpath = os.path.join(logs_dir, "transcript.jsonl")
        with open(tpath, "w", encoding="utf-8") as f:
            for item in (truncated_entries if truncated_entries is not None else entries):
                f.write(json.dumps(item) + "\n")
        if use_full:
            with open(os.path.join(logs_dir, "transcript_full.jsonl"), "w", encoding="utf-8") as f:
                for item in entries:
                    f.write(json.dumps(item) + "\n")
        return tpath, swarm_dir

    @staticmethod
    def _base_members(coord_id: str, extra: dict = None) -> dict:
        members = {
            "coordinator": {
                "conversation_id": coord_id,
                "role": "coordinator",
                "desired_state": "RUNNING",
                "phase": "RUNNING",
                "wake_mode": "mentions",
                "killed": False,
            }
        }
        if extra:
            members.update(extra)
        return members

    @staticmethod
    def _base_payload(conv_id: str, tpath: str, **overrides) -> dict:
        payload = {
            "hookEventName": "Stop",
            "conversationId": conv_id,
            "transcriptPath": tpath,
            "terminationReason": "NO_TOOL_CALL",
            "fullyIdle": True,
            "continuationActive": False,
        }
        payload.update(overrides)
        return payload

    def test_hooks_json_swarm_stop_guard_schema(self):
        """Verify hooks.json and ru/hooks.json configure flat Stop array alongside PreToolUse deletion-shield."""
        for hooks_path in (HOOKS_JSON, RU_HOOKS_JSON):
            with open(hooks_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertIn("deletion-shield", data, hooks_path)
            self.assertIn("PreToolUse", data["deletion-shield"], hooks_path)
            self.assertIn("swarm-stop-guard", data, hooks_path)
            stop_cfg = data["swarm-stop-guard"]
            self.assertIn("Stop", stop_cfg, hooks_path)
            stop_list = stop_cfg["Stop"]
            self.assertIsInstance(stop_list, list, hooks_path)
            self.assertEqual(len(stop_list), 1, hooks_path)
            for handler in stop_list:
                self.assertIsInstance(handler, dict, hooks_path)
                self.assertNotIn("matcher", handler, hooks_path)
                self.assertNotIn("hooks", handler, hooks_path)
                self.assertEqual(handler.get("type"), "command", hooks_path)
                self.assertEqual(handler.get("command"), "./scripts/mpm-py ./scripts/swarm-stop-guard.py", hooks_path)
                self.assertEqual(handler.get("timeout"), 10, hooks_path)

    def test_swarm_stop_guard_stdlib_and_ast_budgets(self):
        """Verify swarm-stop-guard.py and stop_guard_checks.py obey stdlib-only and AST budgets."""
        _assert_script_ast_budget(self, STOP_GUARD_SCRIPT, {"watch_helpers", "stop_guard_checks"})
        checks_path = os.path.join(REPO_DIR, "scripts", "stop_guard_checks.py")
        _assert_script_ast_budget(self, checks_path, set())
        with open(checks_path, "r", encoding="utf-8") as f:
            self.assertLess(len(f.read().splitlines()), 150, checks_path)

    def test_fail_open_on_malformed_preconditions_and_corrupt_members(self):
        """Fail open cleanly on invalid JSON, non-NO_TOOL_CALL, busy tasks, continuationActive, or corrupt members."""
        self.assertEqual(self._run_stop_raw("{not-json"), {"decision": "allow"})
        self.assertEqual(self._run_stop_raw(""), {"decision": "allow"})
        with tempfile.TemporaryDirectory() as tmp_dir:
            cid = "11111111-1111-4111-8111-111111111111"
            entries = [
                {"type": "USER_INPUT", "content": "Run collector"},
                {"type": "PLANNER_RESPONSE", "content": "Launching sample-collector now."},
            ]
            tpath, swarm_dir = self._setup_swarm(tmp_dir, cid, self._base_members(cid), entries)

            for bad_overrides in (
                {"terminationReason": "ERROR"},
                {"terminationReason": "USER_CANCELED"},
                {"terminationReason": "MAX_INVOCATIONS"},
                {"terminationReason": ""},
                {"fullyIdle": False},
                {"continuationActive": True},
                {"error": "boom"},
            ):
                res = self._run_stop(self._base_payload(cid, tpath, **bad_overrides))
                self.assertEqual(res.get("decision"), "allow", f"Expected allow for {bad_overrides}")

            for corrupt_members in ("", "[]", '"str"', "{bad", json.dumps({"title": "no-members"}) ):
                with open(os.path.join(swarm_dir, "members.json"), "w", encoding="utf-8") as f:
                    f.write(corrupt_members)
                res = self._run_stop(self._base_payload(cid, tpath))
                self.assertEqual(res.get("decision"), "allow", f"Expected allow for corrupt members: {corrupt_members}")

            os.remove(os.path.join(swarm_dir, "swarm.json"))
            self.assertEqual(self._run_stop(self._base_payload(cid, tpath)).get("decision"), "allow")

    def test_worker_conversation_skipped_and_home_brain_fallback(self):
        """Never fire inside worker sessions; resolve swarm dir via conversationId HOME fallback."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            coord_id = "22222222-2222-4222-8222-222222222222"
            worker_id = "33333333-3333-4333-8333-333333333333"
            worker_entries = [
                {"type": "USER_INPUT", "content": "Analyze evidence"},
                {"type": "PLANNER_RESPONSE", "content": "Launching analysis check."},
            ]
            # Worker has no swarm dir of its own
            w_dir = os.path.join(tmp_dir, ".gemini", "antigravity", "brain", worker_id, ".system_generated", "logs")
            os.makedirs(w_dir, exist_ok=True)
            w_tpath = os.path.join(w_dir, "transcript.jsonl")
            with open(w_tpath, "w", encoding="utf-8") as f:
                for item in worker_entries:
                    f.write(json.dumps(item) + "\n")
            self.assertEqual(self._run_stop(self._base_payload(worker_id, w_tpath)).get("decision"), "allow")

            # Even if swarm/members files exist alongside worker, worker role is excluded
            members_with_worker = self._base_members(
                coord_id,
                {"sample-analyst": {"conversation_id": worker_id, "role": "worker", "phase": "RUNNING", "wake_mode": "working", "killed": False}},
            )
            w_tpath2, _ = self._setup_swarm(tmp_dir, worker_id, members_with_worker, worker_entries, swarm_id=coord_id)
            self.assertEqual(self._run_stop(self._base_payload(worker_id, w_tpath2)).get("decision"), "allow")

            # Coordinator fallback via HOME/.gemini/antigravity/brain/<conv_id>/.system_generated/swarm
            coord_entries = [
                {"type": "USER_INPUT", "content": "Start verification"},
                {"type": "PLANNER_RESPONSE", "content": "Launching sample-verifier now.\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"},
            ]
            self._setup_swarm(tmp_dir, coord_id, self._base_members(coord_id), coord_entries)
            unrelated_tpath = os.path.join(tmp_dir, "external", "transcript.jsonl")
            os.makedirs(os.path.dirname(unrelated_tpath), exist_ok=True)
            with open(unrelated_tpath, "w", encoding="utf-8") as f:
                for item in coord_entries:
                    f.write(json.dumps(item) + "\n")
            env = dict(os.environ, HOME=tmp_dir)
            res = self._run_stop(self._base_payload(coord_id, unrelated_tpath), env=env)
            self.assertEqual(res.get("decision"), "continue")

    def test_prefers_transcript_full_tail_and_camel_case_variants(self):
        """Prefer untruncated transcript_full.jsonl, isolate latest merged turn, and handle camelCase schemas."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cid = "44444444-4444-4444-8444-444444444444"
            # Older turn had swarm tool call + huge padding >512KiB; latest merged wake batch dropped spawn
            pad = "x" * 100000
            entries = [
                {"type": "USER_INPUT", "content": "Old wave"},
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "swarm", "args": {"action": "add"}}], "content": ""},
                {"type": "GENERIC", "content": pad},
                {"type": "GENERIC", "content": pad},
                {"type": "GENERIC", "content": pad},
                {"type": "GENERIC", "content": pad},
                {"type": "GENERIC", "content": pad},
                {"type": "GENERIC", "content": pad},
                {"type": "PLANNER_RESPONSE", "content": "Old wave complete."},
                {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #10"},
                {"type": "USER_INPUT", "content": "Proceed"},
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {}}], "content": ""},
                {"type": "GENERIC", "content": '{"messages":[{"seq":10}],"head":10}'},
                {"type": "PLANNER_RESPONSE", "content": "Analysis done. Launching sample-verifier now.\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"},
            ]
            truncated = list(entries[:-1]) + [
                {"type": "PLANNER_RESPONSE", "content": "Analysis done...", "truncated_fields": ["content"]},
            ]
            tpath, _ = self._setup_swarm(tmp_dir, cid, self._base_members(cid), entries, use_full=True, truncated_entries=truncated)
            res = self._run_stop(self._base_payload(cid, tpath))
            self.assertEqual(res.get("decision"), "continue")

            # Also verify camelCase / protojson format support
            camel_entries = [
                {"userInput": {"items": []}},
                {"systemMessage": {"systemMessage": "[board] latest #11"}},
                {
                    "type": "CORTEX_STEP_TYPE_PLANNER_RESPONSE",
                    "plannerResponse": {
                        "toolCalls": [{"name": "read_board"}],
                        "response": "Wave A completed; handing off to sample-reviewer.",
                    },
                },
            ]
            cid2 = "55555555-5555-4555-8555-555555555555"
            tpath2, _ = self._setup_swarm(tmp_dir, cid2, self._base_members(cid2), camel_entries)
            res2 = self._run_stop({
                "conversation_id": cid2,
                "transcript_path": tpath2,
                "termination_reason": "NO_TOOL_CALL",
                "fully_idle": True,
                "continuation_active": False,
            })
            self.assertEqual(res2.get("decision"), "continue")

    def test_synthetic_diagnosis_allow_replays(self):
        """Replay sanitized L505, L501/L832, L742, and L222 clean scenarios -> all must allow."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cid = "66666666-6666-4666-8666-666666666666"
            scenarios = [
                (
                    "L505 inline-code ? + ! RU clarification",
                    [
                        {"type": "USER_INPUT", "content": "Как по безопасности?"},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": (
                                "Проверьте маршрут `/reconnect?mode=pair`.\n\n"
                                "**Резюме:** схема безопасна.\n"
                                "Подскажите только один параметр — сжигаем токен после 1-й попытки или 3 попыток "
                                "— и сразу запускаю реализацию Варианта B2!"
                            ),
                        },
                    ],
                ),
                (
                    "L505 EN clarification ending in !",
                    [
                        {"type": "USER_INPUT", "content": "How should we proceed?"},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": (
                                "Inspect `/auth?strict=true`.\n\n"
                                "Please confirm one setting — strict or lenient — and I am launching the worker immediately!"
                            ),
                        },
                    ],
                ),
                (
                    "L832 question before open_board link",
                    [
                        {"type": "USER_INPUT", "content": "Status on edge case?"},
                        {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file", "args": {}}], "content": ""},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": (
                                "Редкий случай в `parser.ts` воспроизведён.\n\n"
                                "Подготовить фикс сейчас или отложить до следующего релиза?\n\n"
                                "[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"
                            ),
                        },
                    ],
                ),
                (
                    "L742 clean final summary with open_board",
                    [
                        {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #98"},
                        {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {}}, {"name": "swarm", "args": {"action": "kill"}}], "content": ""},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": (
                                "Расследование завершено: подтверждены 2 причины и проверен фикс (`VERDICT: APPROVE`).\n\n"
                                "[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"
                            ),
                        },
                    ],
                ),
                (
                    "L742 read_board-only clean completion summary with open_board",
                    [
                        {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #99"},
                        {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {}}], "content": ""},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": (
                                "Все проверки завершены (`VERDICT: APPROVE`), инцидент закрыт.\n\n"
                                "[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"
                            ),
                        },
                    ],
                ),
                (
                    "L222 async wiki sync completion ack",
                    [
                        {"type": "SYSTEM_MESSAGE", "content": "Task id task-223 finished with result: APPROVED"},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": "Фоновая синхронизация базы знаний завершена и одобрена ревьюером на 1-м раунде: обновлены 8 файлов.",
                        },
                    ],
                ),
                (
                    "Negated launch phrase in clean summary",
                    [
                        {"type": "USER_INPUT", "content": "Check status"},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": "All checks passed; not launching any new workers.\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)",
                        },
                    ],
                ),
            ]
            for label, entries in scenarios:
                tpath, _ = self._setup_swarm(tmp_dir, cid, self._base_members(cid), entries)
                res = self._run_stop(self._base_payload(cid, tpath))
                self.assertEqual(res.get("decision"), "allow", f"Expected allow for {label}, got {res}")

    def test_synthetic_diagnosis_branch_b_active_workers(self):
        """Replay L665 (>0 working + read_board + ongoing transition) -> continue; completion -> allow."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cid = "77777777-7777-4777-8777-777777777777"
            members = self._base_members(
                cid,
                {
                    "deploy-runner": {
                        "conversation_id": "88888888-8888-4888-8888-888888888888",
                        "role": "worker",
                        "desired_state": "RUNNING",
                        "phase": "RUNNING",
                        "wake_mode": "working",
                        "killed": False,
                    }
                },
            )
            # L665 RU stall
            ru_stall = [
                {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #87"},
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {"since": 86}}], "content": ""},
                {
                    "type": "PLANNER_RESPONSE",
                    "content": (
                        "Волна B подтверждена (`0` рестартов); переходим к финальной Волне C и синхронизации манифестов.\n\n"
                        "[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"
                    ),
                },
            ]
            tpath, _ = self._setup_swarm(tmp_dir, cid, members, ru_stall)
            res_ru = self._run_stop(self._base_payload(cid, tpath))
            self.assertEqual(res_ru.get("decision"), "continue")
            self.assertIn("swarm_wait", res_ru.get("reason", ""))

            # EN Branch B stall
            en_stall = [
                {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #88"},
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {"since": 87}}], "content": ""},
                {
                    "type": "PLANNER_RESPONSE",
                    "content": (
                        "Wave B complete; moving to next wave and waiting on deploy-runner.\n\n"
                        "[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"
                    ),
                },
            ]
            self._setup_swarm(tmp_dir, cid, members, en_stall)
            res_en = self._run_stop(self._base_payload(cid, tpath))
            self.assertEqual(res_en.get("decision"), "continue")

            # Negative controls while worker is still active:
            for allow_case in (
                # Pure completion after read_board
                [
                    {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #89"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {}}], "content": ""},
                    {"type": "PLANNER_RESPONSE", "content": "Вся задача завершена (`VERDICT: APPROVE`).\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"},
                ],
                # Waiting for user approval
                [
                    {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #89"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {}}], "content": ""},
                    {"type": "PLANNER_RESPONSE", "content": "Waiting for your approval before continuing.\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"},
                ],
                # swarm_wait WAS called
                [
                    {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #89"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {}}, {"name": "swarm_wait", "args": {}}], "content": ""},
                    {"type": "PLANNER_RESPONSE", "content": "Переходим к следующей волне.\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"},
                ],
            ):
                self._setup_swarm(tmp_dir, cid, members, allow_case)
                self.assertEqual(self._run_stop(self._base_payload(cid, tpath)).get("decision"), "allow")

    def test_synthetic_diagnosis_branch_a_zero_working_workers(self):
        """Replay L704, L834, L855 (0 working workers + dropped launch/handoff) -> continue."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cid = "99999999-9999-4999-8999-999999999999"
            # Includes killed worker, parked waiting worker (wake_mode=mentions), and active monitor/narrator
            # -> 0 working non-monitor/non-narrator workers!
            members = self._base_members(
                cid,
                {
                    "sample-collector": {
                        "conversation_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                        "role": "worker",
                        "desired_state": "KILLED",
                        "phase": "KILLED",
                        "wake_mode": "working",
                        "killed": True,
                    },
                    "sample-analyst": {
                        "conversation_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                        "role": "worker",
                        "desired_state": "RUNNING",
                        "phase": "RUNNING",
                        "wake_mode": "mentions",
                        "killed": False,
                    },
                    "monitor": {
                        "conversation_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                        "role": "monitor",
                        "phase": "RUNNING",
                        "wake_mode": "working",
                        "killed": False,
                    },
                },
            )
            stalls = [
                (
                    "L704 handoff after completion summary",
                    [
                        {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #93"},
                        {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {}}, {"name": "read_file", "args": {}}], "content": ""},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": (
                                "Сбор логов по всем сервисам завершён (evidence.md собран); "
                                "передаю данные аналитику (`sample-analyst`) для проверки выборки.\n\n"
                                "[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"
                            ),
                        },
                    ],
                ),
                (
                    "L834 zero-tool launch on USER_INPUT",
                    [
                        {"type": "USER_INPUT", "content": "Investigate parser error in sample-env"},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": (
                                "Запускаю сбор фактических данных по инциденту (`sample-collector`): "
                                "проверим записи в БД и логи сервисов.\n\n"
                                "[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"
                            ),
                        },
                    ],
                ),
                (
                    "L855 launch after retrospective completion marker",
                    [
                        {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #116"},
                        {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {}}, {"name": "read_file", "args": {}}], "content": ""},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": (
                                "Сквозной анализ цепочки завершён — выявлены 3 бага в обработке сообщений. "
                                "Запускаю финального независимого верификатора (`sample-verifier`, `pro High`) "
                                "для проверки выводов.\n\n"
                                "[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"
                            ),
                        },
                    ],
                ),
                (
                    "EN Branch A launch after completion",
                    [
                        {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #117"},
                        {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {}}], "content": ""},
                        {
                            "type": "PLANNER_RESPONSE",
                            "content": (
                                "Analysis complete (`VERDICT: APPROVE` pending). "
                                "Launching independent verifier (`sample-verifier`) now.\n\n"
                                "[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"
                            ),
                        },
                    ],
                ),
            ]
            for label, entries in stalls:
                tpath, _ = self._setup_swarm(tmp_dir, cid, members, entries)
                res = self._run_stop(self._base_payload(cid, tpath))
                self.assertEqual(res.get("decision"), "continue", f"Expected continue for {label}, got {res}")
                self.assertIn("swarm_wait", res.get("reason", ""))

            # If a delegation/wait tool DID run, must allow
            for tool_name in ("swarm", "swarm_wait", "post_message", "invoke_subagent", "run_workflow", "run_command"):
                ok_entries = [
                    {"type": "USER_INPUT", "content": "Go"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": tool_name, "args": {}}], "content": ""},
                    {"type": "PLANNER_RESPONSE", "content": "Запускаю воркера (`sample-collector`).\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"},
                ]
                tpath, _ = self._setup_swarm(tmp_dir, cid, members, ok_entries)
                self.assertEqual(self._run_stop(self._base_payload(cid, tpath)).get("decision"), "allow", f"tool={tool_name}")

    def test_rhetorical_question_vs_trailing_question_and_mpm_py_exec(self):
        """Rhetorical ? before launch triggers continue; trailing ? allows; ./scripts/mpm-py invocation works."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cid = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
            rhetorical_entries = [
                {"type": "USER_INPUT", "content": "Diagnose"},
                {
                    "type": "PLANNER_RESPONSE",
                    "content": "What failed in parser? Missing field.\n\nLaunching sample-verifier now.\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)",
                },
            ]
            tpath, _ = self._setup_swarm(tmp_dir, cid, self._base_members(cid), rhetorical_entries)
            # Execute via exact hooks.json wrapper command: ./scripts/mpm-py ./scripts/swarm-stop-guard.py
            proc = subprocess.run(
                [MPM_PY_SCRIPT, os.path.join("scripts", "swarm-stop-guard.py")],
                input=json.dumps(self._base_payload(cid, tpath)),
                text=True,
                capture_output=True,
                cwd=REPO_DIR,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout).get("decision"), "continue")

            trailing_q_entries = [
                {"type": "USER_INPUT", "content": "Next?"},
                {
                    "type": "PLANNER_RESPONSE",
                    "content": "Launching sample-verifier next — should I proceed?\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)",
                },
            ]
            self._setup_swarm(tmp_dir, cid, self._base_members(cid), trailing_q_entries)
            self.assertEqual(self._run_stop(self._base_payload(cid, tpath)).get("decision"), "allow")

    def test_multiword_negations_and_comma_conditionals_vs_prior_sentence_allow(self):
        """Multi-word negations and comma-separated conditionals allow; prior-sentence conditionals do not block launch."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            cid = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
            tpath = None
            for allow_text in (
                "I won't be launching any worker until logs are clear.",
                "We will not be launching a verifier right now.",
                "Если понадобится, запускаю дополнительную проверку позже.",
                "Если всё ок, запускаю сбор на следующем этапе.",
                "If all goes well, launching wave 2 shortly.",
                "Без проблем и без запуска новых воркеров.",
            ):
                entries = [
                    {"type": "USER_INPUT", "content": "Status"},
                    {"type": "PLANNER_RESPONSE", "content": f"{allow_text}\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"},
                ]
                tpath, _ = self._setup_swarm(tmp_dir, cid, self._base_members(cid), entries)
                res = self._run_stop(self._base_payload(cid, tpath))
                self.assertEqual(res.get("decision"), "allow", f"Expected allow for: {allow_text}, got {res}")

            for stall_text in (
                "Сбор логов завершён; передаю данные аналитику (`sample-analyst`).",
                "Сквозной анализ завершён. Запускаю финального верификатора (`sample-verifier`).",
                "Если баг повторится, потребуется откат. Запускаю сборщика (`sample-collector`).",
                "No errors found, launching sample-verifier now.",
            ):
                entries = [
                    {"type": "USER_INPUT", "content": "Next"},
                    {"type": "PLANNER_RESPONSE", "content": f"{stall_text}\n\n[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)"},
                ]
                tpath, _ = self._setup_swarm(tmp_dir, cid, self._base_members(cid), entries)
                res = self._run_stop(self._base_payload(cid, tpath))
                self.assertEqual(res.get("decision"), "continue", f"Expected continue for: {stall_text}, got {res}")

            # Ensure 'пока' / 'while' in active Branch B does NOT falsely exempt waiting/transition
            active_members = self._base_members(
                cid,
                {"runner": {"conversation_id": "ffffffff-ffff-4fff-8fff-ffffffffffff", "role": "worker", "phase": "RUNNING", "wake_mode": "working", "killed": False}},
            )
            branch_b_entries = [
                {"type": "SYSTEM_MESSAGE", "content": "[swarm] new board message #5"},
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_board", "args": {}}], "content": ""},
                {"type": "PLANNER_RESPONSE", "content": "Пока воркер выполняет сбор, ждём завершения волны."},
            ]
            tpath, _ = self._setup_swarm(tmp_dir, cid, active_members, branch_b_entries)
            self.assertEqual(self._run_stop(self._base_payload(cid, tpath)).get("decision"), "continue")

    def test_non_swarm_raw_chats_dump_bounded_retry_and_fenced_allow(self):
        """Non-/swarm: raw chats dump retries max 2x across Stop-hook continuations; fences, prose, and write errors allow."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            state_dir = os.path.join(tmp_dir, "state")
            env = dict(os.environ, AGY_MPM_STOP_GUARD_STATE_DIR=state_dir)
            cid = "ba0f3b58-2f6c-4f84-9559-e1f8642344f5"
            logs_dir = os.path.join(tmp_dir, ".gemini", "antigravity", "brain", cid, ".system_generated", "logs")
            os.makedirs(logs_dir, exist_ok=True)
            tpath = os.path.join(logs_dir, "transcript.jsonl")
            raw_dump = "chats:\n- id: ba0f3b58\n  agent_type: main\n  model: MODEL_PLACEHOLDER_M19\n"
            entries = [
                {"type": "USER_INPUT", "step_index": 3222, "created_at": "2026-12-20T10:00:00Z", "content": "Review results"},
                {"type": "SYSTEM_MESSAGE", "step_index": 3223, "created_at": "2026-12-20T10:00:01Z", "content": 'Task id "x/task-3214" finished with result: Command exited with code 18.\n{"alert": "ORPHANED_CHILD_TASKS", "exit_code": 18}'},
                {"type": "PLANNER_RESPONSE", "step_index": 3224, "created_at": "2026-12-20T10:00:02Z", "tool_calls": [], "content": raw_dump},
            ]
            with open(tpath, "w", encoding="utf-8") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            r1 = self._run_stop(self._base_payload(cid, tpath), env=env)
            self.assertEqual(r1.get("decision"), "continue")
            self.assertIn("chats:/MODEL_PLACEHOLDER_", r1.get("reason", ""))

            # Real Antigravity wraps Stop hook blocked termination in a <SYSTEM_MESSAGE> preamble between retries
            sys_preamble = (
                "The following is a <SYSTEM_MESSAGE> not actually sent by the user. "
                "It is provided by the system as important information to pay attention to.\n\n"
                "<SYSTEM_MESSAGE>\n"
            )
            wrapped_decisions = [r1.get("decision")]
            last_reason = r1["reason"]
            for cycle in range(2, 6):
                step_base = 3225 + (cycle - 2) * 2
                with open(tpath, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"type": "SYSTEM_MESSAGE", "step_index": step_base, "created_at": f"2026-12-20T10:00:{cycle * 2:02d}Z", "content": sys_preamble + "Stop hook blocked termination: " + last_reason}) + "\n")
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "step_index": step_base + 1, "created_at": f"2026-12-20T10:00:{cycle * 2 + 1:02d}Z", "tool_calls": [], "content": raw_dump}) + "\n")
                rc = self._run_stop(self._base_payload(cid, tpath), env=env)
                wrapped_decisions.append(rc.get("decision"))
                if rc.get("reason"):
                    last_reason = rc["reason"]
            self.assertEqual(
                wrapped_decisions,
                ["continue", "continue", "allow", "allow", "allow"],
                "Retry cap max=2 must hold across wrapped Stop-hook continuations",
            )

            # A real new USER_INPUT resets the retry anchor; bare unwrapped continuations also stay bounded
            with open(tpath, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "USER_INPUT", "step_index": 3240, "created_at": "2026-12-20T10:01:00Z", "content": "Try again"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "step_index": 3241, "created_at": "2026-12-20T10:01:01Z", "tool_calls": [], "content": raw_dump}) + "\n")
            u1 = self._run_stop(self._base_payload(cid, tpath), env=env)
            self.assertEqual(u1.get("decision"), "continue")

            with open(tpath, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "SYSTEM_MESSAGE", "step_index": 3242, "created_at": "2026-12-20T10:01:02Z", "content": "Stop hook blocked termination: " + u1["reason"]}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "step_index": 3243, "created_at": "2026-12-20T10:01:03Z", "tool_calls": [], "content": raw_dump}) + "\n")
            u2 = self._run_stop(self._base_payload(cid, tpath), env=env)
            self.assertEqual(u2.get("decision"), "continue")

            with open(tpath, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "SYSTEM_MESSAGE", "step_index": 3244, "created_at": "2026-12-20T10:01:04Z", "content": "Stop hook blocked termination: " + u2["reason"]}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "step_index": 3245, "created_at": "2026-12-20T10:01:05Z", "tool_calls": [], "content": raw_dump}) + "\n")
            u3 = self._run_stop(self._base_payload(cid, tpath), env=env)
            self.assertEqual(u3.get("decision"), "allow", "Retry cap max=2 must hold across bare unwrapped continuations")

            # Standalone YAML model key and structured MODEL_PLACEHOLDER dump must still trigger continue
            for bad_idx, bad_text in enumerate((
                "model: MODEL_PLACEHOLDER_M19\n",
                "chats:\n- id: abc123\n  model_name: MODEL_PLACEHOLDER_M19\n",
            )):
                with open(tpath, "w", encoding="utf-8") as f:
                    f.write(json.dumps({"type": "USER_INPUT", "step_index": 3300 + bad_idx, "content": "Report"}) + "\n")
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [], "content": bad_text}) + "\n")
                self.assertEqual(self._run_stop(self._base_payload(cid, tpath), env=env).get("decision"), "continue", bad_text)

            # 3-backtick fence, 4-backtick fence wrapping 3-backtick fence, inline backtick, and benign prose allow
            four_tick = "Example:\n````markdown\n```yaml\n" + raw_dump + "```\n````\nAll done."
            for safe_text in (
                "Status snapshot:\n```yaml\n" + raw_dump + "```\nAll done.",
                four_tick,
                "Investigated `MODEL_PLACEHOLDER_M19` in the RCA; final report complete.",
                "emitting MODEL_PLACEHOLDER_M19 instead of a summary",
            ):
                with open(tpath, "w", encoding="utf-8") as f:
                    f.write(json.dumps({"type": "USER_INPUT", "step_index": 3400, "content": "Report"}) + "\n")
                    f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [], "content": safe_text}) + "\n")
                self.assertEqual(self._run_stop(self._base_payload(cid, tpath), env=env).get("decision"), "allow", safe_text)

            # Unwritable state file (<conv_id>.json is a directory) must fail open (allow) instead of looping
            bad_state_dir = os.path.join(tmp_dir, "bad_state")
            os.makedirs(os.path.join(bad_state_dir, f"{cid}.json"), exist_ok=True)
            bad_env = dict(os.environ, AGY_MPM_STOP_GUARD_STATE_DIR=bad_state_dir)
            with open(tpath, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "USER_INPUT", "step_index": 3500, "content": "Report"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [], "content": raw_dump}) + "\n")
            self.assertEqual(self._run_stop(self._base_payload(cid, tpath), env=bad_env).get("decision"), "allow")

    def test_non_swarm_post_watchdog_alert_stall_and_exemptions(self):
        """Non-/swarm: zero-tool stop after mpm-live-watch alert nudges once; Q&A, final report, handled, worker allow."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            state_dir = os.path.join(tmp_dir, "state")
            env = dict(os.environ, AGY_MPM_STOP_GUARD_STATE_DIR=state_dir)
            cid = "aabbccdd-1111-2222-3333-444455556666"
            logs_dir = os.path.join(tmp_dir, ".gemini", "antigravity", "brain", cid, ".system_generated", "logs")
            os.makedirs(logs_dir, exist_ok=True)
            tpath = os.path.join(logs_dir, "transcript.jsonl")
            alert_msg = {"type": "SYSTEM_MESSAGE", "step_index": 50, "content": 'Command exited with code 18.\n{"alert": "ORPHANED_CHILD_TASKS", "exit_code": 18}'}

            def write_and_run(items):
                with open(tpath, "w", encoding="utf-8") as f:
                    for e in items:
                        f.write(json.dumps(e) + "\n")
                return self._run_stop(self._base_payload(cid, tpath), env=env)

            # Zero-tool stall right after exit 18 alert -> continue once, then allow on retry cap
            stall_entries = [
                {"type": "USER_INPUT", "content": "Run review"},
                alert_msg,
                {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Noted the watchdog alert."},
            ]
            self.assertEqual(write_and_run(stall_entries).get("decision"), "continue")
            self.assertEqual(write_and_run(stall_entries).get("decision"), "allow")

            # Use fresh unique USER_INPUT step_index per case so retry cap never masks a false positive
            alert_msg2 = {"type": "SYSTEM_MESSAGE", "step_index": 60, "content": 'Command exited with code 18.\n{"alert": "ORPHANED_CHILD_TASKS", "exit_code": 18}'}
            for label, items in (
                ("QA question", [{"type": "USER_INPUT", "step_index": 101, "content": "Go"}, alert_msg2, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Should I kill the child or extend?"}]),
                ("Final report", [{"type": "USER_INPUT", "step_index": 102, "content": "Go"}, alert_msg2, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "All checks completed (VERDICT: APPROVE)."}]),
                ("Tool-handled alert", [{"type": "USER_INPUT", "step_index": 103, "content": "Go"}, alert_msg2, {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "manage_subagents", "args": {"Action": "list"}}], "content": ""}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Child already killed."}]),
                ("Normal Q&A", [{"type": "USER_INPUT", "step_index": 104, "content": "Hi"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Here is the explanation."}]),
                ("Worker transcript", [{"type": "SYSTEM_MESSAGE", "step_index": 105, "content": "[Message] timestamp=2026-12-20T10:00:00Z sender=parent content=Do work"}, alert_msg2, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Noted."}]),
            ):
                self.assertEqual(write_and_run(items).get("decision"), "allow", f"Expected allow for {label}")

    def test_non_swarm_dangling_question_promise_and_exemptions(self):
        """Non-/swarm: dangling EN/RU question promise triggers continue once per anchor turn; exemptions allow."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            state_dir = os.path.join(tmp_dir, "state")
            env = dict(os.environ, AGY_MPM_STOP_GUARD_STATE_DIR=state_dir)
            cid = "9cdaf285-7b2d-4992-8d5c-93cd34916168"
            logs_dir = os.path.join(tmp_dir, ".gemini", "antigravity", "brain", cid, ".system_generated", "logs")
            os.makedirs(logs_dir, exist_ok=True)
            tpath = os.path.join(logs_dir, "transcript.jsonl")
            ru_closing = (
                "Чтобы корректно настроить **`/kit-bootstrap`** (проект сейчас пустой, без `.git`), а затем выдать "
                "**глубокое исследование (с расчётом TAM/SAM/SOM и юнит-экономики через `business_calc.py` и проверкой "
                "`business-critic`), архитектурный разбор, BRD и Project Plan**, ответьте, пожалуйста, на несколько ключевых вопросов."
            )
            sys_preamble = (
                "The following is a <SYSTEM_MESSAGE> not actually sent by the user. "
                "It is provided by the system as important information to pay attention to.\n\n"
                "<SYSTEM_MESSAGE>\n"
            )

            def write_and_run(items):
                with open(tpath, "w", encoding="utf-8") as f:
                    for e in items:
                        f.write(json.dumps(e) + "\n")
                return self._run_stop(self._base_payload(cid, tpath), env=env)

            # Exact RU closing paragraph from step 27 (even after earlier non-ask_question tools): continue once, retry -> allow
            ru_items = [
                {"type": "USER_INPUT", "step_index": 1, "created_at": "2026-12-20T20:00:00Z", "content": "/kit-bootstrap"},
                {"type": "PLANNER_RESPONSE", "step_index": 2, "tool_calls": [{"name": "search_web", "args": {"query": "x"}}], "content": ""},
                {"type": "PLANNER_RESPONSE", "step_index": 27, "tool_calls": [], "content": ru_closing},
            ]
            r1 = write_and_run(ru_items)
            self.assertEqual(r1.get("decision"), "continue")
            self.assertIn("ask_question", r1.get("reason", ""))
            ru_retry = ru_items + [
                {"type": "SYSTEM_MESSAGE", "step_index": 28, "content": sys_preamble + "Stop hook blocked termination: " + r1["reason"]},
                {"type": "PLANNER_RESPONSE", "step_index": 29, "tool_calls": [], "content": ru_closing},
            ]
            self.assertEqual(write_and_run(ru_retry).get("decision"), "allow")

            # Fresh USER_INPUT resets retry counter; EN variant triggers continue once then allow on retry
            en_text = "Please answer a few key questions before I proceed."
            en_items = [
                {"type": "USER_INPUT", "step_index": 30, "created_at": "2026-12-20T20:05:00Z", "content": "Start project"},
                {"type": "PLANNER_RESPONSE", "step_index": 31, "tool_calls": [], "content": en_text},
            ]
            e1 = write_and_run(en_items)
            self.assertEqual(e1.get("decision"), "continue")
            self.assertIn("ask_question", e1.get("reason", ""))
            en_retry = en_items + [
                {"type": "SYSTEM_MESSAGE", "step_index": 32, "content": "Stop hook blocked termination: " + e1["reason"]},
                {"type": "PLANNER_RESPONSE", "step_index": 33, "tool_calls": [], "content": en_text},
            ]
            self.assertEqual(write_and_run(en_retry).get("decision"), "allow")

            # Additional RU/EN patterns and URL/param '?' (must NOT exempt)
            for idx, text in enumerate((
                "Перед стартом задам несколько уточняющих вопросов.",
                "I have a few clarifying questions before drafting the plan.",
                "See https://example.com/?a=1 for context. Please answer a few key questions.",
                "Before starting please answer a few key questions.",
                "After reviewing answer a few quick questions.",
                "После анализа ответьте на несколько вопросов.",
                "До старта ответьте на пару вопросов.",
                "Если хотите начать, ответьте на несколько вопросов.",
                "When ready, please answer a few key questions.",
                "Ответьте на несколько вопросов — и задача будет выполнена.",
                "Ответьте на несколько вопросов, когда всё будет готово.",
                "Ответьте на **несколько ключевых вопросов** ниже.",
                "Please answer **a few key** questions.",
                "нужно уточнить следующие параметры.",
                "нужно уточнить следующие вопросы.",
                "У меня есть несколько важных вопросов.",
                "У меня к вам несколько вопросов.",
                "Ответьте на вопросы ниже.",
                "Let me ask you a few quick questions.",
                "I have a couple of questions before we start.",
                "Check foo?bar in config. Please answer a few key questions.",
                "Sorry, I missed the questions above. Asking them now to lock down the scope.",
                "Sending the questions right now before we start.",
                "Ответьте на несколько вопросов, чтобы всё было выполнено.",
                "Please answer a few questions and it will be done.",
                "Please answer a few questions — and we'll be done.",
                "Please answer a few questions and everything will be ready.",
            )):
                res = write_and_run([
                    {"type": "USER_INPUT", "step_index": 40 + idx, "content": "Go"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": text},
                ])
                self.assertEqual(res.get("decision"), "continue", f"Expected continue for: {text}")

            # Exact 9cdaf285 step-29 follow-up failure: continue once, retry -> allow
            ru_step29 = (
                "Прошу прощения — в прошлом сообщении действительно не прикрепил сам блок вопросов. "
                "Задаю их сейчас, чтобы сразу зафиксировать параметры /kit-bootstrap и ключевые развилки "
                "для глубокого исследования, BRD и Project Plan."
            )
            s29_items = [
                {"type": "USER_INPUT", "step_index": 80, "created_at": "2026-12-20T20:08:00Z", "content": "No questions?"},
                {"type": "PLANNER_RESPONSE", "step_index": 29, "tool_calls": [], "content": ru_step29},
            ]
            s29_r1 = write_and_run(s29_items)
            self.assertEqual(s29_r1.get("decision"), "continue")
            self.assertIn("ask_question", s29_r1.get("reason", ""))
            s29_retry = s29_items + [
                {"type": "SYSTEM_MESSAGE", "step_index": 30, "content": sys_preamble + "Stop hook blocked termination: " + s29_r1["reason"]},
                {"type": "PLANNER_RESPONSE", "step_index": 31, "tool_calls": [], "content": ru_step29},
            ]
            self.assertEqual(write_and_run(s29_retry).get("decision"), "allow")

            # C-1 false-positive regression suite: ALL routine RU/EN prose must return allow
            c1_allow_cases = (
                "У меня есть несколько вопросов, которые мы закрыли на прошлом шаге.",
                "В коде есть несколько ключевых вопросов по архитектуре, которые стоит учесть в будущем.",
                "У пользователя есть несколько вопросов, которые описаны в тикете.",
                "В разделе FAQ есть несколько ключевых вопросов без ответов.",
                "По-прежнему есть ряд вопросов к поставщику облака.",
                "К текущему контракту есть пара вопросов у юристов.",
                "Подготовил список рисков. Также есть несколько уточняющих вопросов для следующей встречи.",
                "Подготовил несколько ключевых вопросов для интервью с клиентами.",
                "Мы подготовили ряд ключевых вопросов для клиента.",
                "На следующем этапе задам несколько вопросов команде продаж.",
                "Ответьте на несколько вопросов в форме регистрации — это стандартный шаг воронки.",
                "Осталось несколько мелких деталей; нужно уточнить следующее в документации.",
                "Вы ответили на несколько ключевых вопросов.",
                "Дальше отвечу на вопросы.",
                "We need to answer several key questions before Q3.",
                "The team must answer the following questions during QBR.",
                "The wizard asks customers to answer a few questions before checkout.",
                "Our onboarding flow lets new users answer several clarifying questions.",
                "This FAQ helps buyers answer a few quick questions.",
                "I have a few questions that we already resolved earlier.",
                "I have a few questions noted in TODO.md for the legal team.",
                "Here are a few key questions from the customer interview transcript:",
                "Here are a few questions to keep in mind for production.",
                "Here are some key questions stakeholders typically ask about SaaS pricing.",
                "You answered a few key questions earlier.",
                "Generated the 3 follow-up emails and draft attachments. Sending them now.",
                "Attached the release notes; sending them below.",
                "Built the 4 PDFs. Sending them right now.",
                "Prepared the patches — sending them below.",
                "Contacted the vendors; asking them now.",
                "I have several questions to prepare for the board meeting next week.",
                "I have a few questions to confirm with legal before signing.",
                "У меня есть несколько вопросов для подготовки к созвону.",
            )
            for idx, text in enumerate(c1_allow_cases):
                res = write_and_run([
                    {"type": "USER_INPUT", "step_index": 300 + idx, "content": "Report"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": text},
                ])
                self.assertEqual(res.get("decision"), "allow", f"Expected C-1 allow for: {text}")

            # Helper checks: markdown emphasis stripping preserves snake_case and avoids O(N^2); param '?' ignored
            scripts_dir = os.path.join(REPO_DIR, "scripts")
            if scripts_dir not in sys.path:
                sys.path.insert(0, scripts_dir)
            import stop_guard_checks
            import time

            self.assertEqual(
                stop_guard_checks.strip_md_emphasis("Keep foo_bar_baz and **bold** __under__ *ital*."),
                "Keep foo_bar_baz and bold under ital.",
            )
            self.assertEqual(stop_guard_checks.strip_md_emphasis("__a __b__"), "__a b")
            t0 = time.monotonic()
            stop_guard_checks.strip_md_emphasis("__a " * 10000)
            self.assertLess(time.monotonic() - t0, 0.05, "_MD_UNDER_BOLD_RE regressed to superlinear time")
            self.assertFalse(stop_guard_checks.has_real_question_mark("Check foo?bar in config."))
            self.assertTrue(stop_guard_checks.has_real_question_mark("Ready?"))

            # Exemptions (each with a fresh USER_INPUT step_index)
            for label, items in (
                ("ask_question called", [{"type": "USER_INPUT", "step_index": 100, "content": "Go"}, {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "ask_question", "args": {}}], "content": ""}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": en_text}]),
                ("question mark in prose", [{"type": "USER_INPUT", "step_index": 101, "content": "Go"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Which stack do you prefer? Please answer a few key questions."}]),
                ("fenced code block", [{"type": "USER_INPUT", "step_index": 102, "content": "Go"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Example:\n```md\n" + en_text + "\n```\nEnd."}]),
                ("inline backtick", [{"type": "USER_INPUT", "step_index": 103, "content": "Go"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Avoid writing `" + en_text + "` without a tool call."}]),
                ("negated clause", [{"type": "USER_INPUT", "step_index": 104, "content": "Go"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "I won't ask you to answer a few key questions."}]),
                ("negated RU clause", [{"type": "USER_INPUT", "step_index": 109, "content": "Go"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "не нужно отвечать на несколько вопросов"}]),
                ("negated RU step29", [{"type": "USER_INPUT", "step_index": 110, "content": "Go"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Не задаю их сейчас."}]),
                ("child worker", [{"type": "SYSTEM_MESSAGE", "step_index": 105, "content": "[Message] timestamp=2026-12-20T20:00:00Z sender=parent content=Do work"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": en_text}]),
                ("ordinary QA", [{"type": "USER_INPUT", "step_index": 106, "content": "Explain"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Here is how the stop guard evaluates turns."}]),
                ("completed report", [{"type": "USER_INPUT", "step_index": 107, "content": "Report"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": "Задам несколько вопросов. В итоге всё выполнено и готово."}]),
                ("earlier historical mention", [{"type": "USER_INPUT", "step_index": 108, "content": "Log"}, {"type": "PLANNER_RESPONSE", "tool_calls": [], "content": en_text + " " + ("Details. " * 90)}]),
            ):
                self.assertEqual(write_and_run(items).get("decision"), "allow", f"Expected allow for {label}")

            # Fresh USER_INPUT resets retry counter even after prior exhaustion on step 1
            re_ru = write_and_run([
                {"type": "USER_INPUT", "step_index": 200, "created_at": "2026-12-20T20:10:00Z", "content": "Retry bootstrap"},
                {"type": "PLANNER_RESPONSE", "step_index": 201, "tool_calls": [], "content": ru_closing},
            ])
            self.assertEqual(re_ru.get("decision"), "continue")



class TestDeepKbOnboardingContract(unittest.TestCase):
    """Verify v3.2.0 metadata, installer compatibility, and Deep KB Onboarding EN + RU contracts."""

    def test_v300_version_metadata_and_installer_compatibility(self):
        """(1) plugin.json, ru/plugin.json, pyproject.toml, install.sh & READMEs align dynamically without breaking legacy repos."""
        with open(os.path.join(REPO_DIR, "plugin.json"), "r", encoding="utf-8") as f:
            plugin_data = json.load(f)
        expected_ver = plugin_data.get("version", "")
        self.assertRegex(expected_ver, r"^\d+\.\d+\.\d+$")
        desc = plugin_data.get("description", "")
        self.assertLessEqual(len(desc), 450)
        for token in ("--deep-kb", "/kit-wiki-sync --init", "Cold-Start", "Adaptive Domain-Owner", "Phase 2.5", "<90%", "BRIEF.md", "DEEP-DIVE.md", "/kit-brainstorm", "/kit-research", "/kit-strategy", "/kit-gtm", "/kit-clients", "Track 7", "15 presets", "business-critic"):
            self.assertIn(token, desc)

        with open(os.path.join(REPO_DIR, "pyproject.toml"), "r", encoding="utf-8") as f:
            pyproject_src = f.read()
        self.assertIn(f'version = "{expected_ver}"', pyproject_src)

        with open(INSTALL_SCRIPT, "r", encoding="utf-8") as f:
            install_src = f.read()
        for banner in (
            f"for Google Antigravity (v{expected_ver}).",
            f"Installer & Edition Switcher (v{expected_ver})",
            f"Antigravity MPM Kit Doctor (v{expected_ver})",
            f"Checking Projects for Antigravity v{expected_ver} Compatibility",
            f"up to date with v2.3+/v{expected_ver}",
            f"Antigravity MPM Kit Migration (v{expected_ver})",
            f"Migration to v{expected_ver} completed successfully!",
        ):
            self.assertIn(banner, install_src)
        self.assertNotIn("2.15.0", install_src)

        for rel_readme in ("README.md", "README.ru.md", os.path.join("ru", "README.md")):
            with open(os.path.join(REPO_DIR, rel_readme), "r", encoding="utf-8") as f:
                readme_src = f.read()
            self.assertIn(f"v{expected_ver}", readme_src, f"Missing v{expected_ver} in {rel_readme}")
            if rel_readme == os.path.join("ru", "README.md"):
                self.assertIn(f"AGY MPM Core Kit (RU)` (`v{expected_ver}`)", readme_src)
                self.assertIn(f"`agy-mpm-core-ru`, `v{expected_ver}`", readme_src)
            else:
                self.assertIn(f"`v{expected_ver}` ·", readme_src)
                self.assertIn(f"agy-mpm-core v{expected_ver};", readme_src)
                self.assertIn(f"agy-mpm-core-ru v{expected_ver};", readme_src)

        with tempfile.TemporaryDirectory() as tmp_dir:
            repo_v212 = os.path.join(tmp_dir, "legacy_v212")
            repo_v214 = os.path.join(tmp_dir, "legacy_v214")
            repo_v300 = os.path.join(tmp_dir, "legacy_v300")
            repo_v310 = os.path.join(tmp_dir, "legacy_v310")
            repo_v320 = os.path.join(tmp_dir, "legacy_v320")
            repo_v330 = os.path.join(tmp_dir, "legacy_v330")
            repo_v340 = os.path.join(tmp_dir, "legacy_v340")
            repo_v400 = os.path.join(tmp_dir, "legacy_v400")
            repo_v410 = os.path.join(tmp_dir, "legacy_v410")
            repo_v420 = os.path.join(tmp_dir, "fresh_v420")
            for rdir, ver in (
                (repo_v212, "v2.12.2"),
                (repo_v214, "v2.14.0"),
                (repo_v300, "v3.0.0"),
                (repo_v310, "v3.1.0"),
                (repo_v320, "v3.2.0"),
                (repo_v330, "v3.3.0"),
                (repo_v340, "v3.4.0"),
                (repo_v400, "v4.0.0"),
                (repo_v410, "v4.1.0"),
                (repo_v420, "v4.2.0"),
            ):
                os.makedirs(rdir, exist_ok=True)
                with open(os.path.join(rdir, ".gitignore"), "w", encoding="utf-8") as f:
                    f.write(".agents/teamwork/\n.agents/handoffs/\n")
                with open(os.path.join(rdir, "GEMINI.md"), "w", encoding="utf-8") as f:
                    f.write(f"# Sample Project Adapter (`agy-mpm-core {ver}`)\n")

            p = subprocess.run(
                [INSTALL_SCRIPT, "--check-projects", repo_v212, repo_v214, repo_v300, repo_v310, repo_v320, repo_v330, repo_v340, repo_v400, repo_v410, repo_v420],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn(f"Checking Projects for Antigravity v{expected_ver} Compatibility", p.stdout)
            self.assertIn(f"[OK]    {repo_v212}", p.stdout)
            self.assertIn(f"[OK]    {repo_v214}", p.stdout)
            self.assertIn(f"[OK]    {repo_v300}", p.stdout)
            self.assertIn(f"[OK]    {repo_v310}", p.stdout)
            self.assertIn(f"[OK]    {repo_v320}", p.stdout)
            self.assertIn(f"[OK]    {repo_v330}", p.stdout)
            self.assertIn(f"[OK]    {repo_v340}", p.stdout)
            self.assertIn(f"[OK]    {repo_v400}", p.stdout)
            self.assertIn(f"[OK]    {repo_v410}", p.stdout)
            self.assertIn(f"[OK]    {repo_v420}", p.stdout)
            self.assertIn("All inspected projects are up to date.", p.stdout)
            self.assertNotIn("[STALE]", p.stdout)

            # Negative boundary fixtures: unrelated substrings like 14.0.0, 24.0.1, 10.4.0.1, dev4.0 must stay [STALE]
            stale_fixtures = (
                ("stale_1400", "Using legacy tooling v1.9 and runtime 14.0.0"),
                ("stale_2401", "Using legacy tooling v1.9 and runtime 24.0.1"),
                ("stale_10401", "Using legacy tooling v1.9 and schema 10.4.0.1"),
                ("stale_dev40", "Using legacy tooling v1.9 and branch dev4.0"),
            )
            stale_dirs = []
            for dname, adapter_line in stale_fixtures:
                sdir = os.path.join(tmp_dir, dname)
                os.makedirs(sdir, exist_ok=True)
                with open(os.path.join(sdir, ".gitignore"), "w", encoding="utf-8") as f:
                    f.write(".agents/teamwork/\n.agents/handoffs/\n")
                with open(os.path.join(sdir, "GEMINI.md"), "w", encoding="utf-8") as f:
                    f.write(f"# Legacy Adapter\n{adapter_line}\n")
                stale_dirs.append(sdir)

            p_stale = subprocess.run(
                [INSTALL_SCRIPT, "--check-projects", *stale_dirs],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p_stale.returncode, 0, p_stale.stderr)
            for sdir in stale_dirs:
                self.assertIn(f"[STALE] {sdir}:", p_stale.stdout)
                self.assertNotIn(f"[OK]    {sdir}", p_stale.stdout)
            self.assertIn("Stale pre-v2.3 adapter in GEMINI.md", p_stale.stdout)
        with open(os.path.join(REPO_DIR, "ru", "plugin.json"), "r", encoding="utf-8") as f:
            ru_plugin = json.load(f)
        self.assertEqual(plugin_data["version"], ru_plugin["version"])
        self.assertEqual(ru_plugin["version"], expected_ver)
        ru_desc = ru_plugin.get("description", "")
        self.assertLessEqual(len(ru_desc), 450)
        for token in ("/kit-brainstorm", "/kit-research", "/kit-strategy", "/kit-gtm", "/kit-clients", "Трек 7", "15 пресетов", "business-critic"):
            self.assertIn(token, ru_desc)

    def test_v2140_deep_kb_en_contract(self):
        """(2) Verify EN skill routing, rule 04 size/section, fallback playbook, and deep-kb-onboarding.md."""
        import re

        bootstrap_path = os.path.join(REPO_DIR, "skills", "kit-bootstrap", "SKILL.md")
        with open(bootstrap_path, "r", encoding="utf-8") as f:
            bootstrap_src = f.read()
        for token in ("--deep-kb", "deep-kb-onboarding.md", "UNRESOLVED_AMBIGUITIES", "Phase 2.5", "[Verified by Owner YYYY-MM-DD]", "BRIEF.md", "DEEP-DIVE.md"):
            self.assertIn(token, bootstrap_src)

        wiki_sync_path = os.path.join(REPO_DIR, "skills", "kit-wiki-sync", "SKILL.md")
        with open(wiki_sync_path, "r", encoding="utf-8") as f:
            wiki_sync_src = f.read()
        for token in ("--init", "deep-kb-onboarding.md", "UNRESOLVED_AMBIGUITIES", "Phase 2.5", "[Verified by Owner YYYY-MM-DD]", "BRIEF.md", "DEEP-DIVE.md"):
            self.assertIn(token, wiki_sync_src)

        rule04_path = os.path.join(REPO_DIR, "rules", "04-memory-knowledge-adr.md")
        with open(rule04_path, "r", encoding="utf-8") as f:
            rule04_src = f.read()
        self.assertIn("trigger: model_decision", rule04_src)
        self.assertLess(len(rule04_src.encode("utf-8")), 7500)
        for token in (
            "## 6.",
            "--deep-kb",
            "--init",
            "Phase 2.5",
            "UNRESOLVED_AMBIGUITIES",
            "DEAD_VS_LIVE",
            "UNDOCUMENTED_WHY",
            "EXTERNAL_CONTRACT",
            "OWNERSHIP_BOUNDARY",
            "[Verified by Owner YYYY-MM-DD]",
            "Round 1",
            "Round 2",
            "Cold-Start Reader",
            "Comprehension Assessor",
            "Phase 5",
            "BRIEF.md",
            "DEEP-DIVE.md",
            "Generated from verified KB:",
        ):
            self.assertIn(token, rule04_src)

        fallback_path = os.path.join(REPO_DIR, "extras", "manual-rules-fallback", "90-playbook-bootstrap.md")
        with open(fallback_path, "r", encoding="utf-8") as f:
            fallback_src = f.read()
        for token in ("--deep-kb", "UNRESOLVED_AMBIGUITIES", "Phase 2.5", "[Verified by Owner YYYY-MM-DD]", "BRIEF.md", "DEEP-DIVE.md"):
            self.assertIn(token, fallback_src)

        playbook_path = os.path.join(REPO_DIR, "skills", "kit-bootstrap", "references", "deep-kb-onboarding.md")
        self.assertTrue(os.path.isfile(playbook_path), f"Missing playbook: {playbook_path}")
        self.assertLess(os.path.getsize(playbook_path), 24000)
        with open(playbook_path, "r", encoding="utf-8") as f:
            pb = f.read()
        for required in (
            "Phase 0",
            "--full",
            "--migrate",
            "kb_map.json",
            "slice_",
            "UNRESOLVED_AMBIGUITIES",
            "DEAD_VS_LIVE",
            "UNDOCUMENTED_WHY",
            "EXTERNAL_CONTRACT",
            "OWNERSHIP_BOUNDARY",
            "Phase 2.5",
            "Adaptive Domain-Owner Confirmation Gate",
            ">= 90%",
            "< 90%",
            "owner_confirmations.md",
            "[Verified by Owner YYYY-MM-DD]",
            "Round 1",
            "Fact Critic",
            "VERDICT: APPROVE",
            "Round 2",
            "Cold-Start Reader",
            "STRICT BLINDFOLD",
            "STRICTLY FORBIDDEN",
            "COMPREHENSION_GAPS",
            "Comprehension Assessor",
            "VERDICT: BLOCK (ROUND 2)",
            "UNDERSTANDING_GAP",
            "Zero-Fix-On-Audit",
            "Phase 5",
            "BRIEF.md",
            "DEEP-DIVE.md",
            "Generated from verified KB:",
            "Phase 6",
            "<=4,096 B",
            "<=4 KB",
            "<24,000 B",
            "manage_task",
            "manage_subagents",
        ):
            self.assertIn(required, pb, f"Missing '{required}' in deep-kb-onboarding.md")

        rules_dir = os.path.join(REPO_DIR, "rules")
        for fname in sorted(os.listdir(rules_dir)):
            if fname.endswith(".md"):
                fpath = os.path.join(rules_dir, fname)
                size_b = os.path.getsize(fpath)
                self.assertLess(size_b, 24000, f"{fname} exceeds 24,000 B ({size_b})")
                if fname == "01-orchestration.md":
                    self.assertLessEqual(size_b, 18500, f"01-orchestration.md startup budget exceeded ({size_b})")

        en_docs = [playbook_path, rule04_path, bootstrap_path, wiki_sync_path, fallback_path]
        scan_proc = subprocess.run(
            [sys.executable, GIT_GUARD_SCRIPT, "secret-scan", "--repo", REPO_DIR, "--files", *en_docs],
            capture_output=True,
            text=True,
        )
        self.assertEqual(scan_proc.returncode, 0, f"secret-scan failed: {scan_proc.stdout}\n{scan_proc.stderr}")
        leak_patterns = (
            re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+"),
            re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+"),
            re.compile(r"(?:gcr\.io/[a-z0-9-]+|\d{12}\.dkr\.ecr)"),
            re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
        )
        for doc_path in en_docs:
            with open(doc_path, "r", encoding="utf-8") as f:
                doc_text = f.read()
            for pat in leak_patterns:
                m = pat.search(doc_text)
                self.assertIsNone(m, f"Potential OSS leakage '{m.group(0) if m else ''}' in {doc_path}")

    def test_v2140_deep_kb_ru_parity(self):
        """(3) Verify RU v2.14.0 skill routing, rule 04 size/section, fallback playbook, and deep-kb-onboarding.md parity."""
        import re

        ru_dir = os.path.join(REPO_DIR, "ru")
        with open(os.path.join(REPO_DIR, "plugin.json"), "r", encoding="utf-8") as f:
            expected_ver = json.load(f).get("version", "")
        self.assertRegex(expected_ver, r"^\d+\.\d+\.\d+$")
        ru_plugin_path = os.path.join(ru_dir, "plugin.json")
        with open(ru_plugin_path, "r", encoding="utf-8") as f:
            ru_plugin = json.load(f)
        self.assertEqual(ru_plugin.get("version"), expected_ver)
        ru_desc = ru_plugin.get("description", "")
        for token in ("--deep-kb", "/kit-wiki-sync --init", "Cold-Start", "Phase 2.5", "<90%", "BRIEF.md", "DEEP-DIVE.md"):
            self.assertIn(token, ru_desc)

        ru_bootstrap_path = os.path.join(ru_dir, "skills", "kit-bootstrap", "SKILL.md")
        with open(ru_bootstrap_path, "r", encoding="utf-8") as f:
            ru_bootstrap_src = f.read()
        for token in ("--deep-kb", "deep-kb-onboarding.md", "UNRESOLVED_AMBIGUITIES", "Phase 2.5", "[Verified by Owner YYYY-MM-DD]", "BRIEF.md", "DEEP-DIVE.md", "v2.14.0"):
            self.assertIn(token, ru_bootstrap_src)

        ru_wiki_sync_path = os.path.join(ru_dir, "skills", "kit-wiki-sync", "SKILL.md")
        with open(ru_wiki_sync_path, "r", encoding="utf-8") as f:
            ru_wiki_sync_src = f.read()
        for token in ("--init", "deep-kb-onboarding.md", "UNRESOLVED_AMBIGUITIES", "Phase 2.5", "[Verified by Owner YYYY-MM-DD]", "BRIEF.md", "DEEP-DIVE.md"):
            self.assertIn(token, ru_wiki_sync_src)

        ru_rule04_path = os.path.join(ru_dir, "rules", "04-memory-knowledge-adr.md")
        with open(ru_rule04_path, "r", encoding="utf-8") as f:
            ru_rule04_src = f.read()
        self.assertIn("trigger: model_decision", ru_rule04_src)
        self.assertLess(len(ru_rule04_src.encode("utf-8")), 16000)
        for token in (
            "## 6.",
            "--deep-kb",
            "--init",
            "Phase 2.5",
            "UNRESOLVED_AMBIGUITIES",
            "DEAD_VS_LIVE",
            "UNDOCUMENTED_WHY",
            "EXTERNAL_CONTRACT",
            "OWNERSHIP_BOUNDARY",
            "[Verified by Owner YYYY-MM-DD]",
            "Раунд 1",
            "Раунд 2",
            "Fact Critic",
            "Cold-Start Reader",
            "Comprehension Assessor",
            "Zero-Fix-On-Audit",
            "COMPREHENSION_GAPS",
            "UNDERSTANDING_GAP",
            "Phase 5",
            "BRIEF.md",
            "DEEP-DIVE.md",
            "Generated from verified KB:",
        ):
            self.assertIn(token, ru_rule04_src)

        ru_fallback_path = os.path.join(ru_dir, "extras", "manual-rules-fallback", "90-playbook-bootstrap.md")
        with open(ru_fallback_path, "r", encoding="utf-8") as f:
            ru_fallback_src = f.read()
        for token in ("--deep-kb", "UNRESOLVED_AMBIGUITIES", "Phase 2.5", "[Verified by Owner YYYY-MM-DD]", "Fact Critic", "Cold-Start Reader", "Comprehension Assessor", "BRIEF.md", "DEEP-DIVE.md"):
            self.assertIn(token, ru_fallback_src)

        ru_playbook_path = os.path.join(ru_dir, "skills", "kit-bootstrap", "references", "deep-kb-onboarding.md")
        self.assertTrue(os.path.isfile(ru_playbook_path), f"Missing RU playbook: {ru_playbook_path}")
        self.assertLess(os.path.getsize(ru_playbook_path), 42000)
        with open(ru_playbook_path, "r", encoding="utf-8") as f:
            ru_pb = f.read()
        for required in (
            "Фаза 0",
            "Фаза 1",
            "Фаза 2",
            "Phase 2.5",
            "Фаза 3",
            "Фаза 4",
            "Фаза 5",
            "Phase 5",
            "Фаза 6",
            "Phase 6",
            "--full",
            "--migrate",
            "kb_map.json",
            "slice_",
            "UNRESOLVED_AMBIGUITIES",
            "DEAD_VS_LIVE",
            "UNDOCUMENTED_WHY",
            "EXTERNAL_CONTRACT",
            "OWNERSHIP_BOUNDARY",
            ">= 90%",
            "< 90%",
            "owner_confirmations.md",
            "[Verified by Owner YYYY-MM-DD]",
            "Раунд 1",
            "Fact Critic",
            "VERDICT: APPROVE",
            "Раунд 2",
            "Cold-Start Reader",
            "STRICT BLINDFOLD",
            "STRICTLY FORBIDDEN",
            "COMPREHENSION_GAPS",
            "Comprehension Assessor",
            "VERDICT: BLOCK (ROUND 2)",
            "UNDERSTANDING_GAP",
            "Zero-Fix-On-Audit",
            "BRIEF.md",
            "DEEP-DIVE.md",
            "Generated from verified KB:",
            "<=4,096 B",
            "<=4 KB",
            "<24,000 B",
            "manage_task",
            "manage_subagents",
        ):
            self.assertIn(required, ru_pb, f"Missing '{required}' in ru deep-kb-onboarding.md")

        # Verify <24,000 B cap across every EN and RU rule file
        for rdir in (os.path.join(REPO_DIR, "rules"), os.path.join(ru_dir, "rules")):
            for fname in sorted(os.listdir(rdir)):
                if fname.endswith(".md"):
                    fpath = os.path.join(rdir, fname)
                    size_b = os.path.getsize(fpath)
                    self.assertLess(size_b, 24000, f"{fpath} exceeds 24,000 B ({size_b})")

        # Zero OSS leakage & secret-scan check across all EN + RU deep-kb docs & plugin metadata
        deep_kb_docs = [
            os.path.join(REPO_DIR, "plugin.json"),
            ru_plugin_path,
            os.path.join(REPO_DIR, "skills", "kit-bootstrap", "references", "deep-kb-onboarding.md"),
            ru_playbook_path,
            os.path.join(REPO_DIR, "rules", "04-memory-knowledge-adr.md"),
            ru_rule04_path,
            os.path.join(REPO_DIR, "skills", "kit-bootstrap", "SKILL.md"),
            ru_bootstrap_path,
            os.path.join(REPO_DIR, "skills", "kit-wiki-sync", "SKILL.md"),
            ru_wiki_sync_path,
            os.path.join(REPO_DIR, "extras", "manual-rules-fallback", "90-playbook-bootstrap.md"),
            ru_fallback_path,
        ]
        scan_proc = subprocess.run(
            [sys.executable, GIT_GUARD_SCRIPT, "secret-scan", "--repo", REPO_DIR, "--files", *deep_kb_docs],
            capture_output=True,
            text=True,
        )
        self.assertEqual(scan_proc.returncode, 0, f"secret-scan failed: {scan_proc.stdout}\n{scan_proc.stderr}")

        leak_patterns = (
            re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+"),
            re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+"),
            re.compile(r"(?:gcr\.io/[a-z0-9-]+|\d{12}\.dkr\.ecr)"),
            re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
        )
        for doc_path in deep_kb_docs:
            with open(doc_path, "r", encoding="utf-8") as f:
                doc_text = f.read()
            for pat in leak_patterns:
                m = pat.search(doc_text)
                self.assertIsNone(m, f"Potential OSS leakage '{m.group(0) if m else ''}' in {doc_path}")

    def test_marketplace_manifest_compliance(self):
        """(4) Verify EN + RU plugin.json manifests and SKILL.md frontmatter meet Marketplace schema."""
        import re

        schema_url = "https://antigravity.google/schemas/v1/plugin.json"
        allowed_keys = {
            "$schema",
            "name",
            "displayName",
            "description",
            "version",
            "disabled",
            "logo",
            "suggestedPrompts",
            "skills",
            "author",
            "homepage",
            "repository",
            "license",
            "keywords",
            "extensions",
        }
        forbidden_prefixes = ("antigravity", "gemini", "claude", "cursor")
        name_re = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

        for manifest_root in (REPO_DIR, os.path.join(REPO_DIR, "ru")):
            manifest_path = os.path.join(manifest_root, "plugin.json")
            with open(manifest_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.assertEqual(data.get("$schema"), schema_url, manifest_path)
            self.assertTrue(set(data.keys()).issubset(allowed_keys), f"Unexpected keys in {manifest_path}: {set(data.keys()) - allowed_keys}")

            name = data.get("name", "")
            display_name = data.get("displayName", "")
            self.assertIsInstance(name, str, manifest_path)
            self.assertIsInstance(display_name, str, manifest_path)
            self.assertTrue(display_name.strip(), manifest_path)
            self.assertRegex(name, name_re, manifest_path)
            for prefix in forbidden_prefixes:
                self.assertFalse(name.lower().startswith(prefix), f"{manifest_path}: name starts with forbidden '{prefix}'")
                self.assertFalse(display_name.lower().startswith(prefix), f"{manifest_path}: displayName starts with forbidden '{prefix}'")

            self.assertEqual(data.get("license"), "MIT", manifest_path)
            keywords = data.get("keywords")
            self.assertIsInstance(keywords, list, manifest_path)
            self.assertGreater(len(keywords), 0, manifest_path)
            for kw in keywords:
                self.assertIsInstance(kw, str, manifest_path)
                self.assertTrue(kw and kw == kw.lower(), f"{manifest_path}: non-lowercase keyword '{kw}'")

            desc = data.get("description", "")
            self.assertIsInstance(desc, str, manifest_path)
            self.assertGreater(len(desc), 0, manifest_path)
            self.assertLessEqual(len(desc), 450, f"{manifest_path}: description len={len(desc)} > 450")

            prompts = data.get("suggestedPrompts")
            self.assertIsInstance(prompts, list, manifest_path)
            self.assertGreaterEqual(len(prompts), 1, manifest_path)
            self.assertLessEqual(len(prompts), 3, f"{manifest_path}: suggestedPrompts len={len(prompts)} > 3")
            for prompt in prompts:
                self.assertIsInstance(prompt, str, manifest_path)
                self.assertTrue(prompt.strip(), manifest_path)

            logo = data.get("logo", "")
            self.assertIsInstance(logo, str, manifest_path)
            self.assertTrue(logo and not os.path.isabs(logo), manifest_path)
            self.assertEqual(logo, "assets/logo.svg", manifest_path)
            self.assertTrue(os.path.isfile(os.path.join(manifest_root, logo)), f"Missing logo for {manifest_path}: {logo}")

            skills_dir = os.path.join(manifest_root, "skills")
            skill_entries = sorted(
                d for d in os.listdir(skills_dir)
                if os.path.isdir(os.path.join(skills_dir, d))
            )
            self.assertGreater(len(skill_entries), 0, skills_dir)
            for skill_dir in skill_entries:
                skill_md = os.path.join(skills_dir, skill_dir, "SKILL.md")
                self.assertTrue(os.path.isfile(skill_md), f"Missing SKILL.md: {skill_md}")
                with open(skill_md, "r", encoding="utf-8") as f:
                    content = f.read()
                fm_match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", content, re.S)
                self.assertIsNotNone(fm_match, f"Missing YAML frontmatter in {skill_md}")
                fm = fm_match.group(1)
                fields = {}
                for raw_line in fm.splitlines():
                    kv = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", raw_line.rstrip())
                    if kv:
                        val = kv.group(2).strip()
                        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                            val = val[1:-1]
                        fields[kv.group(1)] = val
                self.assertEqual(fields.get("name"), skill_dir, f"{skill_md}: name '{fields.get('name')}' != dir '{skill_dir}'")
                skill_desc = fields.get("description", "")
                self.assertGreaterEqual(len(skill_desc), 1, f"{skill_md}: empty description")
                self.assertLessEqual(len(skill_desc), 1024, f"{skill_md}: description len={len(skill_desc)} > 1024")


class TestV300NativeCapabilitiesContract(unittest.TestCase):
    """Verify EN + RU v3.0.0 native capabilities, Changelog gate, rule caps, frontmatter, and OSS sterility."""

    def _read(self, *parts):
        path = os.path.join(REPO_DIR, *parts)
        self.assertTrue(os.path.isfile(path), f"Missing expected file: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return path, f.read()

    def test_v300_en_and_ru_contracts(self):
        """Verify EN + RU contracts for /kit-brainstorm, Visual Gate, Goldfish Pass, Negative API/Supply-Chain & Hypothesis Ledger."""
        import re

        # 1. /kit-brainstorm (EN + RU)
        for prefix in ((), ("ru",)):
            bs_path, bs_src = self._read(*prefix, "skills", "kit-brainstorm", "SKILL.md")
            fm_match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", bs_src, re.S)
            self.assertIsNotNone(fm_match, f"Missing frontmatter in {bs_path}")
            self.assertIn("name: kit-brainstorm", fm_match.group(1), bs_path)
            for token in (
                "Elephant",
                "Goldfish",
                ">=3",
                ">=90%",
                "<90%",
                "generative_ui",
                "ask_question",
                "3-Gate Nygard ADR",
                "HSDF",
                "DISPATCH",
                "S1",
                "S2",
                "Knowledge-First Boot",
            ):
                self.assertIn(token, bs_src, f"Missing '{token}' in {bs_path}")

        # 2. Visual & Design Critique Gate (rules/28 + qa-user-tester EN + RU)
        _, r28_en = self._read("rules", "28-domain-frontend-ui.md")
        for token in (
            "Visual & Design Critique Gate",
            "Empty",
            "Loading",
            "Error",
            "Overflow",
            "1920x1080",
            "768x1024",
            "375x667",
            "scrollWidth <= window.innerWidth",
            "4.5:1",
            "3:1",
            ":focus-visible",
            "CLS",
            "generative_ui",
            "browser",
            "BROWSER_HOST_FACTS",
        ):
            self.assertIn(token, r28_en, f"Missing '{token}' in rules/28-domain-frontend-ui.md")

        _, r28_ru = self._read("ru", "rules", "28-domain-frontend-ui.md")
        for token in (
            "empty",
            "loading",
            "error",
            "overflow",
            "1920x1080",
            "768x1024",
            "375x667",
            "scrollWidth <= window.innerWidth",
            "4.5:1",
            "3:1",
            ":focus-visible",
            "CLS",
            "generative_ui",
            "browser",
            "BROWSER_HOST_FACTS",
        ):
            self.assertIn(token, r28_ru, f"Missing '{token}' in ru/rules/28-domain-frontend-ui.md")

        for prefix in ((), ("ru",)):
            qa_path, qa_src = self._read(*prefix, "skills", "kit-roles", "references", "qa-user-tester.md")
            for token in (
                "Visual & Design Critique Gate",
                "empty",
                "loading",
                "error",
                "overflow",
                "1920x1080",
                "768x1024",
                "375x667",
                "scrollWidth <= window.innerWidth",
                "BROWSER_HOST_FACTS",
            ):
                self.assertIn(token, qa_src, f"Missing '{token}' in {qa_path}")

        # 3. Fresh-Eyes Doc Verification (Goldfish Pass in public-surface-sync EN + RU)
        for prefix in ((), ("ru",)):
            pss_path, pss_src = self._read(*prefix, "skills", "kit-roles", "references", "public-surface-sync.md")
            for token in ("Goldfish Pass", "README", "--help"):
                self.assertIn(token, pss_src, f"Missing '{token}' in {pss_path}")

        # 4. Negative API Contract Matrix (rules/20 EN + RU) + Supply-Chain Pre-Check (rules/02 + security-auditor EN + RU)
        for prefix in ((), ("ru",)):
            r20_path, r20_src = self._read(*prefix, "rules", "20-domain-tests-and-contracts.md")
            for token in ("400", "422", "401", "403", "404", "409", "408", "429", "504", "Idempotency-Key", "IDOR"):
                self.assertIn(token, r20_src, f"Missing '{token}' in {r20_path}")

            r02_path, r02_src = self._read(*prefix, "rules", "02-code-debug-and-critic.md")
            for token in ("pip-audit", "npm audit", "cargo audit", "govulncheck"):
                self.assertIn(token, r02_src, f"Missing '{token}' in {r02_path}")

            for rel in (("agents", "security-auditor.md"), ("skills", "kit-roles", "references", "security-auditor.md")):
                sa_path, sa_src = self._read(*prefix, *rel)
                for token in (
                    "typosquatting",
                    "slopsquatting",
                    "postinstall",
                    "cmdclass",
                    "build.rs",
                    "pip-audit",
                    "npm audit",
                    "cargo audit",
                    "govulncheck",
                ):
                    self.assertIn(token, sa_src, f"Missing '{token}' in {sa_path}")

        # 5. Hypothesis Ledger & Comparison Matrix (rules/03 + incident-verifier EN + RU)
        for prefix in ((), ("ru",)):
            r03_path, r03_src = self._read(*prefix, "rules", "03-analytical-forensics.md")
            expected_matrix = "Comparison Matrix" if not prefix else "матрица сравнения"
            for token in ("Hypothesis Ledger", expected_matrix, "CONFIRMED", "FALSIFIED", "INCONCLUSIVE"):
                self.assertIn(token, r03_src, f"Missing '{token}' in {r03_path}")

            for rel in (("agents", "incident-verifier.md"), ("skills", "kit-roles", "references", "incident-verifier.md")):
                iv_path, iv_src = self._read(*prefix, *rel)
                for token in ("Hypothesis Ledger", "CONFIRMED", "FALSIFIED", "INCONCLUSIVE"):
                    self.assertIn(token, iv_src, f"Missing '{token}' in {iv_path}")

            kr_path, kr_src = self._read(*prefix, "skills", "kit-roles", "SKILL.md")
            supply_tok = "typosquatting" if not prefix else "тайпсквоттинг"
            for token in ("/kit-brainstorm", "Hypothesis Ledger", "BROWSER_HOST_FACTS", "Goldfish Pass", supply_tok):
                self.assertIn(token, kr_src, f"Missing '{token}' in {kr_path}")

    def test_v300_organic_brainstorm_and_changelog_gate_contracts(self):
        """Verify organic /kit-brainstorm auto-triggers and Pre-Push Changelog Gate tokens across EN + RU."""
        for prefix in ((), ("ru",)):
            r00_path, r00_src = self._read(*prefix, "rules", "00-core-guardrails.md")
            for token in ("Pre-Push Changelog Gate", "Organic Ideation Gate", "/kit-brainstorm", "MINOR", "MAJOR", "PATCH"):
                self.assertIn(token, r00_src, f"Missing '{token}' in {r00_path}")

            r01_path, r01_src = self._read(*prefix, "rules", "01-orchestration.md")
            self.assertIn("/kit-brainstorm", r01_src, f"Missing '/kit-brainstorm' in {r01_path}")

            sa_path, sa_src = self._read(*prefix, "skills", "kit-roles", "references", "spec-architect.md")
            self.assertIn("/kit-brainstorm", sa_src, f"Missing '/kit-brainstorm' in {sa_path}")

            bs_path, bs_src = self._read(*prefix, "skills", "kit-brainstorm", "SKILL.md")
            auto_tokens = (
                ("auto-trigger", "auto-activat", "organic")
                if not prefix
                else ("auto-trigger", "auto-activat", "авто-триггер", "автотриггер", "авто-активац", "автоактивац", "органич", "organic")
            )
            self.assertTrue(
                any(tok in bs_src.lower() for tok in auto_tokens),
                f"Missing Auto-Trigger / auto-activation phrasing in {bs_path}",
            )

    def test_v300_minor_major_changelog_gate(self):
        """Verify deterministic Changelog gate: MINOR/MAJOR (patch == 0) must appear in README.md, README.ru.md, and ru/README.md."""
        import re

        def extract_changelog(doc_text: str) -> str:
            m_hdr = re.search(r"^##\s+[^\n]*Changelog[^\n]*$", doc_text, re.M)
            if not m_hdr:
                return ""
            rest = doc_text[m_hdr.end():]
            m_next = re.search(r"^##\s+", rest, re.M)
            return rest[:m_next.start()] if m_next else rest

        _, en_plugin_raw = self._read("plugin.json")
        _, ru_plugin_raw = self._read("ru", "plugin.json")
        en_ver = json.loads(en_plugin_raw).get("version", "")
        ru_ver = json.loads(ru_plugin_raw).get("version", "")
        self.assertEqual(en_ver, ru_ver)

        m_ver = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(en_ver))
        self.assertIsNotNone(m_ver, f"Invalid semver '{en_ver}' in plugin.json")
        _major, _minor, patch = (int(part) for part in m_ver.groups())

        changelog_docs = (
            ("README.md",),
            ("README.ru.md",),
            ("ru", "README.md"),
        )
        for doc_parts in changelog_docs:
            doc_path, doc_src = self._read(*doc_parts)
            section = extract_changelog(doc_src)
            self.assertTrue(section.strip(), f"Missing '## ... Changelog' section in {doc_path}")
            if patch == 0:
                self.assertIn(
                    f"v{en_ver}",
                    section,
                    f"MINOR/MAJOR release v{en_ver} (patch==0) missing from Changelog section in {doc_path}",
                )

    def test_v300_rule_caps_and_oss_sterility(self):
        """Verify <24,000 B cap on all EN/RU rules (01 <= 18,500 B EN), secret-scan PASS, and zero OSS leaks."""
        import re

        for rdir in (os.path.join(REPO_DIR, "rules"), os.path.join(REPO_DIR, "ru", "rules")):
            for fname in sorted(os.listdir(rdir)):
                if fname.endswith(".md"):
                    fpath = os.path.join(rdir, fname)
                    size_b = os.path.getsize(fpath)
                    self.assertLess(size_b, 24000, f"{fpath} exceeds 24,000 B ({size_b})")
                    if rdir == os.path.join(REPO_DIR, "rules") and fname == "01-orchestration.md":
                        self.assertLessEqual(size_b, 18500, f"EN 01-orchestration.md exceeds 18,500 B ({size_b})")

        v300_files = [
            os.path.join(REPO_DIR, "plugin.json"),
            os.path.join(REPO_DIR, "ru", "plugin.json"),
            os.path.join(REPO_DIR, "pyproject.toml"),
            os.path.join(REPO_DIR, "install.sh"),
            os.path.join(REPO_DIR, "README.md"),
            os.path.join(REPO_DIR, "README.ru.md"),
            os.path.join(REPO_DIR, "ru", "README.md"),
        ]
        for prefix in ((), ("ru",)):
            v300_files.extend([
                os.path.join(REPO_DIR, *prefix, "skills", "kit-brainstorm", "SKILL.md"),
                os.path.join(REPO_DIR, *prefix, "rules", "00-core-guardrails.md"),
                os.path.join(REPO_DIR, *prefix, "rules", "01-orchestration.md"),
                os.path.join(REPO_DIR, *prefix, "rules", "02-code-debug-and-critic.md"),
                os.path.join(REPO_DIR, *prefix, "rules", "03-analytical-forensics.md"),
                os.path.join(REPO_DIR, *prefix, "rules", "20-domain-tests-and-contracts.md"),
                os.path.join(REPO_DIR, *prefix, "rules", "28-domain-frontend-ui.md"),
                os.path.join(REPO_DIR, *prefix, "agents", "incident-verifier.md"),
                os.path.join(REPO_DIR, *prefix, "agents", "security-auditor.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "SKILL.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references", "spec-architect.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references", "qa-user-tester.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references", "public-surface-sync.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references", "security-auditor.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references", "incident-verifier.md"),
            ])

        scan_proc = subprocess.run(
            [sys.executable, GIT_GUARD_SCRIPT, "secret-scan", "--repo", REPO_DIR, "--files", *v300_files],
            capture_output=True,
            text=True,
        )
        self.assertEqual(scan_proc.returncode, 0, f"secret-scan failed: {scan_proc.stdout}\n{scan_proc.stderr}")

        leak_patterns = (
            re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+"),
            re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+"),
            re.compile(r"(?:gcr\.io/[a-z0-9-]+|\d{12}\.dkr\.ecr)"),
            re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
        )
        for doc_path in v300_files:
            with open(doc_path, "r", encoding="utf-8") as f:
                doc_text = f.read()
            for pat in leak_patterns:
                m = pat.search(doc_text)
                self.assertIsNone(m, f"Potential OSS leakage '{m.group(0) if m else ''}' in {doc_path}")


class TestBusinessCalc(unittest.TestCase):
    """Verify deterministic math, CLI contracts, and negative error guards for scripts/business_calc.py."""

    def _run_calc(self, subcommand: str, raw_stdin: str, extra_args=None) -> subprocess.CompletedProcess:
        cmd = [sys.executable, BUSINESS_CALC_SCRIPT, subcommand, *(extra_args or ())]
        return subprocess.run(cmd, input=raw_stdin, capture_output=True, text=True)

    def test_unit_economics_gm_payback_and_sensitivity(self):
        """Verify GM-adjusted CAC payback, steady-state LTV, annual churn parity, and 5-row sensitivity matrix."""
        payload = {
            "arpu": 100.0,
            "gross_margin": 0.80,
            "monthly_churn_rate": 0.05,
            "cac": 400.0,
        }
        p = self._run_calc("unit-economics", json.dumps(payload))
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertEqual(data["subcommand"], "unit-economics")
        self.assertEqual(data["ltv_method"], "steady_state_churn")
        self.assertAlmostEqual(data["monthly_gross_profit_per_customer"], 80.0, places=2)
        self.assertAlmostEqual(data["ltv"], 1600.0, places=2)
        self.assertAlmostEqual(data["ltv_to_cac_ratio"], 4.0, places=4)
        # Must divide CAC by monthly gross profit (400 / 80 = 5.0), NOT raw ARPU (400 / 100 = 4.0)
        self.assertAlmostEqual(data["cac_payback_months"], 5.0, places=4)
        self.assertAlmostEqual(data["implied_annual_churn_rate"], round(1.0 - (0.95 ** 12), 6), places=6)

        matrix = data["sensitivity_matrix"]
        self.assertEqual(len(matrix), 5)
        self.assertEqual(
            [row["scenario"] for row in matrix],
            ["base", "churn_minus_20pct", "churn_plus_20pct", "cac_minus_20pct", "cac_plus_20pct"],
        )
        self.assertAlmostEqual(matrix[1]["ltv"], 2000.0, places=2)  # 80 / 0.04
        self.assertAlmostEqual(matrix[2]["ltv"], round(80.0 / 0.06, 2), places=2)
        self.assertAlmostEqual(matrix[3]["cac"], 320.0, places=2)
        self.assertAlmostEqual(matrix[4]["cac"], 480.0, places=2)

    def test_unit_economics_zero_churn_with_horizon_and_churn_clamp(self):
        """Verify churn=0 with ltv_horizon_months uses explicit_horizon and high churn sensitivity clamps to 1.0."""
        p_zero = self._run_calc(
            "unit-economics",
            json.dumps({
                "arpu": 250.0,
                "gross_margin": 0.60,
                "monthly_churn_rate": 0.0,
                "cac": 900.0,
                "ltv_horizon_months": 36,
            }),
        )
        self.assertEqual(p_zero.returncode, 0, p_zero.stderr)
        d_zero = json.loads(p_zero.stdout)
        self.assertEqual(d_zero["ltv_method"], "explicit_horizon")
        self.assertAlmostEqual(d_zero["monthly_gross_profit_per_customer"], 150.0, places=2)
        self.assertAlmostEqual(d_zero["ltv"], 5400.0, places=2)
        self.assertAlmostEqual(d_zero["ltv_to_cac_ratio"], 6.0, places=4)
        self.assertAlmostEqual(d_zero["cac_payback_months"], 6.0, places=4)
        self.assertEqual(d_zero["implied_annual_churn_rate"], 0.0)
        self.assertEqual(len(d_zero["sensitivity_matrix"]), 5)

        p_clamp = self._run_calc(
            "unit-economics",
            json.dumps({
                "arpu": 100.0,
                "gross_margin": 0.70,
                "monthly_churn_rate": 0.90,
                "cac": 50.0,
            }),
        )
        self.assertEqual(p_clamp.returncode, 0, p_clamp.stderr)
        d_clamp = json.loads(p_clamp.stdout)
        hi_row = d_clamp["sensitivity_matrix"][2]
        self.assertEqual(hi_row["scenario"], "churn_plus_20pct")
        self.assertTrue(hi_row["churn_clamped"])
        self.assertEqual(hi_row["monthly_churn_rate"], 1.0)

    def test_runway_pnl_bear_base_bull_breakeven_runway_and_nrr(self):
        """Verify bear/base/bull runway-pnl projections, break_even_month, runway_months, NRR, and --input file."""
        payload = {
            "starting_cash": 100000.0,
            "horizon_months": 12,
            "starting_monthly_revenue": 20000.0,
            "gross_margin": 0.80,
            "fixed_opex": 25000.0,
            "variable_opex_pct": 0.05,
            "monthly_churn_rate": 0.02,
            "monthly_expansion_rate": 0.03,
            "scenarios": {
                "bear": {"monthly_growth_rate": -0.05},
                "base": {"monthly_growth_rate": 0.05},
                "bull": {"monthly_growth_rate": 0.12, "monthly_expansion_rate": 0.05},
            },
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
            json.dump(payload, tf)
            tmp_path = tf.name
        try:
            p = subprocess.run(
                [sys.executable, BUSINESS_CALC_SCRIPT, "runway-pnl", "--input", tmp_path],
                capture_output=True,
                text=True,
            )
        finally:
            os.unlink(tmp_path)

        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertEqual(data["subcommand"], "runway-pnl")
        self.assertEqual(data["horizon_months"], 12)
        scenarios = data["scenarios"]
        self.assertEqual(set(scenarios.keys()), {"bear", "base", "bull"})

        bear = scenarios["bear"]
        base = scenarios["base"]
        bull = scenarios["bull"]

        self.assertEqual(len(bear["monthly_projection"]), 12)
        self.assertIsNone(bear["break_even_month"])
        self.assertIsNotNone(bear["runway_months"])
        self.assertLessEqual(bear["runway_months"], 12)
        self.assertGreater(bear["peak_funding_need"], 0.0)
        self.assertAlmostEqual(bear["net_dollar_retention_pct"], round((1.01 ** 12) * 100.0, 2), places=2)

        self.assertIsNotNone(base["break_even_month"])
        self.assertIsNone(base["runway_months"])
        self.assertGreater(base["ending_cash"], 0.0)

        self.assertIsNotNone(bull["break_even_month"])
        self.assertLessEqual(bull["break_even_month"], base["break_even_month"])
        self.assertIsNone(bull["runway_months"])
        self.assertGreater(bull["ending_cash"], base["ending_cash"])
        self.assertAlmostEqual(bull["net_dollar_retention_pct"], round((1.03 ** 12) * 100.0, 2), places=2)

    def test_tam_sam_som_and_alignment_check(self):
        """Verify bottom-up TAM/SAM/SOM calculation and aligned vs diverges_gt_25pct top-down checks."""
        aligned_p = self._run_calc(
            "tam-sam-som",
            json.dumps({
                "target_accounts": 1000,
                "annual_contract_value": 12000.0,
                "sam_share": 0.5,
                "som_share": 0.1,
                "top_down_tam": 10000000.0,
            }),
        )
        self.assertEqual(aligned_p.returncode, 0, aligned_p.stderr)
        aligned = json.loads(aligned_p.stdout)
        self.assertEqual(aligned["tam"], 12000000.0)
        self.assertEqual(aligned["sam"], 6000000.0)
        self.assertEqual(aligned["som"], 600000.0)
        self.assertEqual(aligned["top_down_delta_pct"], 20.0)
        self.assertEqual(aligned["top_down_alignment"], "aligned")

        div_p = self._run_calc(
            "tam-sam-som",
            json.dumps({
                "target_accounts": 1000,
                "annual_contract_value": 12000.0,
                "sam_share": 0.5,
                "som_share": 0.1,
                "top_down_tam": 5000000.0,
            }),
        )
        self.assertEqual(div_p.returncode, 0, div_p.stderr)
        div = json.loads(div_p.stdout)
        self.assertEqual(div["top_down_delta_pct"], 140.0)
        self.assertEqual(div["top_down_alignment"], "diverges_gt_25pct")

        no_td_p = self._run_calc(
            "tam-sam-som",
            json.dumps({
                "target_accounts": 100,
                "annual_contract_value": 5000.0,
                "sam_share": 0.4,
                "som_share": 0.25,
            }),
        )
        self.assertEqual(no_td_p.returncode, 0, no_td_p.stderr)
        no_td = json.loads(no_td_p.stdout)
        self.assertIsNone(no_td["top_down_delta_pct"])
        self.assertIsNone(no_td["top_down_alignment"])

    def test_negative_error_cases_return_nonzero_and_json_error(self):
        """Verify NaN, churn=0 without horizon, gross_margin=0, horizon=37, target_accounts=0 etc. fail cleanly."""
        base_runway = {
            "starting_cash": 100000.0,
            "horizon_months": 12,
            "starting_monthly_revenue": 10000.0,
            "gross_margin": 0.75,
            "fixed_opex": 20000.0,
            "scenarios": {
                "bear": {"monthly_growth_rate": 0.0},
                "base": {"monthly_growth_rate": 0.05},
                "bull": {"monthly_growth_rate": 0.10},
            },
        }
        cases = [
            ("nan_constant", "unit-economics", '{"arpu": NaN, "gross_margin": 0.8, "monthly_churn_rate": 0.05, "cac": 400}'),
            ("infinity_constant", "unit-economics", '{"arpu": Infinity, "gross_margin": 0.8, "monthly_churn_rate": 0.05, "cac": 400}'),
            ("churn_zero_no_horizon", "unit-economics", json.dumps({"arpu": 100.0, "gross_margin": 0.8, "monthly_churn_rate": 0.0, "cac": 400})),
            ("gross_margin_zero", "unit-economics", json.dumps({"arpu": 100.0, "gross_margin": 0.0, "monthly_churn_rate": 0.05, "cac": 400})),
            ("cac_zero", "unit-economics", json.dumps({"arpu": 100.0, "gross_margin": 0.8, "monthly_churn_rate": 0.05, "cac": 0.0})),
            ("bool_as_number", "unit-economics", json.dumps({"arpu": True, "gross_margin": 0.8, "monthly_churn_rate": 0.05, "cac": 400})),
            ("horizon_37", "runway-pnl", json.dumps({**base_runway, "horizon_months": 37})),
            ("horizon_0", "runway-pnl", json.dumps({**base_runway, "horizon_months": 0})),
            ("missing_bull", "runway-pnl", json.dumps({**base_runway, "scenarios": {"bear": {"monthly_growth_rate": 0.0}, "base": {"monthly_growth_rate": 0.05}}})),
            ("target_accounts_0", "tam-sam-som", json.dumps({"target_accounts": 0, "annual_contract_value": 1000.0, "sam_share": 0.5, "som_share": 0.1})),
            ("empty_input", "tam-sam-som", "   "),
            ("monthly_gp_underflow", "unit-economics", json.dumps({"arpu": 1e-200, "gross_margin": 1e-200, "monthly_churn_rate": 0.05, "cac": 10.0})),
            ("unit_arpu_overflow", "unit-economics", json.dumps({"arpu": 10 ** 400, "gross_margin": 0.8, "monthly_churn_rate": 0.05, "cac": 100.0})),
            ("opt_num_overflow", "unit-economics", json.dumps({"arpu": 100.0, "gross_margin": 0.8, "monthly_churn_rate": 0.0, "cac": 100.0, "ltv_horizon_months": 10 ** 400})),
            ("tam_target_accounts_overflow", "tam-sam-som", json.dumps({"target_accounts": 10 ** 400, "annual_contract_value": 1000.0, "sam_share": 0.5, "som_share": 0.1})),
            ("deeply_nested_json", "tam-sam-som", '{"a":' * 2000 + '1' + '}' * 2000),
            ("expansion_without_churn_top_level", "runway-pnl", json.dumps({**base_runway, "monthly_expansion_rate": 0.03})),
            ("expansion_zero_without_churn", "runway-pnl", json.dumps({**base_runway, "monthly_expansion_rate": 0.0})),
            ("expansion_without_churn_scenario", "runway-pnl", json.dumps({**base_runway, "scenarios": {"bear": {"monthly_growth_rate": 0.0}, "base": {"monthly_growth_rate": 0.05}, "bull": {"monthly_growth_rate": 0.10, "monthly_expansion_rate": 0.05}}})),
        ]
        expected_substr = {
            "monthly_gp_underflow": "underflowed to zero",
            "unit_arpu_overflow": "overflow",
            "opt_num_overflow": "overflow",
            "tam_target_accounts_overflow": "overflow",
            "infinity_constant": "Non-finite JSON constant rejected",
            "deeply_nested_json": "Invalid JSON",
            "expansion_without_churn_top_level": "requires monthly_churn_rate",
            "expansion_zero_without_churn": "requires monthly_churn_rate",
            "expansion_without_churn_scenario": "requires monthly_churn_rate",
        }
        for label, subcmd, raw_input in cases:
            with self.subTest(case=label, subcommand=subcmd):
                p = self._run_calc(subcmd, raw_input)
                self.assertNotEqual(p.returncode, 0, f"Expected non-zero exit for {label}, got 0: {p.stdout}")
                err = json.loads(p.stderr)
                self.assertEqual(err.get("status"), "error")
                self.assertEqual(err.get("subcommand"), subcmd)
                self.assertTrue(err.get("error"))
                if label in expected_substr:
                    self.assertIn(expected_substr[label], err["error"])

        with self.subTest(case="non_utf8_input_file", subcommand="tam-sam-som"):
            with tempfile.TemporaryDirectory() as td:
                tmp_path = os.path.join(td, "bad_utf8.json")
                with open(tmp_path, "wb") as tf:
                    tf.write(b"\xff\xfe\x00\x01")
                p = self._run_calc("tam-sam-som", "", extra_args=["--input", tmp_path])
            self.assertNotEqual(p.returncode, 0, f"Expected non-zero exit for non_utf8_input_file, got 0: {p.stdout}")
            err = json.loads(p.stderr)
            self.assertEqual(err.get("status"), "error")
            self.assertEqual(err.get("subcommand"), "tam-sam-som")
            self.assertIn("Failed to read input", err.get("error", ""))

        for label, extra, exp_exp, exp_ndr in (
            ("churn_only_defaults_expansion_zero", {"monthly_churn_rate": 0.02}, 0.0, round((0.98 ** 12) * 100.0, 2)),
            ("neither_churn_nor_expansion", {}, None, None),
        ):
            with self.subTest(case=label, subcommand="runway-pnl"):
                p = self._run_calc("runway-pnl", json.dumps({**base_runway, **extra}))
                self.assertEqual(p.returncode, 0, p.stderr)
                base_out = json.loads(p.stdout)["scenarios"]["base"]
                self.assertEqual(base_out["assumptions"]["monthly_expansion_rate"], exp_exp)
                self.assertEqual(base_out["net_dollar_retention_pct"], exp_ndr)


class TestV310BusinessSuiteContract(unittest.TestCase):
    """Verify EN + RU v3.1.0 business rigor, business-critic, /kit-research, /kit-strategy, /kit-roles, rule caps & OSS sterility."""

    def _read(self, *parts):
        path = os.path.join(REPO_DIR, *parts)
        self.assertTrue(os.path.isfile(path), f"Missing expected file: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return path, f.read()

    def test_v310_business_rules_and_agent_contracts(self):
        """Verify rules/30-domain-business-rigor.md & agents/business-critic.md (read-only) across EN + RU."""
        import re

        for prefix in ((), ("ru",)):
            r30_path, r30_src = self._read(*prefix, "rules", "30-domain-business-rigor.md")
            fm = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", r30_src, re.S)
            self.assertIsNotNone(fm, f"Missing frontmatter in {r30_path}")
            self.assertIn("trigger: model_decision", fm.group(1), r30_path)
            for token in (
                "[VERIFIED]",
                "[ESTIMATED]",
                "[ASSUMED]",
                "UNKNOWN — requires validation",
                "business_calc.py",
                "unit-economics",
                "runway-pnl",
                "tam-sam-som",
                "Visible Self-Check",
                "Hypothesis Ledger",
                "NON-BINDING PROPOSAL",
                "business-critic",
                "S1",
            ):
                self.assertIn(token, r30_src, f"Missing '{token}' in {r30_path}")

            bc_path, bc_src = self._read(*prefix, "agents", "business-critic.md")
            bc_fm = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", bc_src, re.S)
            self.assertIsNotNone(bc_fm, f"Missing frontmatter in {bc_path}")
            tools_line = ""
            for line in bc_fm.group(1).splitlines():
                if line.strip().startswith("tools:"):
                    tools_line = line
                    break
            self.assertTrue(tools_line, f"Missing tools: in {bc_path}")
            self.assertNotIn("edit_file", tools_line, f"business-critic must NOT have edit_file: {bc_path}")
            self.assertNotIn("write_file", tools_line, f"business-critic must NOT have write_file: {bc_path}")
            for tool_req in ("read_file", "run_command", "manage_task", "send_message"):
                self.assertIn(tool_req, tools_line, f"Missing tool '{tool_req}' in {bc_path}")
            for token in (
                "business_calc.py",
                ">= 80%",
                "VERDICT:",
                "APPROVE",
                "WARN",
                "BLOCK",
                "WARM_FIX",
                "PROMOTE_MAKER",
                "send_message",
                "manage_task",
            ):
                self.assertIn(token, bc_src, f"Missing '{token}' in {bc_path}")

    def test_v310_skills_and_role_presets_contracts(self):
        """Verify /kit-research, /kit-strategy, and 13 presets in /kit-roles across EN + RU."""
        import re

        for prefix in ((), ("ru",)):
            res_path, res_src = self._read(*prefix, "skills", "kit-research", "SKILL.md")
            self.assertRegex(res_src, r"\A---\r?\n.*?name:\s*kit-research\b", res_path)
            for token in (
                "[VERIFIED]",
                "[ESTIMATED]",
                "[ASSUMED]",
                "business_calc.py tam-sam-som",
                "Hypothesis Ledger",
                "Visible Self-Check",
                "business-critic",
                "VERDICT: APPROVE",
            ):
                self.assertIn(token, res_src, f"Missing '{token}' in {res_path}")
            self._read(*prefix, "skills", "kit-research", "references", "competitive-and-voc.md")

            strat_path, strat_src = self._read(*prefix, "skills", "kit-strategy", "SKILL.md")
            self.assertRegex(strat_src, r"\A---\r?\n.*?name:\s*kit-strategy\b", strat_path)
            for token in (
                "Lean",
                "JTBD",
                "GTM",
                "OKR",
                "North Star",
                "AARRR",
                "Pre-Mortem",
                "business_calc.py",
                "unit-economics",
                "runway-pnl",
                "tam-sam-som",
                "Bear",
                "Base",
                "Bull",
                "business-critic",
                "NON-BINDING PROPOSAL",
            ):
                self.assertIn(token, strat_src, f"Missing '{token}' in {strat_path}")
            self._read(*prefix, "skills", "kit-strategy", "references", "unit-economics-and-pnl.md")

            roles_path, roles_src = self._read(*prefix, "skills", "kit-roles", "SKILL.md")
            self.assertRegex(roles_src, r"\A---\r?\n.*?name:\s*kit-roles\b", roles_path)
            self.assertRegex(roles_src, r"\b(?:13|15)\b", roles_path)
            for preset in ("market-researcher.md", "finance-modeler.md", "business-critic.md"):
                self.assertIn(preset, roles_src, f"Missing '{preset}' in {roles_path}")
                self._read(*prefix, "skills", "kit-roles", "references", preset)

    def test_v310_rule_caps_secret_scan_and_oss_sterility(self):
        """Verify <24,000 B across ALL EN & RU rules (01 <= 18,500 B), secret-scan PASS, and OSS sterility."""
        import re

        for rdir in (os.path.join(REPO_DIR, "rules"), os.path.join(REPO_DIR, "ru", "rules")):
            for fname in sorted(os.listdir(rdir)):
                if fname.endswith(".md"):
                    fpath = os.path.join(rdir, fname)
                    size_b = os.path.getsize(fpath)
                    self.assertLess(size_b, 24000, f"{fpath} exceeds 24,000 B ({size_b})")
                    if rdir == os.path.join(REPO_DIR, "rules") and fname == "01-orchestration.md":
                        self.assertLessEqual(size_b, 18500, f"EN 01-orchestration.md exceeds 18,500 B ({size_b})")

        v310_files = [
            os.path.join(REPO_DIR, "plugin.json"),
            os.path.join(REPO_DIR, "ru", "plugin.json"),
            os.path.join(REPO_DIR, "pyproject.toml"),
            os.path.join(REPO_DIR, "install.sh"),
            os.path.join(REPO_DIR, "README.md"),
            os.path.join(REPO_DIR, "README.ru.md"),
            os.path.join(REPO_DIR, "ru", "README.md"),
            BUSINESS_CALC_SCRIPT,
        ]
        for prefix in ((), ("ru",)):
            v310_files.extend([
                os.path.join(REPO_DIR, *prefix, "rules", "30-domain-business-rigor.md"),
                os.path.join(REPO_DIR, *prefix, "agents", "business-critic.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-research", "SKILL.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-research", "references", "competitive-and-voc.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-strategy", "SKILL.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-strategy", "references", "unit-economics-and-pnl.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "SKILL.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references", "market-researcher.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references", "finance-modeler.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references", "business-critic.md"),
            ])

        scan_proc = subprocess.run(
            [sys.executable, GIT_GUARD_SCRIPT, "secret-scan", "--repo", REPO_DIR, "--files", *v310_files],
            capture_output=True,
            text=True,
        )
        self.assertEqual(scan_proc.returncode, 0, f"secret-scan failed: {scan_proc.stdout}\n{scan_proc.stderr}")

        leak_patterns = (
            re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+"),
            re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+"),
            re.compile(r"(?:gcr\.io/[a-z0-9-]+|\d{12}\.dkr\.ecr)"),
            re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
        )
        for doc_path in v310_files:
            with open(doc_path, "r", encoding="utf-8") as f:
                doc_text = f.read()
            for pat in leak_patterns:
                m = pat.search(doc_text)
                self.assertIsNone(m, f"Potential OSS leakage '{m.group(0) if m else ''}' in {doc_path}")


class TestV320BusinessSuiteContract(unittest.TestCase):
    """Verify EN + RU v3.2.0 /kit-gtm, /kit-clients, Track 7, 15 /kit-roles presets, business --deep-kb, rule caps, secret-scan & OSS sterility."""

    OSS_LEAK_PATTERNS = (
        re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+"),
        re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+"),
        re.compile(r"(?:gcr\.io/[a-z0-9-]+|\d{12}\.dkr\.ecr)"),
        re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    )

    def _read(self, *parts):
        path = os.path.join(REPO_DIR, *parts)
        self.assertTrue(os.path.isfile(path), f"Missing expected file: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return path, f.read()

    def test_v320_gtm_and_clients_skills_contracts(self):
        """Verify /kit-gtm (+ launch-and-channels.md) and /kit-clients (+ retention-and-qbr.md) across EN + RU."""
        for prefix in ((), ("ru",)):
            gtm_path, gtm_src = self._read(*prefix, "skills", "kit-gtm", "SKILL.md")
            self.assertRegex(gtm_src, r"\A---\r?\n.*?name:\s*kit-gtm\b", gtm_path)
            for token in (
                "ICP",
                "ICE",
                "RICE",
                "MEDDPICC",
                "BANT",
                "business_calc.py",
                "business-critic",
                "NON-BINDING PROPOSAL",
                "gtm-growth-strategist.md",
                "launch-and-channels.md",
            ):
                self.assertIn(token, gtm_src, f"Missing '{token}' in {gtm_path}")
            self._read(*prefix, "skills", "kit-gtm", "references", "launch-and-channels.md")

            cli_path, cli_src = self._read(*prefix, "skills", "kit-clients", "SKILL.md")
            self.assertRegex(cli_src, r"\A---\r?\n.*?name:\s*kit-clients\b", cli_path)
            for token in (
                "TTFV",
                "Account Health",
                "Green",
                "Yellow",
                "Red",
                "QBR",
                "Scope-Guard",
                "Change Order",
                "NDR",
                "business_calc.py",
                "business-critic",
                "NON-BINDING PROPOSAL",
                "client-success-lead.md",
                "retention-and-qbr.md",
            ):
                self.assertIn(token, cli_src, f"Missing '{token}' in {cli_path}")
            self._read(*prefix, "skills", "kit-clients", "references", "retention-and-qbr.md")

    def test_v320_roles_orchestration_and_business_deep_kb_contracts(self):
        """Verify 15 /kit-roles presets, /kit-orchestration Track 7, and /kit-bootstrap business --deep-kb across EN + RU."""
        for prefix, track_token in (((), "Track 7"), (("ru",), "Трек 7")):
            roles_path, roles_src = self._read(*prefix, "skills", "kit-roles", "SKILL.md")
            self.assertIn("15", roles_src, roles_path)
            refs_dir = os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references")
            preset_files = [f for f in os.listdir(refs_dir) if f.endswith(".md")]
            self.assertEqual(len(preset_files), 15, f"Expected 15 presets in {refs_dir}, found {len(preset_files)}")
            for preset in ("gtm-growth-strategist.md", "client-success-lead.md"):
                self.assertIn(preset, roles_src, f"Missing '{preset}' in {roles_path}")
                self._read(*prefix, "skills", "kit-roles", "references", preset)

            orch_path, orch_src = self._read(*prefix, "skills", "kit-orchestration", "SKILL.md")
            self.assertIn(track_token, orch_src, f"Missing '{track_token}' in {orch_path}")
            self.assertIn("track-7-business.md", orch_src, orch_path)
            t7_path, t7_src = self._read(*prefix, "skills", "kit-orchestration", "references", "track-7-business.md")
            for token in ("business-critic", "business_calc.py", "gtm-growth-strategist", "client-success-lead"):
                self.assertIn(token, t7_src, f"Missing '{token}' in {t7_path}")

            boot_path, boot_src = self._read(*prefix, "skills", "kit-bootstrap", "SKILL.md")
            for token in ("workspace_profile", "business-repo", "business-critic"):
                self.assertIn(token, boot_src, f"Missing '{token}' in {boot_path}")
            dkb_path, dkb_src = self._read(*prefix, "skills", "kit-bootstrap", "references", "deep-kb-onboarding.md")
            for token in ("workspace_profile", "business-repo", "business_calc.py"):
                self.assertIn(token, dkb_src, f"Missing '{token}' in {dkb_path}")

    def test_greenfield_and_research_self_subagent_parity(self):
        """Verify EN + RU parity for /kit-research TypeName='self' / model rule and /kit-bootstrap --migrate > --greenfield."""
        for prefix, net_warn, inline_warn, q_phrase, empty_def, fallback_q in (
            (
                (),
                "no network access",
                "8–12 inline `search_web`",
                "answer a few questions",
                "0 source, manifest, or instruction/rule files and no `.git`",
                "only if `ask_question` is unavailable",
            ),
            (
                ("ru",),
                "не имеет доступа к сети",
                "8–12 инлайн-вызовов `search_web`",
                "ответьте на несколько вопросов",
                "0 исходных файлов, манифестов и файлов инструкций/правил и нет `.git`",
                "только если `ask_question` недоступен",
            ),
        ):
            res_path, res_src = self._read(*prefix, "skills", "kit-research", "SKILL.md")
            for token in (
                'TypeName="self"',
                'TypeName="research"',
                net_warn,
                inline_warn,
                'Model="flash"',
                'Model="pro"',
                "flash_lite|flash|pro|inherit",
                "[ESTIMATED]",
                "UNKNOWN — requires primary source verification",
                "[VERIFIED]",
            ):
                self.assertIn(token, res_src, f"Missing '{token}' in {res_path}")

            boot_path, boot_src = self._read(*prefix, "skills", "kit-bootstrap", "SKILL.md")
            for token in (
                "--greenfield",
                'TypeName="self"',
                'TypeName="research"',
                'Model="flash"|"pro"',
                "flash_lite|flash|pro|inherit",
                "disable-model-invocation: true",
                "ask_question",
                q_phrase,
                empty_def,
                fallback_q,
            ):
                self.assertIn(token, boot_src, f"Missing '{token}' in {boot_path}")
            # Verify --migrate precedes --greenfield in Mode Determination (Step 1.4)
            step14 = boot_src.split("### 4.")[1].split("---")[0]
            self.assertLess(step14.index("--migrate"), step14.index("--greenfield"), f"--migrate must precede --greenfield in {boot_path}")

    def test_v320_rule_caps_secret_scan_and_oss_sterility(self):
        """Verify <24,000 B across ALL EN & RU rules (01 <= 18,500 B), secret-scan PASS, and OSS sterility for v3.2.0."""
        import re

        for rdir in (os.path.join(REPO_DIR, "rules"), os.path.join(REPO_DIR, "ru", "rules")):
            for fname in sorted(os.listdir(rdir)):
                if fname.endswith(".md"):
                    fpath = os.path.join(rdir, fname)
                    size_b = os.path.getsize(fpath)
                    self.assertLess(size_b, 24000, f"{fpath} exceeds 24,000 B ({size_b})")
                    if rdir == os.path.join(REPO_DIR, "rules") and fname == "01-orchestration.md":
                        self.assertLessEqual(size_b, 18500, f"EN 01-orchestration.md exceeds 18,500 B ({size_b})")

        v320_files = [
            os.path.join(REPO_DIR, "plugin.json"),
            os.path.join(REPO_DIR, "ru", "plugin.json"),
            os.path.join(REPO_DIR, "pyproject.toml"),
            os.path.join(REPO_DIR, "install.sh"),
            os.path.join(REPO_DIR, "README.md"),
            os.path.join(REPO_DIR, "README.ru.md"),
            os.path.join(REPO_DIR, "ru", "README.md"),
        ]
        for prefix in ((), ("ru",)):
            v320_files.extend([
                os.path.join(REPO_DIR, *prefix, "skills", "kit-gtm", "SKILL.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-gtm", "references", "launch-and-channels.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-clients", "SKILL.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-clients", "references", "retention-and-qbr.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-orchestration", "SKILL.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-orchestration", "references", "track-7-business.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "SKILL.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references", "gtm-growth-strategist.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-roles", "references", "client-success-lead.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-bootstrap", "SKILL.md"),
                os.path.join(REPO_DIR, *prefix, "skills", "kit-bootstrap", "references", "deep-kb-onboarding.md"),
            ])

        scan_proc = subprocess.run(
            [sys.executable, GIT_GUARD_SCRIPT, "secret-scan", "--repo", REPO_DIR, "--files", *v320_files],
            capture_output=True,
            text=True,
        )
        self.assertEqual(scan_proc.returncode, 0, f"secret-scan failed: {scan_proc.stdout}\n{scan_proc.stderr}")

        for doc_path in v320_files:
            with open(doc_path, "r", encoding="utf-8") as f:
                doc_text = f.read()
            for pat in self.OSS_LEAK_PATTERNS:
                m = pat.search(doc_text)
                self.assertIsNone(m, f"Potential OSS leakage '{m.group(0) if m else ''}' in {doc_path}")


class TestLiveSourceFreshnessGateContract(unittest.TestCase):
    """Verify EN + RU parity for the Live-Source & Freshness Gate across all 12 rule, agent, and skill files."""

    def _read(self, *parts):
        path = os.path.join(REPO_DIR, *parts)
        self.assertTrue(os.path.isfile(path), f"Missing expected file: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return path, f.read()

    def test_live_source_freshness_gate_en_ru_parity(self):
        """Assert universal tokens across EN + RU, exact EN/RU anchors, stale-wording removal, and OSS sterility across all 12 pairs."""
        universal_specs = [
            (("rules", "00-core-guardrails.md"), ("Verified Live YYYY-MM-DD", "LIVE_CHECK_REQUIRED", 'TypeName="research"', "UNKNOWN"), ()),
            (("rules", "02-code-debug-and-critic.md"), ("external_contracts_verified", "Verified Live YYYY-MM-DD", "/version", 'TypeName="research"', "LIVE_CHECK_REQUIRED", "UNKNOWN"), ()),
            (("rules", "30-domain-business-rigor.md"), ("<=3m", ">3m", ">12m", ">24m", "Verified Live YYYY-MM-DD", 'TypeName="research"', "LIVE_CHECK_REQUIRED", "UNKNOWN"), (r"v1\s*(?:→|->)\s*v2",)),
            (("agents", "code-critic.md"), ("external_contracts_verified", "Verified Live YYYY-MM-DD", "S1", "HIGH", "BLOCK", "MEDIUM", "WARN"), ()),
            (("agents", "business-critic.md"), (">3m", ">12m", ">24m", "Verified Live YYYY-MM-DD"), (r"v1\s*(?:→|->)\s*v2",)),
            (("skills", "kit-roles", "references", "spec-architect.md"), ("external_contracts_verified", "<=3m", "Verified Live YYYY-MM-DD", "LIVE_CHECK_REQUIRED", "UNKNOWN", 'TypeName="self"', 'TypeName="research"'), (r"v1\s*(?:→|->)\s*v2",)),
            (("skills", "kit-roles", "references", "code-researcher.md"), ("LIVE_CHECK_REQUIRED", 'TypeName="research"', "Verified Live YYYY-MM-DD", "UNKNOWN"), ()),
            (("skills", "kit-roles", "references", "market-researcher.md"), ("<=3m", ">3m", ">12m", ">24m", "Verified Live YYYY-MM-DD", "LIVE_CHECK_REQUIRED", "UNKNOWN", 'TypeName="self"', 'TypeName="research"'), (r"v1\s*(?:→|->)\s*v2",)),
            (("skills", "kit-roles", "references", "business-critic.md"), (">3m", ">12m", ">24m"), ()),
            (("skills", "kit-research", "SKILL.md"), ("<=3m", "12m", "24m", "Verified Live YYYY-MM-DD", "LIVE_CHECK_REQUIRED", "UNKNOWN", 'TypeName="self"', 'TypeName="research"'), (r"v1\s*(?:→|->)\s*v2",)),
            (("skills", "kit-research", "references", "competitive-and-voc.md"), (">3m", ">12m", ">24m"), (r"v1\s*(?:→|->)\s*v2",)),
            (("skills", "kit-brainstorm", "SKILL.md"), ("<=3m", 'TypeName="self"', 'TypeName="research"', "LIVE_CHECK_REQUIRED", "UNKNOWN"), ()),
        ]
        en_exact_specs = [
            (("rules", "00-core-guardrails.md"), ("Live Source Over Training Memory",)),
            (("rules", "02-code-debug-and-critic.md"), ("External API Live-Contract, Dependency & Negative-Contract Pre-Check", "# optional; required when touching external APIs/SDKs")),
            (("rules", "30-domain-business-rigor.md"), ("Product Evolution & Changelog Check",)),
            (("agents", "code-critic.md"), ("External API/SDK Freshness Audit", "missing live-contract verification on `S1` external API diffs")),
            (("agents", "business-critic.md"), ("product-evolution / changelog", "training-weight snapshots")),
            (("skills", "kit-roles", "references", "spec-architect.md"), ("Live External API, SDK & Product-Evolution Verification",)),
            (("skills", "kit-roles", "references", "code-researcher.md"), ("instead of filling gaps from training memory",)),
            (("skills", "kit-roles", "references", "market-researcher.md"), ("Product Evolution & Changelog Check",)),
            (("skills", "kit-roles", "references", "business-critic.md"), ("product-evolution/changelog",)),
            (("skills", "kit-research", "SKILL.md"), ("3-Tier Freshness & Changelog Check", "Product Evolution & Changelog check")),
            (("skills", "kit-research", "references", "competitive-and-voc.md"), ("3-tier freshness", "changelog/product-evolution check")),
            (("skills", "kit-brainstorm", "SKILL.md"), ("verify live external API/SDK/platform constraints",)),
        ]
        ru_exact_specs = [
            (("rules", "02-code-debug-and-critic.md"), ("# опционально; обязательно при работе с внешними API/SDK",)),
        ]
        banned_client_re = re.compile(
            r"\b(?:polymarket|deepview|stakan|chatguard|baileys|symmetry|attestor|sigma|gil-cg|voicetraining|tonlivo)\b",
            re.IGNORECASE,
        )
        old_stale_patterns = (
            re.compile(r">12m`?\s*SaaS pricing/features", re.IGNORECASE),
            re.compile(r">12\s*мес\.`?\s*для цен и фич SaaS", re.IGNORECASE),
        )

        for rel_parts, tokens, regexes in universal_specs:
            for prefix in ((), ("ru",)):
                fpath, src = self._read(*prefix, *rel_parts)
                for tok in tokens:
                    self.assertIn(tok, src, f"Missing '{tok}' in {fpath}")
                for pat in regexes:
                    self.assertRegex(src, pat, f"Missing pattern /{pat}/ in {fpath}")
                self.assertIsNone(banned_client_re.search(src), f"OSS sterility violation in {fpath}")
                for pat in TestV320BusinessSuiteContract.OSS_LEAK_PATTERNS:
                    m = pat.search(src)
                    self.assertIsNone(m, f"Potential OSS leakage '{m.group(0) if m else ''}' in {fpath}")

        for rel_parts, tokens in en_exact_specs:
            fpath, src = self._read(*rel_parts)
            for tok in tokens:
                self.assertIn(tok, src, f"Missing EN anchor '{tok}' in {fpath}")

        for rel_parts, tokens in ru_exact_specs:
            fpath, src = self._read("ru", *rel_parts)
            for tok in tokens:
                self.assertIn(tok, src, f"Missing RU anchor '{tok}' in {fpath}")

        for prefix in ((), ("ru",)):
            fpath, src = self._read(*prefix, "skills", "kit-research", "references", "competitive-and-voc.md")
            for pat in old_stale_patterns:
                self.assertIsNone(pat.search(src), f"Obsolete freshness rule /{pat.pattern}/ still present in {fpath}")


class TestV340VisibleSelfCheckLoopContract(unittest.TestCase):
    """Verify EN + RU Closed-Loop Visible Self-Check contracts and rule byte caps for v3.4.0."""

    def _read(self, *parts):
        path = os.path.join(REPO_DIR, *parts)
        self.assertTrue(os.path.isfile(path), f"Missing expected file: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return path, f.read()

    def test_v340_visible_self_check_loop_contracts(self):
        """Verify EN + RU rules/03, rules/01, and skills/kit-orchestration closed-loop tokens, byte caps, and sterility."""
        r03_tokens = (
            "PASS",
            "N/A",
            "ACTION_REQUIRED",
            "BLOCKED",
            "### Visible Self-Check",
            "### Self-Check Disposition (Cycle k/3)",
            "FIXED",
            "DISMISSED",
            "NEED_WORK",
            "self-check-state.json",
            "max_cycles=3",
            "3/3",
            "Zero-Fix-On-Audit",
            "S1",
            "S2",
            "send_message",
            "post_message",
            "swarm_wait",
            "ask_question",
            "scripts/swarm-stop-guard.py",
            "scripts/stop_guard_checks.py",
        )
        r01_tokens = (
            "Visible Self-Check Loop",
            "PASS",
            "N/A",
            "ACTION_REQUIRED",
            "BLOCKED",
            "03",
            "Zero-Fix-On-Audit",
            "3/3",
            "ask_question",
        )
        orch_tokens = (
            "Visible Self-Check",
            "PASS",
            "N/A",
            "ACTION_REQUIRED",
            "BLOCKED",
            "Cycle k/3",
            "3/3",
            "send_message",
            "post_message",
            "swarm_wait",
            "Zero-Fix-On-Audit",
            "S1",
            "S2",
            "ask_question",
        )

        for prefix, reap_r01, reap_orch in (
            ((), "defer killing participating orchestrator", "Defer orchestrator reap"),
            (("ru",), "не гаси оркестраторов до закрытия", "Откладывай уборку оркестраторов"),
        ):
            r03_path, r03_src = self._read(*prefix, "rules", "03-analytical-forensics.md")
            for tok in r03_tokens:
                self.assertIn(tok, r03_src, f"Missing '{tok}' in {r03_path}")
            if prefix:
                self.assertIn("Ответ по Visible Self-Check", r03_src, f"Missing RU disposition header in {r03_path}")

            r01_path, r01_src = self._read(*prefix, "rules", "01-orchestration.md")
            for tok in r01_tokens:
                self.assertIn(tok, r01_src, f"Missing '{tok}' in {r01_path}")
            self.assertIn(reap_r01, r01_src, f"Missing deferred orchestrator reap rule in {r01_path}")

            orch_path, orch_src = self._read(*prefix, "skills", "kit-orchestration", "SKILL.md")
            for tok in orch_tokens:
                self.assertIn(tok, orch_src, f"Missing '{tok}' in {orch_path}")
            self.assertIn(reap_orch, orch_src, f"Missing deferred orchestrator reap note in {orch_path}")

        for rdir in (os.path.join(REPO_DIR, "rules"), os.path.join(REPO_DIR, "ru", "rules")):
            for fname in sorted(os.listdir(rdir)):
                if fname.endswith(".md"):
                    fpath = os.path.join(rdir, fname)
                    size_b = os.path.getsize(fpath)
                    self.assertLess(size_b, 24000, f"{fpath} exceeds 24,000 B ({size_b})")
                    if rdir == os.path.join(REPO_DIR, "rules") and fname == "01-orchestration.md":
                        self.assertLessEqual(size_b, 18500, f"EN 01-orchestration.md exceeds 18,500 B ({size_b})")

        v340_files = [
            os.path.join(REPO_DIR, "plugin.json"),
            os.path.join(REPO_DIR, "ru", "plugin.json"),
            os.path.join(REPO_DIR, "pyproject.toml"),
            os.path.join(REPO_DIR, "install.sh"),
            os.path.join(REPO_DIR, "README.md"),
            os.path.join(REPO_DIR, "README.ru.md"),
            os.path.join(REPO_DIR, "ru", "README.md"),
            os.path.join(REPO_DIR, "rules", "01-orchestration.md"),
            os.path.join(REPO_DIR, "ru", "rules", "01-orchestration.md"),
            os.path.join(REPO_DIR, "rules", "03-analytical-forensics.md"),
            os.path.join(REPO_DIR, "ru", "rules", "03-analytical-forensics.md"),
            os.path.join(REPO_DIR, "skills", "kit-orchestration", "SKILL.md"),
            os.path.join(REPO_DIR, "ru", "skills", "kit-orchestration", "SKILL.md"),
        ]
        scan_proc = subprocess.run(
            [sys.executable, GIT_GUARD_SCRIPT, "secret-scan", "--repo", REPO_DIR, "--files", *v340_files],
            capture_output=True,
            text=True,
        )
        self.assertEqual(scan_proc.returncode, 0, f"secret-scan failed: {scan_proc.stdout}\n{scan_proc.stderr}")
        for doc_path in v340_files:
            with open(doc_path, "r", encoding="utf-8") as f:
                doc_text = f.read()
            for pat in TestV320BusinessSuiteContract.OSS_LEAK_PATTERNS:
                m = pat.search(doc_text)
                self.assertIsNone(m, f"Potential OSS leakage '{m.group(0) if m else ''}' in {doc_path}")


class TestV410BundledLandscapeContract(unittest.TestCase):
    """Verify v4.1.0 bundled agy-mpm-landscape installer wiring, CLI flags, manifest validity, and OSS sterility."""

    def _isolated_env(self, tmp_dir: str, extra_path: str = None) -> tuple:
        plugins_dir = os.path.join(tmp_dir, "plugins")
        config_dir = os.path.join(tmp_dir, "config")
        env = dict(os.environ)
        env["AGY_PLUGINS_DIR"] = plugins_dir
        env["AGY_CONFIG_DIR"] = config_dir
        env["HOME"] = tmp_dir
        if extra_path is not None:
            env["PATH"] = extra_path
        return plugins_dir, config_dir, env

    def test_v410_auto_install_status_and_uninstall_both_symlinks(self):
        """(1, 3, 4) ./install.sh auto-symlinks both agy-mpm-core and agy-mpm-landscape; --status reports Landscape; --uninstall removes both."""
        landscape_src = os.path.realpath(os.path.join(REPO_DIR, "companions", "landscape"))
        self.assertTrue(os.path.isfile(os.path.join(landscape_src, "plugin.json")))

        with tempfile.TemporaryDirectory() as tmp_dir:
            plugins_dir, _config_dir, env = self._isolated_env(tmp_dir)
            p = subprocess.run([INSTALL_SCRIPT, "--lang", "en", "--python", sys.executable], capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("Restart Antigravity App once", p.stdout)

            core_link = os.path.join(plugins_dir, "agy-mpm-core")
            landscape_link = os.path.join(plugins_dir, "agy-mpm-landscape")
            self.assertTrue(os.path.islink(core_link))
            self.assertTrue(os.path.islink(landscape_link))
            self.assertEqual(os.path.realpath(core_link), os.path.realpath(REPO_DIR))
            self.assertEqual(os.path.realpath(landscape_link), landscape_src)

            p_stat = subprocess.run([INSTALL_SCRIPT, "--status"], capture_output=True, text=True, env=env)
            self.assertEqual(p_stat.returncode, 0, p_stat.stderr)
            self.assertIn("Landscape   : INSTALLED", p_stat.stdout)
            self.assertIn("Node.js", p_stat.stdout)

            p_un = subprocess.run([INSTALL_SCRIPT, "--uninstall"], capture_output=True, text=True, env=env)
            self.assertEqual(p_un.returncode, 0, p_un.stderr)
            self.assertFalse(os.path.lexists(core_link))
            self.assertFalse(os.path.lexists(landscape_link))
            self.assertIn("Removed companion symlink:", p_un.stdout)

    @unittest.skipIf(os.environ.get("AGY_MPM_SKIP_DOCTOR_TESTS") == "1", "Avoid recursive doctor test execution")
    def test_v410_no_landscape_flag_and_doctor_without_node(self):
        """(2, 3) --no-landscape skips agy-mpm-landscape symlink; --doctor skips node tests cleanly when node is absent."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            plugins_dir, _config_dir, env = self._isolated_env(tmp_dir)
            p = subprocess.run(
                [INSTALL_SCRIPT, "--lang", "en", "--python", sys.executable, "--no-landscape"],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(p.returncode, 0, p.stderr)

            core_link = os.path.join(plugins_dir, "agy-mpm-core")
            landscape_link = os.path.join(plugins_dir, "agy-mpm-landscape")
            self.assertTrue(os.path.islink(core_link))
            self.assertFalse(os.path.lexists(landscape_link))

            p_stat = subprocess.run([INSTALL_SCRIPT, "--status"], capture_output=True, text=True, env=env)
            self.assertEqual(p_stat.returncode, 0, p_stat.stderr)
            self.assertIn("Landscape   : NOT INSTALLED", p_stat.stdout)

            # Doctor with minimal PATH lacking node (system /bin and /usr/bin minus any 'node') must pass and report SKIPPED
            bin_dir = os.path.join(tmp_dir, "bin")
            os.makedirs(bin_dir, exist_ok=True)
            for sys_dir in ("/bin", "/usr/bin"):
                if os.path.isdir(sys_dir):
                    for entry in os.listdir(sys_dir):
                        if entry == "node":
                            continue
                        src_exe = os.path.join(sys_dir, entry)
                        dst_exe = os.path.join(bin_dir, entry)
                        if not os.path.exists(dst_exe) and os.access(src_exe, os.X_OK):
                            os.symlink(src_exe, dst_exe)
            doc_env = dict(env)
            doc_env["PATH"] = bin_dir
            doc_env["AGY_MPM_SKIP_DOCTOR_TESTS"] = "1"
            p_doc = subprocess.run([INSTALL_SCRIPT, "--doctor"], capture_output=True, text=True, env=doc_env)
            self.assertEqual(p_doc.returncode, 0, p_doc.stderr)
            self.assertIn("Companion Plugin (agy-mpm-landscape)", p_doc.stdout)
            self.assertIn("Node.js       : NOT FOUND", p_doc.stdout)
            self.assertIn("Landscape Test: SKIPPED (Node.js not installed)", p_doc.stdout)

    def test_v410_non_symlink_landscape_preserved_without_force_and_backed_up_with_force(self):
        """(5) Existing non-symlink agy-mpm-landscape directory warns and stays intact without --force, and backs up with --force."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            plugins_dir, _config_dir, env = self._isolated_env(tmp_dir)
            landscape_link = os.path.join(plugins_dir, "agy-mpm-landscape")
            os.makedirs(landscape_link, exist_ok=True)
            sentinel_file = os.path.join(landscape_link, "custom.txt")
            with open(sentinel_file, "w", encoding="utf-8") as f:
                f.write("keep-me\n")

            p = subprocess.run([INSTALL_SCRIPT, "--lang", "en", "--python", sys.executable], capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(os.path.islink(os.path.join(plugins_dir, "agy-mpm-core")))
            self.assertFalse(os.path.islink(landscape_link))
            self.assertTrue(os.path.isfile(sentinel_file))
            self.assertIn("skipping agy-mpm-landscape install", p.stderr)

            p_stat = subprocess.run([INSTALL_SCRIPT, "--status"], capture_output=True, text=True, env=env)
            self.assertEqual(p_stat.returncode, 0, p_stat.stderr)
            self.assertIn("Landscape   : NON-SYMLINK", p_stat.stdout)

            # --uninstall must leave non-symlink landscape untouched with a note
            p_un = subprocess.run([INSTALL_SCRIPT, "--uninstall"], capture_output=True, text=True, env=env)
            self.assertEqual(p_un.returncode, 0, p_un.stderr)
            self.assertTrue(os.path.isfile(sentinel_file))
            self.assertIn("Leaving non-symlink companion path untouched:", p_un.stdout)

            # Re-install with --force backs up non-symlink directory and replaces with symlink
            p_force = subprocess.run(
                [INSTALL_SCRIPT, "--lang", "en", "--python", sys.executable, "--force"],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(p_force.returncode, 0, p_force.stderr)
            self.assertTrue(os.path.islink(landscape_link))
            backups = [name for name in os.listdir(plugins_dir) if name.startswith("agy-mpm-landscape.bak.")]
            self.assertEqual(len(backups), 1, f"Expected 1 backup dir, got: {backups}")
            self.assertTrue(os.path.isfile(os.path.join(plugins_dir, backups[0], "custom.txt")))

    def test_v410_landscape_manifest_and_oss_sterility(self):
        """(6) companions/landscape/plugin.json is valid and release files pass secret-scan & OSS sterility checks."""
        manifest_path = os.path.join(REPO_DIR, "companions", "landscape", "plugin.json")
        self.assertTrue(os.path.isfile(manifest_path))
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        self.assertEqual(manifest.get("name"), "agy-mpm-landscape")
        self.assertTrue(manifest.get("version"))
        self.assertTrue(manifest.get("description"))
        self.assertTrue(manifest.get("logo"))
        self.assertTrue(os.path.isfile(os.path.join(REPO_DIR, "companions", "landscape", manifest["logo"])))

        landscape_root = os.path.join(REPO_DIR, "companions", "landscape")
        landscape_files = []
        for root, dirs, files in os.walk(landscape_root):
            dirs[:] = sorted(d for d in dirs if d != "node_modules")
            for fname in sorted(files):
                landscape_files.append(os.path.join(root, fname))
        self.assertGreater(len(landscape_files), 0)

        checked_files = [
            *landscape_files,
            os.path.join(REPO_DIR, "plugin.json"),
            os.path.join(REPO_DIR, "ru", "plugin.json"),
            os.path.join(REPO_DIR, "pyproject.toml"),
            os.path.join(REPO_DIR, "install.sh"),
            os.path.join(REPO_DIR, "README.md"),
            os.path.join(REPO_DIR, "README.ru.md"),
            os.path.join(REPO_DIR, "ru", "README.md"),
        ]
        scan_proc = subprocess.run(
            [sys.executable, GIT_GUARD_SCRIPT, "secret-scan", "--repo", REPO_DIR, "--files", *checked_files],
            capture_output=True,
            text=True,
        )
        self.assertEqual(scan_proc.returncode, 0, f"secret-scan failed: {scan_proc.stdout}\n{scan_proc.stderr}")
        for doc_path in checked_files:
            with open(doc_path, "r", encoding="utf-8") as f:
                doc_text = f.read()
            for pat in TestV320BusinessSuiteContract.OSS_LEAK_PATTERNS:
                m = pat.search(doc_text)
                self.assertIsNone(m, f"Potential OSS leakage '{m.group(0) if m else ''}' in {doc_path}")


class TestV420BugReportContract(unittest.TestCase):
    """Verify v4.2.0 /kit-bugreport skill, rules/00 pointers, issue template, packer/worker structure, caps & sterility."""

    WORKER_URL_RE = re.compile(r"https?://[^\s\"'`<>()\[\],;]*\.workers\.dev[^\s\"'`<>()\[\],;]*", re.IGNORECASE)
    OFFICIAL_WORKER_HOST = "gemini-mpm-bugreport-worker.icehive.workers.dev"

    def _assert_only_official_worker_urls(self, text, path):
        for match in self.WORKER_URL_RE.finditer(text):
            raw_url = match.group(0)
            try:
                parsed = urllib.parse.urlsplit(raw_url)
                port = parsed.port
            except ValueError as exc:
                self.fail(f"Malformed workers.dev URL '{raw_url}' in {path}: {exc}")
            self.assertEqual(parsed.scheme.lower(), "https", f"Non-https workers.dev URL '{raw_url}' in {path}")
            self.assertIsNone(parsed.username, f"Userinfo in workers.dev URL '{raw_url}' in {path}")
            self.assertIsNone(parsed.password, f"Password in workers.dev URL '{raw_url}' in {path}")
            self.assertIsNone(port, f"Custom port in workers.dev URL '{raw_url}' in {path}")
            self.assertEqual(
                (parsed.hostname or "").lower(),
                self.OFFICIAL_WORKER_HOST,
                f"Unauthorized/fake workers.dev URL '{raw_url}' found in {path}",
            )

    def _read(self, *parts):
        path = os.path.join(REPO_DIR, *parts)
        self.assertTrue(os.path.isfile(path), f"Missing expected file: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return path, f.read()

    def test_v420_bugreport_skills_rules_and_template_contracts(self):
        """EN+RU /kit-bugreport skills, rules/00 pointers, .github/ISSUE_TEMPLATE/bug_report.yml, byte caps & zero fake URLs."""
        required_skill_tokens = (
            "name: kit-bugreport",
            "mpm-bugreport.py",
            "--input",
            "--out",
            "--send-worker",
            "--github-url",
            "--gh-issue",
            "--copy",
            "--confirmed",
            "--copy --confirmed",
            "title",
            "structural_trace",
            "AGY_MPM_BUGREPORT_URL",
            "100%",
            "transcript.jsonl",
            "gemini-mpm",
            "80%",
            "stream interrupted",
            "install.sh",
            "guard_*.py",
            "*_guard*.py",
            "destructive-cmd-guard.py",
            "swarm-stop-guard.py",
            "mpm-live-watch.py",
            "business_calc.py",
            "wiki_sync_workflow.py",
            "rules/00..30",
            "skills/kit-*",
            "agents/*",
            "suspected",
            "confirmed",
            "3/3",
            "ERROR_LOOP",
            "NO_WRITE_TILT",
            "/kit-bootstrap",
            "/kit-wiki-sync",
        )
        for prefix in ((), ("ru",)):
            skill_path, skill_src = self._read(*prefix, "skills", "kit-bugreport", "SKILL.md")
            self.assertRegex(skill_src, r"\A---\r?\n.*?name:\s*kit-bugreport\b", skill_path)
            for tok in required_skill_tokens:
                self.assertIn(tok, skill_src, f"Missing '{tok}' in {skill_path}")
            triggers_start = "## Триггеры и строгие анти-триггеры" if prefix else "## Triggers & Strict Anti-Triggers"
            triggers_end = "## Строгий 2-шаговый процесс" if prefix else "## Strict 2-Step Workflow"
            self.assertIn(triggers_start, skill_src, f"Missing '{triggers_start}' in {skill_path}")
            self.assertIn(triggers_end, skill_src, f"Missing '{triggers_end}' in {skill_path}")
            triggers_slice = skill_src.split(triggers_start, 1)[1].split(triggers_end, 1)[0]
            skill_slice_tokens = (
                "код приложения" if prefix else "application code",
                ".agents/rules/*",
                "Antigravity",
                "беспочвенных догадках" if prefix else "ungrounded speculation",
                "ожидаемой блокировке гарда" if prefix else "expected guard block",
                "*_guard*.py",
            )
            for tok in skill_slice_tokens:
                self.assertIn(tok, triggers_slice, f"Missing '{tok}' in Triggers section of {skill_path}")
            self.assertIsNone(
                re.search(r"`trace`|[\"']trace[\"']", skill_src),
                f"Bare draft JSON key 'trace' found in {skill_path}; use 'structural_trace'",
            )
            self._assert_only_official_worker_urls(skill_src, skill_path)

            r00_path, r00_src = self._read(*prefix, "rules", "00-core-guardrails.md")
            row_lead = "| **Предложение баг-репорта (`/kit-bugreport`)**" if prefix else "| **Plugin Bug-Report Offer (`/kit-bugreport`)**"
            matching_rows = [line for line in r00_src.splitlines() if line.startswith(row_lead)]
            self.assertEqual(len(matching_rows), 1, f"Expected 1 '{row_lead}' row in {r00_path}")
            r00_row = matching_rows[0]
            r00_tokens = (
                "/kit-bugreport",
                "gemini-mpm",
                "Landscape",
                "80%",
                "stream interrupted",
                "Antigravity",
                "код приложения пользователя" if prefix else "user app code",
                ".agents/rules/*",
                "/kit-bootstrap",
                "/kit-wiki-sync",
                "ложный или пропущенный" if prefix else "misfired/missed",
                "рантайм-потока" if prefix else "runtime-flow investigation",
                "штатные блокировки гардов" if prefix else "expected guard blocks",
            )
            for tok in r00_tokens:
                self.assertIn(tok, r00_row, f"Missing '{tok}' in bug-report row of {r00_path}")

        tpl_path, tpl_src = self._read(".github", "ISSUE_TEMPLATE", "bug_report.yml")
        for tok in (
            "name:",
            "description:",
            "labels:",
            "bug",
            "id: component",
            "id: version",
            "id: environment",
            "id: summary",
            "id: expected_actual",
            "id: repro_steps",
            "id: structural_trace",
            "id: privacy_confirm",
            "required: true",
            "100%",
        ):
            self.assertIn(tok, tpl_src, f"Missing '{tok}' in {tpl_path}")
        self.assertIsNone(self.WORKER_URL_RE.search(tpl_src), f"Fake workers.dev URL found in {tpl_path}")

        for spoof in (
            f"https://{self.OFFICIAL_WORKER_HOST}.evil.com/v1/report",
            f"https://{self.OFFICIAL_WORKER_HOST}-evil.com/v1/report",
            f"https://{self.OFFICIAL_WORKER_HOST}@evil.com/v1/report",
            f"https://{self.OFFICIAL_WORKER_HOST}:8443/v1/report",
            f"https://evil.{self.OFFICIAL_WORKER_HOST}/v1/report",
            "https://a.b.c.workers.dev/v1/report",
            "http://evil.icehive.workers.dev/v1/report",
        ):
            with self.assertRaises(AssertionError, msg=f"Expected rejection for spoof: {spoof}"):
                self._assert_only_official_worker_urls(spoof, "<spoof-vector>")

        for rdir in (os.path.join(REPO_DIR, "rules"), os.path.join(REPO_DIR, "ru", "rules")):
            for fname in sorted(os.listdir(rdir)):
                if fname.endswith(".md"):
                    fpath = os.path.join(rdir, fname)
                    size_b = os.path.getsize(fpath)
                    self.assertLess(size_b, 24000, f"{fpath} exceeds 24,000 B ({size_b})")
                    if rdir == os.path.join(REPO_DIR, "rules") and fname == "01-orchestration.md":
                        self.assertLessEqual(size_b, 18500, f"EN 01-orchestration.md exceeds 18,500 B ({size_b})")

    def test_v420_bugreport_packer_worker_and_oss_sterility(self):
        """scripts/mpm-bugreport.py & companions/bugreport-worker/ exist, hold zero secrets, and release docs stay OSS-sterile."""
        packer_path = os.path.join(REPO_DIR, "scripts", "mpm-bugreport.py")
        self.assertTrue(os.path.isfile(packer_path), f"Missing packer script: {packer_path}")

        worker_root = os.path.join(REPO_DIR, "companions", "bugreport-worker")
        self.assertTrue(os.path.isdir(worker_root), f"Missing worker directory: {worker_root}")
        self.assertTrue(
            os.path.isfile(os.path.join(worker_root, "wrangler.toml"))
            or os.path.isfile(os.path.join(worker_root, "wrangler.jsonc")),
            "Missing wrangler.toml/wrangler.jsonc in companions/bugreport-worker/",
        )
        self.assertTrue(os.path.isfile(os.path.join(worker_root, "package.json")), "Missing package.json in companions/bugreport-worker/")
        self.assertTrue(os.path.isfile(os.path.join(worker_root, "README.md")), "Missing README.md in companions/bugreport-worker/")
        worker_src_dir = os.path.join(worker_root, "src")
        self.assertTrue(os.path.isdir(worker_src_dir), "Missing src/ in companions/bugreport-worker/")
        self.assertTrue(any(f.endswith((".js", ".mjs", ".ts")) for f in os.listdir(worker_src_dir)), "Missing Worker source file in src/")

        worker_files = []
        non_test_worker_files = []
        for root, dirs, files in os.walk(worker_root):
            dirs[:] = sorted(d for d in dirs if d != "node_modules")
            rel_root = os.path.relpath(root, worker_root)
            in_tests = rel_root == "tests" or rel_root.startswith("tests" + os.sep)
            for fname in sorted(files):
                fpath = os.path.join(root, fname)
                worker_files.append(fpath)
                if not in_tests:
                    non_test_worker_files.append(fpath)
        self.assertGreater(len(worker_files), 0)

        release_docs = [
            os.path.join(REPO_DIR, "skills", "kit-bugreport", "SKILL.md"),
            os.path.join(REPO_DIR, "ru", "skills", "kit-bugreport", "SKILL.md"),
            os.path.join(REPO_DIR, "rules", "00-core-guardrails.md"),
            os.path.join(REPO_DIR, "ru", "rules", "00-core-guardrails.md"),
            os.path.join(REPO_DIR, ".github", "ISSUE_TEMPLATE", "bug_report.yml"),
            os.path.join(REPO_DIR, "plugin.json"),
            os.path.join(REPO_DIR, "ru", "plugin.json"),
            os.path.join(REPO_DIR, "pyproject.toml"),
            os.path.join(REPO_DIR, "install.sh"),
            os.path.join(REPO_DIR, "README.md"),
            os.path.join(REPO_DIR, "README.ru.md"),
            os.path.join(REPO_DIR, "ru", "README.md"),
        ]
        scan_files = [packer_path, *worker_files, *release_docs]
        scan_proc = subprocess.run(
            [sys.executable, GIT_GUARD_SCRIPT, "secret-scan", "--repo", REPO_DIR, "--files", *scan_files],
            capture_output=True,
            text=True,
        )
        self.assertEqual(scan_proc.returncode, 0, f"secret-scan failed: {scan_proc.stdout}\n{scan_proc.stderr}")

        with open(packer_path, "r", encoding="utf-8") as f:
            self._assert_only_official_worker_urls(f.read(), packer_path)

        worker_file_set = set(worker_files)
        for doc_path in (*release_docs, *worker_files):
            with open(doc_path, "r", encoding="utf-8") as f:
                doc_text = f.read()
            if doc_path in worker_file_set or doc_path.endswith(os.path.join("ISSUE_TEMPLATE", "bug_report.yml")):
                self.assertIsNone(self.WORKER_URL_RE.search(doc_text), f"Live/fake workers.dev URL found in {doc_path}")
            else:
                self._assert_only_official_worker_urls(doc_text, doc_path)

        for doc_path in (*release_docs, *non_test_worker_files):
            with open(doc_path, "r", encoding="utf-8") as f:
                doc_text = f.read()
            for pat in TestV320BusinessSuiteContract.OSS_LEAK_PATTERNS:
                m = pat.search(doc_text)
                self.assertIsNone(m, f"Potential OSS leakage '{m.group(0) if m else ''}' in {doc_path}")


class TestV430ReviewTrailersContract(unittest.TestCase):
    """Verify v4.4.0 reviewer-only trailer opt-in, local audit log rules, byte caps, and version parity."""

    def _read(self, *parts):
        path = os.path.join(REPO_DIR, *parts)
        self.assertTrue(os.path.isfile(path), f"Missing expected file: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return path, f.read()

    def test_v430_review_trailer_rules_and_byte_caps(self):
        for prefix in ((), ("ru",)):
            ban_tok = "maker/исполнителя" if prefix else "maker/implementer"
            never_tok = "НИКОГДА" if prefix else "NEVER"
            ask_tok = "спроси" if prefix else "ask the user once"
            for rel_rule in ("00-core-guardrails.md", "02-code-debug-and-critic.md"):
                path, src = self._read(*prefix, "rules", rel_rule)
                for tok in (
                    "Reviewed-By-Model",
                    "Review-Verdict",
                    "review-trailer",
                    "review-config",
                    "review-log",
                    ".agents/mpm-config.json",
                    ".agents/audit/review-log.jsonl",
                    ask_tok,
                    ban_tok,
                    never_tok,
                ):
                    self.assertIn(tok, src, f"Missing '{tok}' in {path}")
        for rdir in (os.path.join(REPO_DIR, "rules"), os.path.join(REPO_DIR, "ru", "rules")):
            for fname in sorted(os.listdir(rdir)):
                if fname.endswith(".md"):
                    fpath = os.path.join(rdir, fname)
                    size_b = os.path.getsize(fpath)
                    self.assertLess(size_b, 24000, f"{fpath} exceeds 24,000 B ({size_b})")
                    if rdir == os.path.join(REPO_DIR, "rules") and fname == "01-orchestration.md":
                        self.assertLessEqual(size_b, 18500, f"EN 01-orchestration.md exceeds 18,500 B ({size_b})")

    def test_v430_version_and_changelog_parity(self):
        expected = "4.4.1"
        for manifest in (("plugin.json",), ("ru", "plugin.json")):
            path, src = self._read(*manifest)
            self.assertEqual(json.loads(src).get("version"), expected, path)
        _, pyproject = self._read("pyproject.toml")
        self.assertIn(f'version = "{expected}"', pyproject)
        install_path, install_src = self._read("install.sh")
        self.assertIn(f"v{expected}", install_src, install_path)
        self.assertNotIn("v4.3.0", install_src, f"Stale v4.3.0 found in {install_path}")
        self.assertNotIn("v4.4.0", install_src, f"Stale v4.4.0 found in {install_path}")
        for rel in (("README.md",), ("README.ru.md",), ("ru", "README.md")):
            path, src = self._read(*rel)
            self.assertIn(f"v{expected}", src, path)
            self.assertNotIn("v4.2.2", src, f"Stale v4.2.2 found in {path}")
            self.assertLess(src.index("### `v4.4.0`"), src.index("### `v4.3.0`"), path)


if __name__ == "__main__":
    unittest.main()
