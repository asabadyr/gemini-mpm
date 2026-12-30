#!/usr/bin/env python3
"""Targeted S1 regression and false-positive tests for Package A guard fixes."""

import ast
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS_DIR = os.path.join(REPO_DIR, "scripts")
GUARD_SCRIPT = os.path.join(SCRIPTS_DIR, "destructive-cmd-guard.py")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import shell_guard  # noqa: E402
import python_inline_guard  # noqa: E402


def _assert_ast_budget(tc: unittest.TestCase, script_path: str, allowed_local: set) -> None:
    """Assert script is <550 LOC, stdlib+allowed_local only, and every fn obeys LOC<=50/CC<=15/depth<=4."""
    with open(script_path, "r", encoding="utf-8") as f:
        src = f.read()
    tc.assertLess(len(src.splitlines()), 550, f"{script_path} LOC={len(src.splitlines())}")
    tree = ast.parse(src)
    stdlib_names = set(getattr(sys, "stdlib_module_names", None) or (
        "ast", "json", "os", "pathlib", "re", "sys", "tempfile", "types", "typing",
    ))
    allowed_modules = stdlib_names | set(allowed_local)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                tc.assertIn(alias.name.split(".")[0], allowed_modules, script_path)
        elif isinstance(node, ast.ImportFrom) and node.module:
            tc.assertIn(node.module.split(".")[0], allowed_modules, script_path)

    branch_types = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.IfExp)
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        fn_loc = (node.end_lineno or node.lineno) - node.lineno + 1
        cc = 1
        for sub in ast.walk(node):
            if isinstance(sub, branch_types):
                cc += 1
            elif isinstance(sub, ast.BoolOp):
                cc += len(sub.values) - 1

        def _max_d(n: ast.AST, d: int = 0) -> int:
            best = d
            for ch in ast.iter_child_nodes(n):
                nd = d + 1 if isinstance(ch, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With)) else d
                best = max(best, _max_d(ch, nd))
            return best

        depth = _max_d(node)
        tc.assertLessEqual(fn_loc, 50, f"{script_path}:{node.name} LOC={fn_loc}")
        tc.assertLessEqual(cc, 15, f"{script_path}:{node.name} CC={cc}")
        tc.assertLessEqual(depth, 4, f"{script_path}:{node.name} depth={depth}")


