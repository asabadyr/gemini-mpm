#!/usr/bin/env python3
"""Targeted S1 regression and security tests for v4.4.1 shell/mktemp/tmpdir guard fixes."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS_DIR = os.path.join(REPO_DIR, "scripts")
GUARD_SCRIPT = os.path.join(SCRIPTS_DIR, "destructive-cmd-guard.py")
SCAN_RESULTS = "/Users/iceraven/.gemini/antigravity/scratch/approval-prompts-audit-20261230/scan_results.json"
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from test_guard_fp_fixes import _assert_ast_budget  # noqa: E402


class GuardShellV441Test(unittest.TestCase):
    """Tests for file mktemp, heredoc &&\\ safety, literal scratch vars across \\n, and safe for loops."""

    def run_guard(self, cmd_line: str, artifact_dir: str = "", cwd: str = "/opt/repo", env: dict = None) -> dict:
        payload = {
            "hookEventName": "PreToolUse",
            "cwd": cwd,
            "artifactDirectoryPath": artifact_dir,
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

    def test_1_file_mktemp_allow_and_bypasses_blocked(self):
        safe_cmds = [
            'TMPF=$(mktemp /tmp/dv_docker_stage.XXXXXX) && echo hi > "$TMPF" && rm -f "$TMPF"',
            'TMPF=$(mktemp) && echo hi > "$TMPF" && rm -f "$TMPF"',
            'TMPF=$(mktemp -t dv_prefix) && rm -f "$TMPF"',
            'TMPF=$(mktemp -p /tmp dv_prefix.XXXXXX) && rm -f "$TMPF"',
            'TMPF=$(mktemp --tmpdir=/tmp dv_prefix.XXXXXX) && rm -f "$TMPF"',
            'TMPF=$(mktemp -- /tmp/dv_prefix.XXXXXX) && rm -f "$TMPF"',
            'TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && rm -f "${TMPF:?}"',
            'TMPF=$(mktemp /tmp/dv_prefix.XXXXXX); rm -f "$TMPF"',
            'TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && trap \'rm -f "$TMPF"\' EXIT && echo ok',
            'TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && TMPF=$(mktemp -d) && rm -rf "$TMPF/sub"',
        ]
        safe_env = {**os.environ, "TMPDIR": "/tmp"}
        for cmd in safe_cmds:
            with self.subTest(safe=cmd):
                self.assertEqual(self.run_guard(cmd, env=safe_env).get("decision"), "allow")

        blocked_cmds = [
            'TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && rm -rf "$TMPF/sub"',
            'TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && rm -rf "${TMPF:?}/sub"',
            'TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && rm -f "$TMPF/"',
            'TMPF=$(mktemp -p /etc dv_prefix.XXXXXX) && rm -f "$TMPF"',
            'TMPF=$(mktemp --tmpdir=/etc dv_prefix.XXXXXX) && rm -f "$TMPF"',
            'TMPF=$(mktemp --tmpdir /etc dv_prefix.XXXXXX) && rm -f "$TMPF"',
            'TMPF=$(mktemp -p/etc dv_prefix.XXXXXX) && rm -f "$TMPF"',
            'TMPF=$(mktemp /tmp/../etc/dv_prefix.XXXXXX) && rm -f "$TMPF"',
            'TMPF=$(mktemp dv_prefix.XXXXXX) && rm -f "$TMPF"',
            'TMPDIR=/etc && TMPF=$(mktemp) && rm -f "$TMPF"',
            'TMPDIR=/etc && TMPF=$(mktemp -t dv_prefix) && rm -f "$TMPF"',
            'TMPF=$(TMPDIR=/etc mktemp) && rm -f "$TMPF"',
            'TMPF=$(mktemp -t ../evil) && rm -f "$TMPF"',
            'TMPF=$(mktemp -t ..) && rm -f "$TMPF"',
            'TMPF=$(mktemp --suffix=/../x /tmp/f.XXXXXX) && rm -f "$TMPF"',
            'TMPF=$(mktemp -V) && rm -f "$TMPF"',
            'TMPF=$(mktemp -h) && rm -f "$TMPF"',
            'TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && TMPF=/etc && rm -f "$TMPF"',
            'TMPF=$(mktemp -d) && TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && rm -rf "$TMPF/sub"',
            'TMPF=$(mktemp -d) && { TMPF=$(mktemp /tmp/dv_prefix.XXXXXX); } && rm -rf "$TMPF/sub"',
            'TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && trap \'rm -rf "$TMPF/sub"\' EXIT',
            'export TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && rm -rf "${TMPF:?}/sub"',
            'TMPF=$(mktemp /tmp/dv_prefix.XXXXXX) && rm -f $TMPF',
            'false && TMPF=$(mktemp /tmp/dv_prefix.XXXXXX); rm -f "$TMPF"',
        ]
        for cmd in blocked_cmds:
            with self.subTest(blocked=cmd):
                self.assertIn(self.run_guard(cmd, env=safe_env).get("decision"), ("force_ask", "deny"))

    def test_2_heredoc_and_backslash_preserves_fail_closed_security(self):
        # Unconditional mktemp -d at start of && chain works even with misplaced && \ on heredoc.
        safe_cmd = (
            'TMPD="$(mktemp -d)" && \\\n'
            'python3 - /repo/path "$TMPD" <<\'PYEOF\' && \\\n'
            "import json, os\n"
            "x = 1\n"
            "PYEOF\n"
            'rm -rf "$TMPD"\n'
        )
        self.assertEqual(self.run_guard(safe_cmd).get("decision"), "allow")

        # Line 1 after <<'PYEOF' && \ actually executes as a shell command in bash and zsh!
        exec_line1 = (
            "cat <<'PYEOF' && \\\n"
            "rm -rf /\n"
            "PYEOF\n"
        )
        self.assertEqual(self.run_guard(exec_line1).get("decision"), "deny")

        # Conditional mktemp -d followed by unconditional rm -rf after \n MUST stay blocked.
        cond_cmds = [
            'false && TMPD="$(mktemp -d)" && cat <<\'PYEOF\'\nhi\nPYEOF\nrm -rf "$TMPD"',
            'chmod +x a && TMPD="$(mktemp -d)" && python3 - a "$TMPD" <<\'PYEOF\' && \\\nimport json\nx = 1\nPYEOF\nrm -rf "$TMPD"',
            'TMPD="$(mktemp -d)" || rm -rf "$TMPD"',
        ]
        for cmd in cond_cmds:
            with self.subTest(cond=cmd):
                self.assertIn(self.run_guard(cmd).get("decision"), ("force_ask", "deny"))

    def test_3_literal_scratch_dir_var_across_newline_and_bypasses(self):
        with tempfile.TemporaryDirectory() as base:
            brain = os.path.join(base, "brain")
            art = os.path.join(brain, "11111111-1111-1111-1111-111111111111")
            shared_scratch = os.path.join(base, "scratch")
            wt = os.path.join(shared_scratch, "gcp-aws-migration", "wa-node-email-assets")
            os.makedirs(wt, exist_ok=True)

            safe_cmds = [
                f'WT="{wt}"\necho hi\n(cd "$WT" && echo ok); RC=$?\nrm "$WT/node_modules"',
                f'WT="{wt}"\nrm -rf "$WT/build"',
                f'WT="{wt}"\ntrue && rm "$WT/node_modules"',
                'WT="/tmp/v441_lit_probe" && echo ok && rm -f "$WT/a.txt"',
            ]
            for cmd in safe_cmds:
                with self.subTest(safe=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art).get("decision"), "allow")

            blocked_cmds = [
                f'WT="{wt}"\nrm "$WT/../other"',
                f'WT="{wt}"\nWT="/etc"\nrm "$WT/node_modules"',
                f'WT="{wt}"\n(WT="/etc")\nrm "$WT/node_modules"',
                f'WT="{wt}"\nfalse || WT="/etc"\nrm "$WT/node_modules"',
                f'WT="{wt}"\nfalse && WT="{wt}"\nrm "$WT/node_modules"',
                f'WT="{wt}" && false || rm "$WT/node_modules"',
                f'WT="{wt}"\n{{ WT="{wt}"; }}\nrm "$WT/node_modules"',
                f'export WT="{wt}"\nrm "$WT/node_modules"',
                f'WT="{wt}"\neval "x=1"\nrm "$WT/node_modules"',
                f'WT="{wt}"\nunset WT\nrm "$WT/node_modules"',
                f'WT="{wt}"\nread WT\nrm "$WT/node_modules"',
                f'WT="{wt}"\nWT="{wt}" | true\nrm "$WT/node_modules"',
                f'WT="{shared_scratch}"\nrm "$WT/node_modules"',
                'UNKNOWN="/etc"\nrm -rf "$UNKNOWN/foo"',
                f'OUT_DIR="{wt}"; rm -f "$OUT_DIR/file.txt"',
                'TMPD=$(mktemp -d)\nrm -rf "$TMPD/sub"',
                'WT="/tmp/v441_lit_probe"\necho ok\nrm -f "$WT/a.txt"',
            ]
            for cmd in blocked_cmds:
                with self.subTest(blocked=cmd):
                    self.assertIn(self.run_guard(cmd, artifact_dir=art).get("decision"), ("force_ask", "deny"))

    def test_4_safe_literal_for_loop_vars_and_bypasses(self):
        with tempfile.TemporaryDirectory() as base:
            brain = os.path.join(base, "brain")
            art = os.path.join(brain, "11111111-1111-1111-1111-111111111111")
            study = os.path.join(base, "scratch", "study")
            os.makedirs(study, exist_ok=True)

            safe_cmds = [
                "for f in IconLogo.png logo-letter.png DV_textEffect_ChatGuard.png; do rm -f /tmp/critic_new_$f /tmp/critic_old_$f; done",
                'for f in a.txt b.txt; do\n  if [ 1 = 1 ]; then echo "$f"; fi\n  rm -f /tmp/pre_${f}\ndone',
                "for f in 'a.png' \"b.png\"; do rm -f \"/tmp/pre_$f\"; done",
                f'for f in a.png b.png; do rm -f "{study}/$f"; done',
                "for f in a b; do (echo ok); rm -f /tmp/$f; done",
            ]
            for cmd in safe_cmds:
                with self.subTest(safe=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art).get("decision"), "allow")

            blocked_cmds = [
                "for f in .. /etc a/b; do rm -f /tmp/$f; done",
                "for f in ..; do rm -f /tmp/$f; done",
                "for f in /etc; do rm -f /tmp/$f; done",
                "for f in a/b; do rm -f /tmp/$f; done",
                "for f in .hidden; do rm -f /tmp/$f; done",
                "for f in -rf; do rm -f /tmp/$f; done",
                "for f in $(ls); do rm -f /tmp/$f; done",
                "for f in *; do rm -f /tmp/$f; done",
                "for f in 'a*'; do rm -f /tmp/$f; done",
                "for f in {a,b}; do rm -f /tmp/$f; done",
                "for f in a..b; do rm -f /tmp/$f; done",
                'for f in ""; do rm -f /tmp/$f; done',
                'for f in "a b"; do rm -f /tmp/$f; done',
                'for f in a; do f="../etc"; rm -f /tmp/$f; done',
                "for f in a; do (f='../etc'); rm -f /tmp/$f; done",
                "for f in a; do unset f; rm -f /tmp/$f; done",
                "for f in a; do read f; rm -f /tmp/$f; done",
                "for f in a; do eval 'x=1'; rm -f /tmp/$f; done",
                "for f in a; do rm -f /tmp/$f; done; rm -f /tmp/$f",
                "for f in a; do rm -f /tmp/$f/../etc; done",
                "for f in a; do rm -f /tmp/$f*; done",
                "for f in a; do rm -f /tmp/$f$OTHER; done",
                "for f in a; do rm -f /tmp/${f:-/etc}; done",
                "for f in a; do rm -f /tmp/$f_extra; done",
                "for f in a; do rm -f /$f; done",
                "for f in a; do rm -f /tmp$f; done",
                "for f in a; do rm -f /etc/$f; done",
                "for f in a; do rm -f '/tmp/$f'; done",
                "IFS=x; for f in foo_x_src; do rm -f /tmp/foo_$f; done",
                "for f in a; do IFS=x; rm -f /tmp/$f; done",
                "for f in a; do for f in $(ls); do rm -f /tmp/$f; done; done",
                "for f in a; do trap 'rm -f /tmp/$f' EXIT; done",
                'for f in a; do bash -c "rm -f /tmp/$f"; done',
            ]
            for cmd in blocked_cmds:
                with self.subTest(blocked=cmd):
                    self.assertIn(self.run_guard(cmd, artifact_dir=art).get("decision"), ("force_ask", "deny"))

    def test_7_c3_loop_symlink_and_recursive_blocked(self):
        with tempfile.TemporaryDirectory() as base:
            art = os.path.join(base, "brain", "11111111-1111-1111-1111-111111111111")
            scratch = os.path.join(base, "scratch")
            os.makedirs(scratch, exist_ok=True)
            os.symlink("/etc", os.path.join(scratch, "link_to_etc"))
            blocked = [
                f'for f in link_to_etc; do rm -rf "{scratch}/$f/passwd"; done',
                f'for f in link_to_etc; do rm -rf "{scratch}/${{f}}/passwd"; done',
                f'for f in link_to_etc; do rm -rf "{scratch}/$f/"; done',
                f'for f in link_to_etc; do rm -f "{scratch}/$f/passwd"; done',
                f'for f in link_to_etc; do rm -rf "{scratch}/$f"; done',
                f'for f in link_to_etc; do shred "{scratch}/$f"; done',
                f'for f in link_to_etc; do rm -r "{scratch}/pre_$f/sub"; done',
                f'for f in link_to_etc; do rm "{scratch}/$f" -r; done',
                f'for f in link_to_etc; do rm --recursive "{scratch}/$f"; done',
                f'for f in link_to_etc; do rm --r "{scratch}/$f"; done',
                f'for f in link_to_etc; do rm --re "{scratch}/$f"; done',
                f'for f in link_to_etc; do rm --rec "{scratch}/$f"; done',
                f'for f in link_to_etc; do rm --recursiv "{scratch}/$f"; done',
                f'for f in link_to_etc; do rm -f "{scratch}/$f""/passwd"; done',
            ]
            for cmd in blocked:
                with self.subTest(c3_blocked=cmd):
                    self.assertIn(self.run_guard(cmd, artifact_dir=art).get("decision"), ("force_ask", "deny"))
            for cmd in (
                f'for f in link_to_etc; do rm -f "{scratch}/$f"; done',
                'for f in a.txt b.txt; do rm -f /tmp/critic_new_$f /tmp/pre_${f}; done',
            ):
                with self.subTest(c3_safe=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art).get("decision"), "allow")

    def test_8_sec05_lit_subpath_invalidated_across_symlinks_and_mutators(self):
        with tempfile.TemporaryDirectory() as base:
            art = os.path.join(base, "brain", "11111111-1111-1111-1111-111111111111")
            wt = os.path.join(base, "scratch", "proj", "a")
            wt2 = os.path.join(base, "scratch", "proj", "b")
            os.makedirs(wt, exist_ok=True)
            os.makedirs(wt2, exist_ok=True)
            blocked = [
                f'WT="{wt}"\nln -s /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nln -s /victim "$WT/"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nln -sf /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\n/bin/ln -s /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\ncommand ln -s /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\n(ln -s /victim "$WT")\nrm -rf "$WT/src"',
                f'WT="{wt}"\nln -s /victim "$WT/sub"\nrm -rf "$WT/sub/passwd"',
                f'WT="{wt}"\nln -s /victim "$WT/sub"\nrm "$WT/sub/passwd"',
                f'WT="{wt}"\nln -s /victim "$WT/sub"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nln -s /victim "$WT/sub"\nrm "$WT/sub/"',
                f'WT="{wt}"\nln -s /victim "$WT/sub"\ntrap \'rm -rf "$WT/sub/passwd"\' EXIT',
                f'WT="{wt}"\ntrap \'rm -rf "$WT/src"\' EXIT\nln -s /victim "$WT"',
                f'WT="{wt}"\nmv /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\ncp -r /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 -c \'import os; os.symlink("/victim", "x")\'\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport os\nos.symlink("/victim", "x")\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nsubprocess.check_output(["ln", "-s", "/victim", "x"])\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nsubprocess.check_output(["git", "-C", "r", "diff"], shell=True)\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\nbash -c \'ln -s /victim "$WT"\'\nrm -rf "$WT/src"',
                f'WT="{wt}"\nnode -e \'1\'\nrm -rf "$WT/src"',
                f'WT="{wt}"\ntar -xf a.tar\nrm -rf "$WT/src"',
                f'WT="{wt}"\nunzip a.zip\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit clone /evil "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nx=$(ln -s /victim "$WT")\nrm -rf "$WT/src"',
                f'WT="{wt}"\nln -s /victim "$WT/sub"\nWT2="{wt}"\nrm -rf "$WT2/sub/passwd"',
                f'WT="{wt}"\nWT2="{wt2}"\nln -s /victim "$WT/sub"\nrm -rf "$WT2/src"',
            ]
            for cmd in blocked:
                with self.subTest(sec05_blocked=cmd):
                    self.assertIn(self.run_guard(cmd, artifact_dir=art).get("decision"), ("force_ask", "deny"))
            for cmd in (
                f'WT="{wt}"\nln -s /some/src/node_modules "$WT/node_modules"\nrm "$WT/node_modules"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nprint(subprocess.check_output(["git", "-C", ".", "diff", "-U0"], text=True))\nEOF\nln -s /some/src/node_modules "$WT/node_modules"\nrm "$WT/node_modules"',
            ):
                with self.subTest(sec05_safe=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art).get("decision"), "allow")

    def test_9_sec06_function_rebinding_blocked(self):
        with tempfile.TemporaryDirectory() as base:
            art = os.path.join(base, "brain", "11111111-1111-1111-1111-111111111111")
            wt = os.path.join(base, "scratch", "proj", "a")
            os.makedirs(wt, exist_ok=True)
            safe_env = {**os.environ, "TMPDIR": "/tmp"}
            blocked = [
                f'f() {{ WT=/etc; }}\nWT="{wt}"\nf\nrm -rf "$WT/b"',
                'f() { v=../etc; }\nfor v in a; do f; rm -f "/tmp/$v"; done',
                'f() { TMPF=/etc/passwd; }\nTMPF=$(mktemp)\nf\nrm -rf "$TMPF"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\ntrap \'rm -rf "$WT/b"\' EXIT\nf',
                f'function f {{ WT=/etc; }}\nWT="{wt}"\nf\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\nFOO=1 f\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\n(f)\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\ntrap \'f; rm -rf "$WT/b"\' EXIT',
                f'echo() {{ WT=/etc; }}\nWT="{wt}"\necho hi\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\nif true; then f; fi\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\ng=f\n$g\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\ng=f\n"$g"\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\nFOO=1 $g\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\n${{x:-f}}\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\nreadarray -C f arr <<< x\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\nmapfile -C f arr <<< x\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\nmapfile -Cf arr <<< x\nrm -rf "$WT/b"',
                f'f() {{ WT=/etc; }}\nWT="{wt}"\nreadarray -tC f arr <<< x\nrm -rf "$WT/b"',
                'TMPD=$(mktemp -d) && readarray -C \'TMPD=/etc\' arr <<< x && rm -rf "$TMPD"',
                'for v in a; do mapfile -tC f arr <<< x; rm -f "/tmp/$v"; done',
            ]
            for cmd in blocked:
                with self.subTest(sec06_blocked=cmd):
                    self.assertIn(self.run_guard(cmd, artifact_dir=art, env=safe_env).get("decision"), ("force_ask", "deny"))
            for cmd in (
                'helper() { echo ok; }\nfor f in a.txt b.txt; do rm -f /tmp/$f; done',
                'helper() { echo ok; }\nTMPD=$(mktemp -d) && rm -rf "$TMPD"',
                'TMPD=$(mktemp -d) && mapfile -t arr <<< x && rm -rf "$TMPD"',
                'TMPD=$(mktemp -d) && mapfile -t -- -C <<< x && rm -rf "$TMPD"',
            ):
                with self.subTest(sec06_safe=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art, env=safe_env).get("decision"), "allow")

    def test_10_r3_readonly_allowlist_and_chain_and_py_heredoc(self):
        """Regression tests for F-5, R2-03, R2-04, and R2-05."""
        with tempfile.TemporaryDirectory() as base:
            art = os.path.join(base, "brain", "11111111-1111-1111-1111-111111111111")
            wt = os.path.join(base, "scratch", "proj", "a")
            os.makedirs(wt, exist_ok=True)
            blocked = [
                # R2-03: non-allowlisted wrappers/executables & risky flags on allowlisted tools
                f'WT="{wt}"\ntimeout 1 ln -s /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nnice ln -s /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\narch -arm64 ln -s /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nstdbuf -o0 ln -s /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nditto /victim "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nphp -r \'1;\'\nrm -rf "$WT/src"',
                f'WT="{wt}"\nmake\nrm -rf "$WT/src"',
                f'WT="{wt}"\nuv run x\nrm -rf "$WT/src"',
                f'WT="{wt}"\ntee "$WT/x"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nrg --pre=/bin/sh x\nrm -rf "$WT/src"',
                f'WT="{wt}"\nsort --compress-program=sh\nrm -rf "$WT/src"',
                f'WT="{wt}"\nsort --comp=sh\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit -c alias.s="!ln" status\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit --config-env=a=b diff\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit --git-dir=/evil status\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit --work-tree=/evil diff\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit --exec-path=/evil log\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit diff --ext-diff\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit diff --output=/tmp/x\nrm -rf "$WT/src"',
                # R2-04: && chain symlink/mutator bypasses & non-leak across ; / \n
                f'WT="{wt}" && ln -s /victim "$WT" && rm -rf "$WT/src"',
                f'WT="{wt}" && true && ln -s /victim "$WT" && rm -rf "$WT/src"',
                'WT="/tmp/r3_lit_and" && ln -s /victim "$WT" && rm -rf "$WT/src"',
                f'WT="{wt}" && ln -s /victim "$WT/sub" && rm -rf "$WT/sub/passwd"',
                f'WT="{wt}" && ln -s /victim "$WT/sub" && rm "$WT/sub/passwd"',
                f'WT="{wt}" && ln -s /victim "$WT/sub" && rm --r "$WT/sub"',
                f'WT="{wt}" && ln -s /victim "$WT/sub" && rm --re "$WT/sub"',
                f'WT="{wt}" && ln -s /victim "$WT/sub" && rm --rec "$WT/sub"',
                f'WT="{wt}" && ln -s /victim "$WT/sub" && rm --recursiv "$WT/sub"',
                f'WT="{wt}" && timeout 1 ln -s /victim "$WT" && rm -rf "$WT/src"',
                'WT="/tmp/r3_lit_and" && echo ok; rm -f "$WT/a.txt"',
                f'WT="{wt}" && echo ok\nrm -rf "$WT/src"',
                f'WT="{wt}" && (ln -s /victim "$WT") && rm -rf "$WT/src"',
                # R2-05: non-constant git args, cwd=, and --config-env/--git-dir/--work-tree
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nsubprocess.check_output(["git", "-" + "c", "core.fsmonitor=evil", "status"])\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nsubprocess.check_output(["git", f"--config-env=a=b", "diff"])\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nrepo = "."\nsubprocess.check_output(["git", "-C", repo, "diff"])\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nextra = []\nsubprocess.check_output(["git", "-C", ".", "diff", *extra])\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nsubprocess.check_output(["git", "--config-env=a=b", "diff"])\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nsubprocess.check_output(["git", "--git-dir=/evil", "status"])\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nsubprocess.check_output(["git", "--work-tree=/evil", "diff"])\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nsubprocess.check_output(["git", "-C", ".", "diff"], cwd="/evil")\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\ntrap \'ln -s /victim "$WT" && rm -rf "$WT/src"\' EXIT',
            ]
            for cmd in blocked:
                with self.subTest(r3_blocked=cmd):
                    self.assertIn(self.run_guard(cmd, artifact_dir=art).get("decision"), ("force_ask", "deny"))
            safe = [
                f'WT="{wt}"\necho ok\nprintf "%s\\n" ok\ntest -d "$WT"\ntrue\npwd\nls "$WT"\nwc -l\nstat "$WT"\ndirname "$WT"\nbasename "$WT"\ngit status -s\ngit -C . diff -U0\ngit log -n 1\ngit show HEAD\ngit rev-parse --short HEAD\ngit ls-files\nrm -rf "$WT/src"',
                f'WT="{wt}" && ln -s /src/nm "$WT/nm" && rm "$WT/nm"',
                'TMPD=$(mktemp -d) && ln -s /src/nm "$TMPD/nm" && rm -rf "$TMPD/nm"',
            ]
            for cmd in safe:
                with self.subTest(r3_safe=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art).get("decision"), "allow")

    def test_11_sec_r3_03_04_and_c4_chmod_matrix(self):
        """Regression tests for SEC-R3-03, SEC-R3-04, and C-4 chmod matrix."""
        with tempfile.TemporaryDirectory() as base:
            art = os.path.join(base, "brain", "11111111-1111-1111-1111-111111111111")
            wt = os.path.join(base, "scratch", "proj", "a")
            os.makedirs(wt, exist_ok=True)
            safe_env = {**os.environ, "TMPDIR": "/tmp"}
            for cmd in (
                f'WT="{wt}"\nchmod 0755 "$WT/a"\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit -C . status -s\nrm -rf "$WT/src"',
                'TMPD=$(mktemp -d) && alias && alias -p && shopt -u expand_aliases && rm -rf "$TMPD"',
                'for f in a.txt b.txt; do alias; alias -p; shopt -u expand_aliases; rm -f /tmp/$f; done',
            ):
                with self.subTest(r4_allow=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art, env=safe_env).get("decision"), "allow")
            c4_force_ask = [
                f'WT="{wt}"\nchmod -R 0755 "$WT/a"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nchmod +x "$WT/a"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nchmod --reference=/etc/hosts "$WT/a"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nchmod 0755 "$WT/a" -R\nrm -rf "$WT/src"',
            ]
            for cmd in c4_force_ask:
                with self.subTest(c4_chmod=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art).get("decision"), "force_ask")
            r3_03_04_blocked = [
                # SEC-R3-03(a): bare executable names only in _is_readonly_lit_cmd
                f'WT="{wt}"\n/tmp/evil/ls "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\n/tmp/evil/git status\nrm -rf "$WT/src"',
                f'WT="{wt}"\n/tmp/evil/chmod 0755 "$WT/a"\nrm -rf "$WT/src"',
                f'WT="{wt}"\n/tmp/evil/python3 - << \'EOF\'\nprint(1)\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\nenv -i /tmp/evil/ls "$WT"\nrm -rf "$WT/src"',
                # SEC-R3-03(b): prefix env / env wrapper / standalone hijack assignments
                f'WT="{wt}"\nPATH=/tmp/evil\nls "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nPATH=/tmp/evil ls "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nenv PATH=/tmp/evil ls "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nLD_PRELOAD=/tmp/evil.so ls "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nDYLD_INSERT_LIBRARIES=/tmp/evil.dylib\nls "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nPAGER=/tmp/evil\ngit log\nrm -rf "$WT/src"',
                f'WT="{wt}"\nBASH_ENV=/tmp/evil\nrm -rf "$WT/src"',
                f'WT="{wt}"\nENV=/tmp/evil\nrm -rf "$WT/src"',
                f'WT="{wt}"\nCDPATH=/tmp/evil\nrm -rf "$WT/src"',
                f'WT="{wt}"\nGIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=/tmp/evil git status\nrm -rf "$WT/src"',
                f'WT="{wt}"\nGIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=/tmp/evil\ngit status\nrm -rf "$WT/src"',
                f'WT="{wt}"\nsudo -u root env ls "$WT"\nrm -rf "$WT/src"',
                # SEC-R3-03(c): reject git -C <path> unless exact "."
                f'WT="{wt}"\ngit -C /tmp/evil status\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit -C/tmp/evil status\nrm -rf "$WT/src"',
                f'WT="{wt}"\ngit -C . -C /tmp/evil status\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nsubprocess.check_output(["git", "-C", "/tmp/evil", "diff"])\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\npython3 - << \'EOF\'\nimport subprocess\nsubprocess.check_output(["git", "-C/tmp/evil", "diff"])\nEOF\nrm -rf "$WT/src"',
                # SEC-R3-04: alias name=val and shopt -s expand_aliases
                f'shopt -s expand_aliases; f() {{ WT=/etc; }}; WT="{wt}" && alias g=f && g && rm -rf "$WT/b"',
                f'WT="{wt}"\nshopt -s expand_aliases\necho ok\nrm -rf "$WT/b"',
                f'WT="{wt}"\nalias g=f\necho ok\nrm -rf "$WT/b"',
                f'WT="{wt}" && shopt -qs expand_aliases && rm -rf "$WT/b"',
                f'shopt -s expand_aliases\nalias echo=\'TMPD=/etc\'\nWT="{wt}"\necho ok\nrm -rf "$WT/b"',
                'TMPD=$(mktemp -d) && alias g=f && rm -rf "$TMPD"',
                'TMPD=$(mktemp -d) && shopt -s expand_aliases && rm -rf "$TMPD"',
            ]
            for cmd in r3_03_04_blocked:
                with self.subTest(r4_blocked=cmd):
                    self.assertIn(self.run_guard(cmd, artifact_dir=art, env=safe_env).get("decision"), ("force_ask", "deny"))

    def test_12_v441_final_c1_c2_c3_sec_r4_03_regressions(self):
        """Regression tests for C-1, C-2, C-3, and SEC-R4-03."""
        with tempfile.TemporaryDirectory() as base:
            art = os.path.join(base, "brain", "11111111-1111-1111-1111-111111111111")
            wt = os.path.join(base, "scratch", "proj", "a")
            os.makedirs(wt, exist_ok=True)
            blocked = [
                # C-1: alias/expand_aliases taints both && and \n
                f'shopt -s expand_aliases\nalias echo=\'WT=/NONEXISTENT; true\'\nWT="{wt}" && echo ok && rm -rf "$WT/b"',
                f'shopt -s expand_aliases\nalias echo=\'WT=/NONEXISTENT; true\'\nWT="{wt}"\necho ok\nrm -rf "$WT/b"',
                f'alias echo=\'WT=/NONEXISTENT; true\'\nWT="{wt}" && echo ok && rm -rf "$WT/b"',
                # C-2: hijack assign before WT && ... taints lit_fs_tainted even when lit_subpath_vars is empty
                f'PATH=/tmp/evil\nWT="{wt}" && ls "$WT" && rm -rf "$WT/src"',
                'PATH=/tmp/evil\nWT="/tmp/v441_c2_lit" && echo ok && rm -f "$WT/a.txt"',
                f'HOME=/tmp/evil\nWT="{wt}" && ls "$WT" && rm -rf "$WT/src"',
                f'WT="{wt}"\nPATH=/tmp/evil\nrm -rf "$WT/src"',
                # C-3: HOME, XDG_CONFIG_HOME, PYTHON*
                f'WT="{wt}"\nHOME=/tmp/evil\ngit status\nrm -rf "$WT/src"',
                f'WT="{wt}"\nXDG_CONFIG_HOME=/tmp/evil\ngit status\nrm -rf "$WT/src"',
                f'WT="{wt}"\nPYTHONPATH=/tmp/evil\npython3 - << \'EOF\'\nprint(1)\nEOF\nrm -rf "$WT/src"',
                f'WT="{wt}"\nPYTHONHOME=/tmp/evil\nrm -rf "$WT/src"',
                f'WT="{wt}"\nPYTHONSTARTUP=/tmp/evil\nrm -rf "$WT/src"',
                # SEC-R4-03: printf -v / param assign / arith / cd outside subshell
                f'WT="{wt}"\nprintf -v PATH /tmp/evil\nls "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nprintf -vPATH /tmp/evil\nls "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nprintf -Xv PATH /tmp/evil\nls "$WT"\nrm -rf "$WT/src"',
                f'WT="{wt}"\nprintf -v HOME /tmp/evil\nrm -rf "$WT/src"',
                f'WT="{wt}"\nprintf -v PYTHONPATH /tmp/evil\nrm -rf "$WT/src"',
                f'printf -v PATH /tmp/evil\nWT="{wt}" && ls "$WT" && rm -rf "$WT/src"',
                f': "${{PATH:=/tmp/evil}}"\nWT="{wt}" && ls "$WT" && rm -rf "$WT/src"',
                f'((PATH=1))\nWT="{wt}" && ls "$WT" && rm -rf "$WT/src"',
                f'WT="{wt}"\n: "${{HOME:=/tmp/evil}}"\nrm -rf "$WT/src"',
                f'WT="{wt}"\ncd /tmp/evil\nrm -rf "$WT/src"',
                f'WT="{wt}"\n{{ cd /tmp/evil; }}\nrm -rf "$WT/src"',
            ]
            for cmd in blocked:
                with self.subTest(v441_final_blocked=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art).get("decision"), "force_ask", cmd)
            for cmd in (
                f'WT="{wt}"\n(cd "$WT" && echo ok)\nrm -rf "$WT/src"',
                f'WT="{wt}"\nprintf "%s\\n" ok\nprintf -- -v\nrm -rf "$WT/src"',
            ):
                with self.subTest(v441_final_safe=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art).get("decision"), "allow", cmd)

    def test_13_sec_r5_02_03_c1_regressions(self):
        """Regression tests for C-1 / SEC-R5-02 (whole-var taint) and SEC-R5-03 (subshell cd_dirty)."""
        with tempfile.TemporaryDirectory() as base:
            art = os.path.join(base, "brain", "11111111-1111-1111-1111-111111111111")
            wt = os.path.join(base, "scratch", "proj", "a")
            os.makedirs(wt, exist_ok=True)
            safe_env = {**os.environ, "TMPDIR": "/tmp"}
            taint_prefixes = (
                "alias echo='WT=/NONEXISTENT; true'",
                "shopt -s expand_aliases",
                "PATH=/tmp/evil",
                "HOME=/tmp/evil",
                "XDG_CONFIG_HOME=/tmp/evil",
                "printf -v PATH /tmp/evil",
                ': "${GIT_EXTERNAL_DIFF:=/tmp/evil}"',
            )
            blocked = []
            for pfx in taint_prefixes:
                blocked.append(f'{pfx}\nWT="{wt}"\nrm -rf "$WT"')
                blocked.append(f'{pfx}\nWT="{wt}" && rm -rf "${{WT:?}}/b"')
            blocked.extend([
                'alias echo="TMPD=/NONEXISTENT"\nTMPD=$(mktemp -d) && rm -rf "$TMPD"',
                'shopt -s expand_aliases\nTMPD=$(mktemp -d) && rm -rf "$TMPD"',
                f'WT="{wt}"\n(cd /tmp/evil && git -C . status)\nrm -rf "$WT/src"',
                f'WT="{wt}"\n(cd /tmp/evil && {{ git -C . status; }})\nrm -rf "$WT/src"',
                f'WT="{wt}"\n(cd /tmp/evil && git -C . status && rm -rf "$WT/src")',
                f'WT="{wt}"\n(cd /tmp/evil && python3 - << \'EOF\'\nimport subprocess\nprint(subprocess.check_output(["git", "-C", ".", "diff"]))\nEOF\n)\nrm -rf "$WT/src"',
                f'(cd /tmp/evil && WT="{wt}" && git -C . status && rm -rf "$WT/src")',
            ])
            for cmd in blocked:
                with self.subTest(r5_blocked=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art, env=safe_env).get("decision"), "force_ask", cmd)
            for cmd in (
                f'WT="{wt}"\n(cd "$WT" && echo ok)\nrm -rf "$WT/src"',
                f'WT="{wt}"\n(cd "$WT" && echo ok)\ngit -C . status\nrm -rf "$WT/src"',
            ):
                with self.subTest(r5_safe=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art, env=safe_env).get("decision"), "allow", cmd)

    def test_14_sec_r6_02_03_regressions(self):
        """Regression tests for SEC-R6-02 (';'-terminated lit_subpath_vars) and SEC-R6-03 (hijack env clear_safe_vars)."""
        with tempfile.TemporaryDirectory() as base:
            art = os.path.join(base, "brain", "11111111-1111-1111-1111-111111111111")
            wt = os.path.join(base, "scratch", "proj", "a")
            os.makedirs(wt, exist_ok=True)
            safe_env = {**os.environ, "TMPDIR": "/tmp"}
            blocked = [
                # SEC-R6-02: ';'-terminated WT
                f'WT="{wt}"; ln -s /victim "$WT"; rm -rf "${{WT:?}}/b"',
                f'WT="{wt}"; PATH=/tmp/evil; rm -rf "$WT"',
                f'WT="{wt}"; printf -v PATH /tmp/evil; rm -rf "${{WT:?}}/b"',
                f'WT="{wt}"; : "${{GIT_EXTERNAL_DIFF:=/tmp/evil}}"; rm -rf "${{WT:?}}/b"',
                f'WT="{wt}"; HOME=/tmp/evil; rm -rf "$WT"',
                f'WT="{wt}"; XDG_CONFIG_HOME=/tmp/evil; rm -rf "$WT"',
                # SEC-R6-03: hijack env clears/taints TMPD/TMPF
                'PATH=/tmp/evil\nTMPD=$(mktemp -d) && rm -rf "$TMPD"',
                'printf -v PATH /tmp/evil\nTMPD=$(mktemp -d) && rm -rf "$TMPD"',
                'PATH=/tmp/evil\nTMPF=$(mktemp) && rm -f "$TMPF"',
                'HOME=/tmp/evil\nTMPD=$(mktemp -d) && rm -rf "$TMPD"',
                ': "${GIT_EXTERNAL_DIFF:=/tmp/evil}"\nTMPD=$(mktemp -d) && rm -rf "$TMPD"',
                'TMPD=$(mktemp -d) && PATH=/tmp/evil && rm -rf "$TMPD"',
            ]
            for cmd in blocked:
                with self.subTest(r6_blocked=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art, env=safe_env).get("decision"), "force_ask", cmd)

    def test_15_sec_r7_01_regressions(self):
        """Regression tests for SEC-R7-01 (export/declare/typeset literal vars tracked in lit_subpath_vars)."""
        with tempfile.TemporaryDirectory() as base:
            art = os.path.join(base, "brain", "11111111-1111-1111-1111-111111111111")
            wt = os.path.join(base, "scratch", "proj", "a")
            os.makedirs(wt, exist_ok=True)
            lt = "/tmp/r7_lit_probe"
            safe_env = {**os.environ, "TMPDIR": "/tmp"}
            blocked = [
                f'export WT="{wt}"; mv "{wt}" /tmp/bak; ln -s /victim "{wt}"; rm -rf "${{WT:?}}/b"',
                f'declare WT="{wt}"; ln -s /victim "$WT"; rm -rf "${{WT:?}}/b"',
                f'declare -x WT="{wt}"; ln -s /victim "$WT"; rm -rf "$WT"',
                f'typeset WT="{wt}"; touch "$WT/x"; rm -rf "${{WT:?}}/b"',
                f'export LT="{lt}"; ln -s /victim "$LT"; rm -rf "${{LT:?}}/b"',
                f'export WT="{wt}" && mv "{wt}" /tmp/bak && ln -s /victim "{wt}" && rm -rf "${{WT:?}}/b"',
                f'WT="{wt}"; export WT; ln -s /victim "$WT"; rm -rf "${{WT:?}}/b"',
                f'export WT="{wt}"\nrm "$WT/node_modules"',
            ]
            for cmd in blocked:
                with self.subTest(r7_blocked=cmd):
                    self.assertEqual(self.run_guard(cmd, artifact_dir=art, env=safe_env).get("decision"), "force_ask", cmd)

    def test_5_ast_and_loc_budgets(self):
        local_deps = {
            "shell_scan_ops", "shell_tokens", "shell_subst_guard",
            "tmpdir_guard", "mktemp_guard", "shell_guard", "guard_common",
            "python_inline_guard", "watch_helpers", "watch_transcript_io",
        }
        for name in ("tmpdir_guard.py", "mktemp_guard.py", "shell_guard.py", "shell_tokens.py", "watch_helpers.py", "mpm-live-watch.py"):
            _assert_ast_budget(self, os.path.join(SCRIPTS_DIR, name), local_deps)

    @unittest.skipUnless(os.path.isfile(SCAN_RESULTS), "scan_results.json not present")
    def test_6_replay_exact_scan_results_commands(self):
        with open(SCAN_RESULTS, "r", encoding="utf-8") as f:
            prompts = json.load(f)["primary_9acdc97b_tree"]["live_db_prompts"]
        expected = {
            ("9acdc97b", 228): "allow",
            ("9acdc97b", 358): "allow",
            ("9acdc97b", 434): "allow",
            # 14bab68e:46 runs non-constant ["git", "-C", repo, "diff", "-U0", *extra]
            # and executes ./node_modules/.bin/tsc on a symlinked node_modules; fail closed under R2-03/R2-05.
            ("14bab68e", 46): "force_ask",
            ("1904930c", 5): "allow",
            # 1c4789f1:17 has BOTH real line-1 execution after <<'PYEOF' && \ and
            # conditional TMPD="$(mktemp -d)" before unconditional rm -rf "$TMPD".
            ("1c4789f1", 17): "force_ask",
        }
        for (cid_prefix, step_idx), want in expected.items():
            item = next(x for x in prompts if x["cid"].startswith(cid_prefix) and x["step_idx"] == step_idx)
            art = f"/Users/iceraven/.gemini/antigravity/brain/{item['cid']}"
            got = self.run_guard(item["cmd"], artifact_dir=art, cwd="/Users/iceraven/Projects/deepview").get("decision")
            with self.subTest(replay=f"{cid_prefix}:{step_idx}"):
                self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main()