class GuardFpFixesTest(unittest.TestCase):
    """Tests for literal scratch vars, trap EXIT unwinding, backtick quoting, and AST Python guard."""

    def run_guard(self, cmd_line: str, artifact_dir: str = "", transcript_path: str = "", cwd: str = "/opt/repo", env: dict = None) -> dict:
        payload = {
            "hookEventName": "PreToolUse",
            "cwd": cwd,
            "artifactDirectoryPath": artifact_dir,
            "transcriptPath": transcript_path,
            "toolCall": {"name": "run_command", "args": {"CommandLine": cmd_line}},
        }
        proc = subprocess.run(
            [sys.executable, GUARD_SCRIPT, "--lang", "en"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_literal_scratch_dir_var_allow_and_bypasses_blocked(self):
        with tempfile.TemporaryDirectory() as base:
            brain = os.path.join(base, "brain")
            art = os.path.join(brain, "11111111-1111-1111-1111-111111111111")
            art_scratch = os.path.join(art, "scratch")
            shared_scratch = os.path.join(base, "scratch")
            sibling_scratch = os.path.join(brain, "22222222-2222-2222-2222-222222222222", "scratch")
            study_dir = os.path.join(shared_scratch, "gex-0dte-weekly-study")
            sib_study = os.path.join(sibling_scratch, "sib-study")
            outside_dir = os.path.join(base, "repo")
            for p in (study_dir, art_scratch, sib_study, outside_dir):
                os.makedirs(p, exist_ok=True)
            escape_link = os.path.join(shared_scratch, "escape_link")
            root_link = os.path.join(shared_scratch, "root_link")
            os.symlink(REPO_DIR, escape_link)
            os.symlink(shared_scratch, root_link)

            safe_cmds = [
                f'OUT_DIR="{study_dir}" && cat << \'EOF\' > "$OUT_DIR/probe.py"\nprint(1)\nEOF\nrm -f "${{OUT_DIR:?}}/probe.py"',
                f'OUT_DIR="{art_scratch}/sub" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{sib_study}" && rm -f "$OUT_DIR/out.json"',
                f'OUT_DIR="{study_dir}/" && rm -f "$OUT_DIR/window_b_raw.b64"',
            ]
            for cmd in safe_cmds:
                with self.subTest(safe=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art).get("decision"), "allow")

            blocked_cmds = [
                # R2-03/R2-04 fail-closed: kubectl exec and python3 -c are untrusted before rm -f on literal OUT_DIR.
                f'OUT_DIR="{study_dir}" && kubectl exec pod -- python3 - < "$OUT_DIR/a.py" > "$OUT_DIR/window_b_raw.b64" && python3 -c \'print("ok")\' && rm -f "$OUT_DIR/window_b_raw.b64"',
                f'OUT_DIR="{shared_scratch}" && rm -f "$OUT_DIR/x"',
                f'OUT_DIR="{art}" && rm -f "$OUT_DIR/x"',
                f'OUT_DIR="{art_scratch}" && rm -f "$OUT_DIR/x"',
                f'OUT_DIR="{study_dir}" && rm -rf "$OUT_DIR/../../etc"',
                f'OUT_DIR="{study_dir}" && rm -f $OUT_DIR/file.txt',
                f'OUT_DIR="{study_dir}" && rm -f \'$OUT_DIR/file.txt\'',
                f'OUT_DIR="{study_dir}" && OUT_DIR="/etc" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{study_dir}"; rm -f "$OUT_DIR/file.txt"',
                f'OUT_DIR="{escape_link}" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{escape_link}/sub" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{root_link}" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{REPO_DIR}/sub" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{study_dir}/../other" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{study_dir}/*" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{study_dir}/$USER" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{study_dir}/`id`" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{study_dir} space" && rm -rf "$OUT_DIR"',
                'OUT_DIR="~/scratch/sub" && rm -rf "$OUT_DIR"',
                f'OUT_DIR="{study_dir}" || rm -rf "$OUT_DIR"',
                f'export -n OUT_DIR="{study_dir}" && rm -rf "$OUT_DIR"',
                f'OUT_DIR[0]="{study_dir}" && rm -rf "$OUT_DIR"',
                f'OUT_DIR+="{study_dir}" && rm -rf "$OUT_DIR"',
                f'! OUT_DIR="{study_dir}" && rm -rf "$OUT_DIR"',
            ]
            for cmd in blocked_cmds:
                with self.subTest(blocked=cmd):
                    self.assertIn(self.run_guard(cmd, artifact_dir=art).get("decision"), ("force_ask", "deny"))

            # Verify sibling scratch exact root, symlink to sibling scratch root, and outside lexical symlink
            fake_brain = "/fake_home/.gemini/antigravity/brain"
            fake_scratch = "/fake_home/.gemini/antigravity/scratch"
            fake_sib_root = f"{fake_brain}/22222222-2222-2222-2222-222222222222/scratch"
            self.assertEqual(shell_guard.evaluate_command_line(f'OUT_DIR="{fake_sib_root}/ok" && rm -rf "$OUT_DIR"', "/opt/repo", [fake_scratch], fake_brain), (None, None))
            self.assertEqual(shell_guard.evaluate_command_line(f'OUT_DIR="{fake_sib_root}" && rm -rf "$OUT_DIR"', "/opt/repo", [fake_scratch], fake_brain)[0], "force_ask")
            self.assertEqual(shell_guard.evaluate_command_line(f'OUT_DIR="{fake_scratch}" && rm -rf "$OUT_DIR"', "/opt/repo", [fake_scratch], fake_brain)[0], "force_ask")
            from unittest import mock
            with mock.patch("tmpdir_guard.os.path.realpath", side_effect=lambda p: fake_sib_root if p == f"{fake_scratch}/sib_root_link" else (f"{fake_scratch}/study" if p == "/opt/repo/link_to_study" else p)):
                self.assertEqual(shell_guard.evaluate_command_line(f'OUT_DIR="{fake_scratch}/sib_root_link" && rm -rf "$OUT_DIR"', "/opt/repo", [fake_scratch], fake_brain)[0], "force_ask")
                self.assertEqual(shell_guard.evaluate_command_line('OUT_DIR="/opt/repo/link_to_study" && rm -rf "$OUT_DIR"', "/opt/repo", [fake_scratch], fake_brain)[0], "force_ask")

    def test_trap_exit_safe_cleanup_and_toctou_blocks(self):
        safe_cmds = [
            "TMPD=$(mktemp -d /tmp/tonlivo-pkg-verify.XXXXXX) && trap 'rm -rf \"$TMPD\"' EXIT && ls \"$TMPD\"",
            "TMPD=$(mktemp -d /tmp/tonlivo-pkg-verify.XXXXXX) && trap 'rm -rf \"$TMPD\"' EXIT INT TERM && touch \"$TMPD/ok\"",
            'TMPD=$(mktemp -d) && trap "rm -rf \\"$TMPD\\"" EXIT && rm -f "$TMPD/tmp"',
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD/sub\"' EXIT; echo hi",
            "TMPD=\"/tmp/literal_trap_probe\" && trap 'rm -rf \"$TMPD\"' EXIT && echo ok",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && TMPD=\"$TMPD\" echo ok",
            "TMPD=$(mktemp -d) && trap 'echo \"done $TMPD\"' EXIT && TMPD=/etc",
            "trap -p",
            "trap -p EXIT",
            "trap -l",
            "trap - EXIT",
            "trap '' EXIT",
            "trap 0 EXIT",
            "trap -- '-p' EXIT",
        ]
        for cmd in safe_cmds:
            with self.subTest(safe=cmd):
                self.assertEqual(self.run_guard(cmd).get("decision"), "allow")

        blocked_cmds = [
            ("trap 'rm -rf /etc' EXIT", "force_ask"),
            ("trap 'rm -rf /' EXIT", "deny"),
            ("trap 'rm -rf \"$UNKNOWN\"' EXIT", "force_ask"),
            ("trap 'git clean -fd' EXIT", "deny"),
            ("trap -- 'rm -rf /' EXIT", "deny"),
            ("trap 'rm -rf /' -p", "deny"),
            ("trap -z 'echo ok' EXIT", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && TMPD=/etc", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT; TMPD=/", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && TMPD=/tmp/other", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && unset TMPD", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && unset TMPD && TMPD=$(mktemp -d)", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && read TMPD", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && printf -v TMPD /etc", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && (( TMPD++ ))", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && eval 'x=1'", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && IFS=:", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && env TMPD=/etc echo hi", "force_ask"),
            ("TMPD=$(mktemp -d) && trap \"rm -rf $TMPD\" EXIT", "force_ask"),
            ("trap 'rm -rf \"$TMPD\"' EXIT && TMPD=$(mktemp -d)", "force_ask"),
            ("trap \"trap 'trap \\\"trap \\\\\\\"trap \\\\\\\\\\\\\\\"echo hi\\\\\\\\\\\\\\\" EXIT\\\\\\\" EXIT\\\" EXIT' EXIT\" EXIT", "force_ask"),
            ("bash -c \"trap 'rm -rf /' EXIT\"", "deny"),
            ("builtin trap 'rm -rf /etc' EXIT", "force_ask"),
            ("TMPD=$(mktemp -d) && trap 'cat <<EOF > /etc/x\nhi\nEOF' EXIT", "force_ask"),
        ]
        for cmd, expected in blocked_cmds:
            with self.subTest(blocked=cmd):
                self.assertEqual(self.run_guard(cmd).get("decision"), expected)

    def test_backticks_escaped_allowed_unescaped_blocked(self):
        safe_cmds = [
            r'SYM=$(ls -d ~/.cargo/registry/src/*/symphonia-0.6.1 | head -n 1); cat "$SYM/README.md" | grep -A 50 "\`\`\`rust" | head -n 55',
            r'grep -A 50 "\`\`\`rust" README.md',
            r'grep -n "\`" README.md',
            r'echo "foo \`bar" && echo ok',
            r'X="$(grep -A 50 "\`\`\`rust" README.md)"',
            r'TMPD=$(mktemp -d /tmp/foo.XXXXXX) && grep "\`\`\`rust" "$TMPD/a" && rm -rf "$TMPD"',
            "grep -A 50 '```rust' README.md",
            r'echo "\`rm -rf /\`"',
        ]
        for cmd in safe_cmds:
            with self.subTest(safe=cmd):
                self.assertEqual(self.run_guard(cmd).get("decision"), "allow")

        blocked_cmds = [
            (r'echo "`rm -rf /`"', "deny"),
            (r'echo "```$(rm -rf /)```"', "deny"),
            (r'echo "\\`rm -rf /\\`"', "force_ask"),
            (r'cat "$SYM/README.md" | grep -A 50 "```rust" | head -n 55', "force_ask"),
        ]
        for cmd, expected in blocked_cmds:
            with self.subTest(blocked=cmd):
                self.assertEqual(self.run_guard(cmd).get("decision"), expected)

    def test_python_inline_ast_allows_strings_comments_and_blocks_real_calls(self):
        safe_cmds = [
            "python3 - << 'EOF'\nimport re\npat = \"os.remove\"\n# shutil.rmtree and .unlink(\n\"\"\"Docstring mentioning os.unlink(\"\"\"\nprint(f\"check os.remove in {pat}\")\nEOF",
            "python - << 'EOF'\nitems = ['a', 'b']\nitems.remove('a')\nprint(items)\nEOF",
            ".venv/bin/python - << 'EOF'\nimport os\nprint(getattr(os, 'path'))\nprint('os.remove', 'shutil.rmtree', '.unlink(')\nEOF",
            "python3 - << EOF\nprint('os.remove')\nEOF",
            "python3 -c 'print(\"os.remove shutil.rmtree .unlink(\")'",
            "python3 -c 'print(1)' 'os.remove(\"x\")'",
            "python3 -c 'print(1)' # os.remove",
            "python3 -c 'import sys; print(sys.stdin.read())' << 'EOF'\nos.remove\nEOF",
            "python3 -m json.tool << 'EOF'\n{\"pat\": \"os.remove\"}\nEOF",
            "python3 -c 'print(__import__(\"json\").dumps({\"k\": \"os.remove\"}))'",
            "env FOO=1 python3 -c 'print(\"shutil.rmtree\")'",
            "python3 -u -B -c 'print(\"os.unlink\")'",
            "python3 -uc 'print(\"os.remove\")'",
            "python3 -X utf8 -c 'print(\"os.remove\")'",
            "python3 script.py << 'EOF'\nos.remove\nEOF",
        ]
        for cmd in safe_cmds:
            with self.subTest(safe=cmd):
                self.assertEqual(self.run_guard(cmd).get("decision"), "allow")

        blocked_cmds = [
            'python3 -c "import os; os.remove(\'src/a.py\')"',
            'python3 -c "import os; os.unlink(\'a\')"',
            'python3 -c "import os; os.rmdir(\'a\')"',
            'python3 -c "import os; os.removedirs(\'a/b\')"',
            'python3 -c "import shutil; shutil.rmtree(\'dir\')"',
            'python3 -c "import os as o; o.remove(\'a\')"',
            'python3 -c "import shutil as s; s.rmtree(\'a\')"',
            'python3 -c "from os import remove; remove(\'a\')"',
            'python3 -c "from os import remove as bye; bye(\'a\')"',
            'python3 -c "from os import *; unlink(\'a\')"',
            'python3 -c "from shutil import rmtree; rmtree(\'a\')"',
            'python3 -c "from pathlib import Path; Path(\'a\').unlink()"',
            'python3 -c "from pathlib import Path; Path(\'a\').rmdir()"',
            'python3 -c "import os; m = os; m.remove(\'a\')"',
            'python3 -c "import os; fn = os.remove; fn(\'a\')"',
            'python3 -c "import os; getattr(os, \'remove\')(\'a\')"',
            'python3 -c "import os; op = \'rem\' + \'ove\'; getattr(os, op)(\'a\')"',
            'python3 -c "eval(\'1+1\')"',
            'python3 -c "exec(\'x=1\')"',
            'python3 -c "__import__(\'os\').remove(\'a\')"',
            'python3 -c "import importlib; importlib.import_module(\'os\').unlink(\'a\')"',
            'python3 -c "from importlib import import_module as im; im(\'shutil\').rmtree(\'a\')"',
            'python3 -c "import sys; sys.modules[\'os\'].remove(\'a\')"',
            'python3 -c "import os; x = f\'{os.remove(\\"a\\")}\'"',
            'python3 -c "import os; os.remove(\'a\'"',
            "python3 - << 'EOF'\nimport os\nos.remove('x'\nEOF",
            "python3 - << 'EOF'\nfrom pathlib import Path\nPath('x').unlink(missing_ok=True)\nEOF",
            "python3 - << EOF\n$(rm -rf /)\nEOF",
            "env FOO=1 python3 -c \"import os; os.remove('x')\"",
            "env -S \"python3 -c 'import os; os.remove(\\\"x\\\")'\"",
        ]
        for cmd in blocked_cmds:
            with self.subTest(blocked=cmd):
                self.assertIn(self.run_guard(cmd).get("decision"), ("force_ask", "deny"))

    def test_ast_and_loc_budgets_for_modified_modules(self):
        local_deps = {
            "shell_scan_ops", "shell_tokens", "shell_subst_guard",
            "tmpdir_guard", "mktemp_guard", "shell_guard", "guard_common",
            "python_inline_guard", "python_temp_guard",
        }
        for name in (
            "python_inline_guard.py", "python_temp_guard.py", "shell_tokens.py",
            "tmpdir_guard.py", "mktemp_guard.py", "shell_guard.py",
        ):
            _assert_ast_budget(self, os.path.join(SCRIPTS_DIR, name), local_deps)
        self.assertTrue(hasattr(shell_guard, "DANGEROUS_PYTHON"))
        self.assertTrue(hasattr(python_inline_guard, "check_python_inline"))

    def test_c1_trap_exit_or_fallback_bypasses_and_benign(self):
        """Verify C-1: mutations after || still taint watched trap vars, while || echo fallback stays allowed."""
        blocked = [
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && false || TMPD=/etc",
            "TMPD=\"/tmp/foo_probe\" && trap 'rm -rf \"$TMPD\"' EXIT && false || TMPD=/etc",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"${TMPD:?}\"' EXIT && false || TMPD=/etc",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && { false; } || TMPD=/etc",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && (false) || TMPD=/etc",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT || TMPD=/etc",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && false || unset TMPD",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && false || read TMPD",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && false || printf -v TMPD /etc",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && false || (( TMPD++ ))",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && false || eval 'x=1'",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && false || IFS=:",
        ]
        for cmd in blocked:
            with self.subTest(blocked=cmd):
                dec, _ = shell_guard.evaluate_command_line(cmd, "/opt/repo", ["/tmp"])
                self.assertIn(dec, ("force_ask", "deny"), cmd)
                self.assertIn(self.run_guard(cmd).get("decision"), ("force_ask", "deny"), cmd)

        benign = "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && false || echo fallback"
        self.assertEqual(shell_guard.evaluate_command_line(benign, "/opt/repo", ["/tmp"]), (None, None))
        self.assertEqual(self.run_guard(benign).get("decision"), "allow")

    def test_c2_and_c7_python_inline_bypasses_and_benign(self):
        """Verify C-2 (flags, kwargs, dunder/dict/ns, aliases) and C-7 (-m REPLs, SyntaxError fallback)."""
        blocked = [
            "python3 -P -c \"import os; os.remove('a')\"",
            "python3 -R -c \"import os; os.remove('a')\"",
            "python3 -t -c \"import os; os.remove('a')\"",
            "python3 -uP -c \"import os; os.remove('a')\"",
            'python3 -c "__import__(name=\'os\').remove(\'a\')"',
            'python3 -c "import importlib; importlib.import_module(name=\'os\').remove(\'a\')"',
            'python3 -c "__import__(\'json\', **{})"',
            'python3 -c "import builtins; builtins.__dict__[\'eval\'](\'1\')"',
            'python3 -c "builtins.__dict__[\'__import__\'](\'os\').remove(\'a\')"',
            'python3 -c "import os; os.__dict__[\'remove\'](\'a\')"',
            'python3 -c "import shutil; shutil.__dict__[\'rmtree\'](\'a\')"',
            'python3 -c "import os; vars(os)[\'remove\'](\'a\')"',
            'python3 -c "import os; os.__getattribute__(\'remove\')(\'a\')"',
            'python3 -c "import sys; sys.modules[\'builtins\'].eval(\'1\')"',
            'python3 -c "import sys; b = sys.modules[\'builtins\']; b.eval(\'1\')"',
            'python3 -c "__builtins__[\'eval\'](\'1\')"',
            'python3 -c "__builtins__.eval(\'1\')"',
            'python3 -c "import sys; sys.modules.get(\'os\').remove(\'a\')"',
            'python3 -c "globals().get(\'os\').remove(\'a\')"',
            'python3 -c "import sys; m = sys.modules; m[\'os\'].remove(\'a\')"',
            'python3 -c "e = eval; e(\'1\')"',
            'python3 -c "ex = exec; ex(\'1\')"',
            'python3 -c "imp = __import__; imp(\'os\').remove(\'a\')"',
            'python3 -c "import os; g = getattr; g(os, \'re\'+\'move\')(\'a\')"',
            'python3 -c "import os; from builtins import getattr as g; g(os, \'re\'+\'move\')(\'a\')"',
            'python3 -c "import builtins; b = builtins; b.eval(\'1\')"',
            'python3 -c "import importlib; im = importlib.import_module; im(\'os\').remove(\'a\')"',
            "python3 -m code << 'EOF'\nimport os; os.remove('a')\nEOF",
            "python3 -m pdb << 'EOF'\nimport os; os.remove('a')\nEOF",
            "python3 -m doctest << 'EOF'\nimport os; os.remove('a')\nEOF",
            "python3 -mcode << 'EOF'\nimport os; os.remove('a')\nEOF",
            'python3 -c "import os; os.rmdir(\'a\'"',
            'python3 -c "import os; os.removedirs(\'a\'"',
            'python3 -c "Path(\'a\').rmdir("',
        ]
        for cmd in blocked:
            with self.subTest(blocked=cmd):
                self.assertIn(self.run_guard(cmd).get("decision"), ("force_ask", "deny"), cmd)

        safe = [
            'python3 -c "import os; print(os.__dict__[\'sep\'])"',
            'python3 -c "import builtins; print(builtins.__dict__[\'len\'])"',
            'python3 -c "import sys; print(sys.modules.get(\'json\'))"',
            'python3 -c "import os; print(getattr(os, \'path\'))"',
            'python3 -c "print(\'os.remove\')"',
            "python3 - << 'EOF'\n# os.remove\n\"\"\"os.unlink(\"\"\"\nprint(f'os.remove {1}')\nEOF",
            'python3 -c "xs = [1]; xs.remove(1)"',
            'python3 -c "print(__import__(name=\'json\').dumps({}))"',
            "python3 -m json.tool << 'EOF'\n{\"k\": \"os.remove\"}\nEOF",
            "python3 -m code << 'EOF'\nprint('os.remove')\nEOF",
        ]
        for cmd in safe:
            with self.subTest(safe=cmd):
                self.assertEqual(self.run_guard(cmd).get("decision"), "allow", cmd)

    def test_c2a_to_c2f_python_inline_delta_bypasses_and_benign(self):
        """Verify C-2a..C-2f delta bypasses are blocked while benign usages remain allowed."""
        blocked = [
            # C-2a: import_module/getattr/__getattribute__ dict lookups, dict accessors, getattr(__dict__)
            'python3 -c "import importlib; importlib.__dict__[\'import_module\'](\'os\').remove(\'a\')"',
            'python3 -c "import importlib; importlib.__dict__.get(\'import_module\')(\'os\').remove(\'a\')"',
            'python3 -c "import builtins, os; builtins.__dict__[\'getattr\'](os, \'re\'+\'move\')(\'a\')"',
            'python3 -c "import builtins; builtins.__dict__.get(\'getattr\')(builtins, \'eval\')(\'1\')"',
            'python3 -c "import builtins; builtins.__getattribute__(\'getattr\')(__builtins__, \'eval\')(\'1\')"',
            'python3 -c "getattr(globals(), \'get\')(\'os\').remove(\'a\')"',
            'python3 -c "import os; m = getattr(os, \'__dict__\'); m[\'remove\'](\'a\')"',
            # C-2b: pop/setdefault on ns dicts
            'python3 -c "import sys; sys.modules.pop(\'os\').remove(\'a\')"',
            'python3 -c "import sys; sys.modules.setdefault(\'os\', None).remove(\'a\')"',
            'python3 -c "import os; os.__dict__.pop(\'remove\')(\'a\')"',
            'python3 -c "import os; os.__dict__.setdefault(\'remove\', None)(\'a\')"',
            'python3 -c "globals().pop(\'os\').remove(\'a\')"',
            'python3 -c "locals().pop(\'os\').remove(\'a\')"',
            # C-2c: import_module package argument (positional, keyword, dynamic)
            'python3 -c "import importlib; importlib.import_module(\'.\', \'os\').remove(\'a\')"',
            'python3 -c "import importlib; importlib.import_module(name=\'.\', package=\'os\').remove(\'a\')"',
            'python3 -c "import importlib; pkg = \'os\'; importlib.import_module(\'.\', pkg).remove(\'a\')"',
            'python3 -c "from importlib import import_module as im; im(\'.\', \'os\').remove(\'a\')"',
            'python3 -c "import importlib; im = importlib.import_module; im(\'.\', \'os\').remove(\'a\')"',
            # C-2d: sys.__dict__, getattr(sys, 'modules'), aliased sys.__getattribute__('modules')
            'python3 -c "import sys; sys.__dict__[\'modules\'][\'os\'].remove(\'a\')"',
            'python3 -c "import sys; getattr(sys, \'modules\')[\'os\'].remove(\'a\')"',
            'python3 -c "import sys as s; s.__getattribute__(\'modules\')[\'os\'].remove(\'a\')"',
            # C-2e: -m pdb -c / --command (multiple, attached, separate, with !)
            'python3 -m pdb -c "import os; os.remove(\'a\')" -c q /dev/null',
            'python3 -m pdb --command="import os; os.remove(\'a\')" -c q /dev/null',
            'python3 -m pdb --command "import os; os.remove(\'a\')" -c q /dev/null',
            'python3 -m pdb -c "print(1)" -c "import os; os.remove(\'a\')" /dev/null',
            'python3 -m pdb -c"import os; os.remove(\'a\')" -c q /dev/null',
            'python3 -m pdb -c "!import os as o; o.remove(\'a\')" -c q /dev/null',
            'python3 -m pdb -c "print(1)" << \'EOF\'\nimport os; os.remove(\'a\')\nEOF',
            # C-2f: NamedExpr, tuple/list unpacking, lambda defaults, comprehension targets
            'python3 -c "import os; (e := os.remove)(\'a\')"',
            'python3 -c "import os; (o := os).remove(\'a\')"',
            'python3 -c "import os; (m := os.__dict__)[\'remove\'](\'a\')"',
            'python3 -c "import os; e = (f := os.remove); e(\'a\')"',
            'python3 -c "e, x = eval, 1; e(\'1\')"',
            'python3 -c "import os; f, = (os.remove,); f(\'a\')"',
            'python3 -c "import os; (lambda f=os.remove: f(\'a\'))()"',
            'python3 -c "import os; [fn(\'a\') for fn in [os.remove]]"',
            'python3 -c "import os; [e(\'1\') for e, x in [(eval, 1)]]"',
        ]
        for cmd in blocked:
            with self.subTest(blocked=cmd):
                self.assertIn(self.run_guard(cmd).get("decision"), ("force_ask", "deny"), cmd)

        safe = [
            'python3 -c "import os; print(os.__dict__[\'sep\'])"',
            'python3 -c "import builtins; print(builtins.__dict__[\'len\'])"',
            'python3 -c "import os; print(getattr(os, \'path\'))"',
            'python3 -c "d = {}; d.pop(\'os\', None)"',
            'python3 -c "d = {}; d.setdefault(\'os\', None)"',
            'python3 -c "import sys; print(sys.modules.get(\'json\'))"',
            'python3 -c "import sys; print(sys.modules[\'json\'].dumps({}))"',
            'python3 -c "import sys; print(sys.version)"',
            'python3 -c "print(__import__(\'json\', globals()).dumps({}))"',
            'python3 -c "import importlib; print(importlib.import_module(\'.\', \'json\'))"',
            'python3 -m pdb -c "print(1)" -c q /dev/null',
            'python3 -c "(lambda f=str: f(\'a\'))()"',
            'python3 -c "a, b = 1, 2; print(a, b)"',
            'python3 -c "[s.upper() for s in [\'os.remove\']]"',
        ]
        for cmd in safe:
            with self.subTest(safe=cmd):
                self.assertEqual(self.run_guard(cmd).get("decision"), "allow", cmd)

    def test_c3_bash_nameref_bypasses_and_export_n_allowed(self):
        """Verify C-3: declare/typeset/local -n clear safe vars & taint traps; export -n preserves unrelated TMPD."""
        blocked = [
            'OUT_DIR="/tmp/foo_probe" && declare -n r=OUT_DIR && r=/etc && rm -rf "$OUT_DIR"',
            'OUT_DIR="/tmp/foo_probe" && typeset -n r=OUT_DIR && r=/etc && rm -rf "$OUT_DIR"',
            'OUT_DIR="/tmp/foo_probe" && local -n r=OUT_DIR && r=/etc && rm -rf "$OUT_DIR"',
            'OUT_DIR="/tmp/foo_probe" && FOO=1 declare -n r=OUT_DIR && r=/etc && rm -rf "$OUT_DIR"',
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && declare -n r=TMPD && r=/etc",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && typeset -n r=TMPD && r=/etc",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && local -n r=TMPD && r=/etc",
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && declare -nr r=TMPD",
        ]
        for cmd in blocked:
            with self.subTest(blocked=cmd):
                self.assertIn(self.run_guard(cmd).get("decision"), ("force_ask", "deny"), cmd)

        safe = [
            'TMPD=$(mktemp -d) && export -n FOO && rm -rf "$TMPD"',
            "TMPD=$(mktemp -d) && trap 'rm -rf \"$TMPD\"' EXIT && export -n FOO && echo ok",
        ]
        for cmd in safe:
            with self.subTest(safe=cmd):
                self.assertEqual(self.run_guard(cmd).get("decision"), "allow", cmd)


    def test_r3_pdb_and_sys_dict_bypasses_and_benign(self):
        """Verify C-1 (-m pdb whitespace/!/p/pp/joined) and C-2 (sys.__dict__ dynamic key)."""
        blocked = [
            'python3 -m pdb -c " !import os as o; o.remove(\'a\')" -c q script.py',
            'python3 -m pdb -c "import os as o" -c "o.remove(\'a\')" -c q script.py',
            'python3 -m pdb -c "p __import__(\'os\').remove(\'a\')" -c q script.py',
            'python3 -m pdb -c "pp __import__(\'os\').remove(\'a\')" -c q script.py',
            'python3 -m pdb -c "b 10" -c "!import os as o; o.remove(\'a\')" /dev/null',
            'python3 -m pdb -c "b 10" -c "import os as o" -c "o.remove(\'a\')" -c q /dev/null',
            'python3 -c "import sys; sys.__dict__[\'mod\'+\'ules\'][\'os\'].remove(\'a\')"',
        ]
        for cmd in blocked:
            with self.subTest(blocked=cmd):
                self.assertIn(self.run_guard(cmd).get("decision"), ("force_ask", "deny"), cmd)

        safe = [
            'python3 -c "import sys; sys.__dict__[\'version\']"',
            'python3 -m pdb -c "b 10" -c "c" /dev/null',
            'python3 -m pdb -c "print(1)" -c q /dev/null',
        ]
        for cmd in safe:
            with self.subTest(safe=cmd):
                self.assertEqual(self.run_guard(cmd).get("decision"), "allow", cmd)


if __name__ == "__main__":
    unittest.main()
