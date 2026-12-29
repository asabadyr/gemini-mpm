#!/usr/bin/env python3
"""Unit and end-to-end git tests for mpm-git-guard.py review-trailer."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GIT_GUARD_SCRIPT = os.path.join(REPO_DIR, "scripts", "mpm-git-guard.py")


class TestReviewTrailer(unittest.TestCase):
    """Test suite for reviewer-only commit/PR/merge audit trailer generation."""

    def run_trailer(self, *args: str) -> subprocess.CompletedProcess:
        """Invoke mpm-git-guard.py review-trailer with provided arguments."""
        return subprocess.run(
            [sys.executable, GIT_GUARD_SCRIPT, "review-trailer", *args],
            text=True,
            capture_output=True,
        )

    def test_single_reviewer_text_without_round(self):
        proc = self.run_trailer("--reviewer", "code-critic:Gemini Carbon:High")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            proc.stdout.strip().splitlines(),
            [
                "Reviewed-By-Model: code-critic | Gemini Carbon (High)",
                "Review-Verdict: APPROVE",
            ],
        )

    def test_multi_reviewer_with_round_and_whitespace_trim(self):
        proc = self.run_trailer(
            "--reviewer", " Code-Critic : Gemini Carbon : High ",
            "--reviewer", "security-auditor:Gemini Carbon:High",
            "--verdict", "APPROVE",
            "--round", "2",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            proc.stdout.strip().splitlines(),
            [
                "Reviewed-By-Model: code-critic | Gemini Carbon (High)",
                "Reviewed-By-Model: security-auditor | Gemini Carbon (High)",
                "Review-Verdict: APPROVE",
                "Review-Round: 2",
            ],
        )

    def test_deduplicates_identical_reviewers_preserving_order(self):
        proc = self.run_trailer(
            "--reviewer", "code-critic:Gemini Carbon:High",
            "--reviewer", "security-auditor:pro:High",
            "--reviewer", "CODE-CRITIC:Gemini Carbon:High",
            "--round", "1",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            proc.stdout.strip().splitlines(),
            [
                "Reviewed-By-Model: code-critic | Gemini Carbon (High)",
                "Reviewed-By-Model: security-auditor | pro (High)",
                "Review-Verdict: APPROVE",
                "Review-Round: 1",
            ],
        )

    def test_json_format_output(self):
        proc = self.run_trailer(
            "--reviewer", "code-critic:Gemini Carbon:High",
            "--reviewer", "incident-verifier:pro:High",
            "--round", "3",
            "--format", "json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        expected_trailers = [
            "Reviewed-By-Model: code-critic | Gemini Carbon (High)",
            "Reviewed-By-Model: incident-verifier | pro (High)",
            "Review-Verdict: APPROVE",
            "Review-Round: 3",
        ]
        self.assertEqual(payload["trailers"], expected_trailers)
        expected_args = []
        for line in expected_trailers:
            expected_args.extend(["--trailer", line])
        self.assertEqual(payload["git_args"], expected_args)

    def _load_module(self):
        spec_obj = importlib.util.spec_from_file_location("mpm_git_guard", GIT_GUARD_SCRIPT)
        mod = importlib.util.module_from_spec(spec_obj)
        spec_obj.loader.exec_module(mod)
        return mod

    def test_all_allowed_reviewer_roles_accepted(self):
        allowed = (
            "code-critic",
            "security-auditor",
            "incident-verifier",
            "business-critic",
            "victory-auditor",
            "reviewer",
            "challenger",
        )
        for role in allowed:
            proc = self.run_trailer("--reviewer", f"{role}:pro:High")
            self.assertEqual(proc.returncode, 0, f"Role '{role}' rejected: {proc.stderr}")
            self.assertIn(f"Reviewed-By-Model: {role} | pro (High)", proc.stdout)

    def test_normalizes_underscore_role_to_canonical_hyphen(self):
        proc = self.run_trailer(
            "--reviewer", "victory_auditor:Gemini Carbon:High",
            "--reviewer", "VICTORY-AUDITOR:Gemini Carbon:High",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            proc.stdout.strip().splitlines(),
            [
                "Reviewed-By-Model: victory-auditor | Gemini Carbon (High)",
                "Review-Verdict: APPROVE",
            ],
        )

    def test_rejects_maker_worker_orchestrator_and_unknown_roles(self):
        banned = (
            "maker",
            "worker",
            "implementer",
            "developer",
            "executor",
            "orchestrator",
            "author",
            "teamwork_worker",
            "unknown-role",
        )
        for role in banned:
            proc = self.run_trailer("--reviewer", f"{role}:Gemini Neon:High")
            self.assertEqual(proc.returncode, 1, f"Expected exit 1 for role '{role}'")
            self.assertIn("banned", proc.stderr.lower())

    def test_rejects_non_approve_verdicts(self):
        for verdict in ("BLOCK", "WARN", "REJECT", "approve", ""):
            proc = self.run_trailer("--reviewer", "code-critic:pro:High", "--verdict", verdict)
            self.assertNotEqual(proc.returncode, 0, f"Expected non-zero for verdict '{verdict}'")

    def test_rejects_bad_arity_empty_fields_and_length_caps(self):
        bad_specs = (
            "code-critic:pro",
            "code-critic:pro:High:extra",
            ":pro:High",
            "code-critic::High",
            "code-critic:pro:",
            "code-critic:" + ("m" * 65) + ":High",
            "code-critic:pro:" + ("e" * 25),
        )
        for spec in bad_specs:
            proc = self.run_trailer("--reviewer", spec)
            self.assertEqual(proc.returncode, 1, f"Expected exit 1 for spec '{spec}'")

        leaked_token = "sk-" + ("Z9y8X7w6V5u4" * 2)
        proc = self.run_trailer("--reviewer", f"code-critic:{leaked_token}")
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn(leaked_token, proc.stderr)
        self.assertIn("2 colon-separated fields", proc.stderr)

    def test_rejects_control_chars_newlines_bidi_parens_and_pipe_injection(self):
        injected = (
            "code-critic:Gemini\nEvil:High",
            "code-critic:Gemini:High\nSigned-off-by: Evil <e@x.test>",
            "code-critic:Gemini\rCarbon:High",
            "code-critic:Gemini\tCarbon:High",
            "code-critic:Gemini\x1b[31m:High",
            "code-critic:Gemini\x7f:High",
            "code-critic:Gemini\x85Carbon:High",
            "code-critic:Gemini\u2028Carbon:High",
            "code-critic:Gemini\u2029Carbon:High",
            "code-critic:Gemini\u202eCarbon:High",
            "code-critic:Gemini|Evil:High",
            "code-critic:Gemini:High|Extra",
            "code-critic:pro (High):High",
            "code-critic:pro:High (fake)",
        )
        for spec in injected:
            proc = self.run_trailer("--reviewer", spec)
            self.assertEqual(proc.returncode, 1, f"Expected exit 1 for injected spec {spec!r}")

        # POSIX execve forbids embedded NUL in argv; verify _parse_reviewer_spec rejects it directly.
        mod = self._load_module()
        with self.assertRaises(ValueError):
            mod._parse_reviewer_spec("code-critic:Gemini\x00Carbon:High")

    def test_rejects_secret_patterns(self):
        sk_token = "sk-" + ("A1b2C3d4E5f6" * 2)
        ghp_token = "ghp_" + ("1234567890" * 3)
        for bad_spec in (
            f"code-critic:{sk_token}:High",
            f"code-critic:pro:{ghp_token[:24]}",
        ):
            proc = self.run_trailer("--reviewer", bad_spec)
            self.assertEqual(proc.returncode, 1, f"Expected exit 1 for secret spec {bad_spec!r}")
            self.assertIn("secret", proc.stderr.lower())

    def test_rejects_out_of_range_and_non_int_round(self):
        for bad_round in ("0", "-1", "100", "999"):
            proc = self.run_trailer("--reviewer", "code-critic:pro:High", "--round", bad_round)
            self.assertEqual(proc.returncode, 1, f"Expected exit 1 for round '{bad_round}'")
        for non_int in ("true", "1.5", "abc"):
            proc = self.run_trailer("--reviewer", "code-critic:pro:High", "--round", non_int)
            self.assertNotEqual(proc.returncode, 0, f"Expected non-zero for round '{non_int}'")

        mod = self._load_module()
        with self.assertRaises(ValueError):
            mod._build_review_trailers([("code-critic", "pro", "High")], "APPROVE", True)
        with self.assertRaises(ValueError):
            mod._build_review_trailers([("code-critic", "pro", "High")], "APPROVE", False)
        with self.assertRaises(ValueError):
            mod._build_review_trailers([("code-critic", "pro", "High")], "APPROVE", 0)
        with self.assertRaises(ValueError):
            mod._build_review_trailers([("code-critic", "pro", "High")], "APPROVE", 100)

    def test_end_to_end_git_commit_trailers(self):
        proc = self.run_trailer(
            "--reviewer", "code-critic:Gemini Carbon:High",
            "--reviewer", "security-auditor:pro:High",
            "--verdict", "APPROVE",
            "--round", "1",
            "--format", "json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        git_args = json.loads(proc.stdout)["git_args"]

        with tempfile.TemporaryDirectory() as tmp_repo:
            env = {
                **os.environ,
                "GIT_AUTHOR_NAME": "Test User",
                "GIT_AUTHOR_EMAIL": "test@example.com",
                "GIT_COMMITTER_NAME": "Test User",
                "GIT_COMMITTER_EMAIL": "test@example.com",
            }
            subprocess.run(["git", "init", tmp_repo], check=True, capture_output=True, text=True, env=env)
            sample = os.path.join(tmp_repo, "sample.txt")
            with open(sample, "w", encoding="utf-8") as f:
                f.write("hello\n")
            subprocess.run(["git", "-C", tmp_repo, "add", "sample.txt"], check=True, capture_output=True, env=env)
            commit = subprocess.run(
                ["git", "-C", tmp_repo, "commit", "-m", "feat: sample change", *git_args],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(commit.returncode, 0, commit.stderr)

            log_reviewers = subprocess.run(
                ["git", "-C", tmp_repo, "log", "-1", "--format=%(trailers:key=Reviewed-By-Model)"],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(
                log_reviewers.stdout.strip().splitlines(),
                [
                    "Reviewed-By-Model: code-critic | Gemini Carbon (High)",
                    "Reviewed-By-Model: security-auditor | pro (High)",
                ],
            )
            log_verdict = subprocess.run(
                ["git", "-C", tmp_repo, "log", "-1", "--format=%(trailers:key=Review-Verdict,valueonly)"],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(log_verdict.stdout.strip(), "APPROVE")
            log_round = subprocess.run(
                ["git", "-C", tmp_repo, "log", "-1", "--format=%(trailers:key=Review-Round,valueonly)"],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(log_round.stdout.strip(), "1")


def _init_git_repo(repo_dir: str) -> str:
    """Initialize a temporary git repo with one commit and return HEAD SHA."""
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Test User",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test User",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    subprocess.run(["git", "init", repo_dir], check=True, capture_output=True, text=True, env=env)
    with open(os.path.join(repo_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write("init\n")
    subprocess.run(["git", "-C", repo_dir, "add", "README.md"], check=True, capture_output=True, env=env)
    subprocess.run(["git", "-C", repo_dir, "commit", "-m", "init"], check=True, capture_output=True, env=env)
    head = subprocess.run(["git", "-C", repo_dir, "rev-parse", "HEAD"], check=True, capture_output=True, text=True, env=env)
    return head.stdout.strip().lower()


def _run_guard(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, GIT_GUARD_SCRIPT, *args], text=True, capture_output=True)


class TestReviewConfig(unittest.TestCase):
    """Test suite for mpm-git-guard.py review-config."""

    def test_unset_set_on_off_preserves_other_keys_and_mode(self):
        with tempfile.TemporaryDirectory() as tmp_repo:
            proc = _run_guard("review-config", "--repo", tmp_repo)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            unset = json.loads(proc.stdout)
            self.assertEqual(unset["state"], "unset")
            self.assertIsNone(unset["review_trailers_in_commit"])
            self.assertFalse(unset["audit_gitignored"])
            self.assertEqual(unset["gitignore_hint"], ".agents/audit/")

            cfg_path = os.path.join(tmp_repo, ".agents", "mpm-config.json")
            os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"custom_key": "keep-me", "nested": {"n": 7}}, f)

            on_proc = _run_guard("review-config", "--repo", tmp_repo, "--trailers", "on")
            self.assertEqual(on_proc.returncode, 0, on_proc.stderr)
            on_out = json.loads(on_proc.stdout)
            self.assertEqual(on_out["state"], "on")
            self.assertIs(on_out["review_trailers_in_commit"], True)
            self.assertEqual(os.stat(cfg_path).st_mode & 0o777, 0o644)
            with open(cfg_path, "r", encoding="utf-8") as f:
                raw = f.read()
            self.assertTrue(raw.endswith("\n"))
            saved = json.loads(raw)
            self.assertEqual(saved["custom_key"], "keep-me")
            self.assertEqual(saved["nested"], {"n": 7})
            self.assertIs(saved["review_trailers_in_commit"], True)

            off_proc = _run_guard("review-config", "--repo", tmp_repo, "--trailers", "off")
            self.assertEqual(off_proc.returncode, 0, off_proc.stderr)
            off_out = json.loads(off_proc.stdout)
            self.assertEqual(off_out["state"], "off")
            self.assertIs(off_out["review_trailers_in_commit"], False)
            with open(cfg_path, "r", encoding="utf-8") as f:
                self.assertEqual(json.load(f)["custom_key"], "keep-me")
            self.assertFalse(os.path.exists(os.path.join(tmp_repo, ".gitignore")))

    def test_malformed_non_dict_and_non_bool_fail_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp_repo:
            cfg_path = os.path.join(tmp_repo, ".agents", "mpm-config.json")
            os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
            for payload in ("{bad json", "[]", '"on"', '{"review_trailers_in_commit": "true"}', '{"review_trailers_in_commit": 1}'):
                with open(cfg_path, "w", encoding="utf-8") as f:
                    f.write(payload)
                proc = _run_guard("review-config", "--repo", tmp_repo)
                self.assertEqual(proc.returncode, 1, f"Expected exit 1 for {payload!r}")
                if payload in ("{bad json", "[]", '"on"'):
                    wr = _run_guard("review-config", "--repo", tmp_repo, "--trailers", "on")
                    self.assertEqual(wr.returncode, 1, f"Expected write exit 1 for {payload!r}")

    def test_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp_repo, tempfile.TemporaryDirectory() as outside:
            target = os.path.join(outside, "evil.json")
            with open(target, "w", encoding="utf-8") as f:
                f.write('{"review_trailers_in_commit": true}\n')
            agents_dir = os.path.join(tmp_repo, ".agents")
            os.makedirs(agents_dir, exist_ok=True)
            os.symlink(target, os.path.join(agents_dir, "mpm-config.json"))
            self.assertEqual(_run_guard("review-config", "--repo", tmp_repo).returncode, 1)
            self.assertEqual(_run_guard("review-config", "--repo", tmp_repo, "--trailers", "off").returncode, 1)

        with tempfile.TemporaryDirectory() as tmp_repo, tempfile.TemporaryDirectory() as outside:
            os.symlink(outside, os.path.join(tmp_repo, ".agents"))
            self.assertEqual(_run_guard("review-config", "--repo", tmp_repo).returncode, 1)
            self.assertEqual(_run_guard("review-config", "--repo", tmp_repo, "--trailers", "on").returncode, 1)

    def test_audit_gitignored_detection_git_and_non_git(self):
        with tempfile.TemporaryDirectory() as tmp_repo:
            _init_git_repo(tmp_repo)
            before = json.loads(_run_guard("review-config", "--repo", tmp_repo).stdout)
            self.assertFalse(before["audit_gitignored"])
            self.assertEqual(before["gitignore_hint"], ".agents/audit/")
            with open(os.path.join(tmp_repo, ".gitignore"), "w", encoding="utf-8") as f:
                f.write(".agents/audit/\n")
            after = json.loads(_run_guard("review-config", "--repo", tmp_repo).stdout)
            self.assertTrue(after["audit_gitignored"])
            self.assertNotIn("gitignore_hint", after)

        with tempfile.TemporaryDirectory() as non_git:
            self.assertFalse(json.loads(_run_guard("review-config", "--repo", non_git).stdout)["audit_gitignored"])
            with open(os.path.join(non_git, ".gitignore"), "w", encoding="utf-8") as f:
                f.write(".agents/audit/\n")
            self.assertTrue(json.loads(_run_guard("review-config", "--repo", non_git).stdout)["audit_gitignored"])


class TestReviewLog(unittest.TestCase):
    """Test suite for mpm-git-guard.py review-log."""

    def test_record_explicit_sha_dedup_and_no_maker_keys(self):
        with tempfile.TemporaryDirectory() as tmp_repo:
            proc = _run_guard(
                "review-log", "--repo", tmp_repo,
                "--reviewer", "code_critic:Gemini Carbon:High",
                "--reviewer", "CODE-CRITIC:Gemini Carbon:High",
                "--reviewer", "security-auditor:pro:High",
                "--commit", "AbCdEf1234",
                "--branch", "feat/audit",
                "--round", "2",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            entry = json.loads(proc.stdout)
            self.assertTrue(entry["ts"].endswith("Z"))
            self.assertEqual(entry["commit"], "abcdef1234")
            self.assertEqual(entry["branch"], "feat/audit")
            self.assertEqual(entry["verdict"], "APPROVE")
            self.assertEqual(entry["round"], 2)
            self.assertIs(entry["trailers_in_commit"], False)
            self.assertEqual(
                entry["reviewers"],
                [
                    {"role": "code-critic", "model": "Gemini Carbon", "effort": "High"},
                    {"role": "security-auditor", "model": "pro", "effort": "High"},
                ],
            )
            log_path = os.path.join(tmp_repo, ".agents", "audit", "review-log.jsonl")
            with open(log_path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
            self.assertEqual(len(lines), 1)
            for forbidden in ("maker", "worker", "implementer", "orchestrator"):
                self.assertNotIn(forbidden, lines[0].lower())

    def test_record_defaults_head_and_reads_config_flag(self):
        with tempfile.TemporaryDirectory() as tmp_repo:
            head_sha = _init_git_repo(tmp_repo)
            self.assertEqual(_run_guard("review-config", "--repo", tmp_repo, "--trailers", "on").returncode, 0)
            proc = _run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            entry = json.loads(proc.stdout)
            self.assertEqual(entry["commit"], head_sha)
            self.assertTrue(entry["branch"])
            self.assertIs(entry["trailers_in_commit"], True)

            override = _run_guard(
                "review-log", "--repo", tmp_repo,
                "--reviewer", "code-critic:pro:High",
                "--trailers-in-commit", "false",
            )
            self.assertEqual(override.returncode, 0, override.stderr)
            self.assertIs(json.loads(override.stdout)["trailers_in_commit"], False)

        with tempfile.TemporaryDirectory() as non_git:
            proc = _run_guard("review-log", "--repo", non_git, "--reviewer", "code-critic:pro:High")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            entry = json.loads(proc.stdout)
            self.assertIsNone(entry["commit"])
            self.assertEqual(entry["branch"], "")

    def test_rejects_banned_roles_bad_commit_secrets_and_invalid_modes(self):
        with tempfile.TemporaryDirectory() as tmp_repo:
            self.assertEqual(_run_guard("review-log", "--repo", tmp_repo).returncode, 1)
            self.assertEqual(
                _run_guard("review-log", "--repo", tmp_repo, "--query", "--reviewer", "code-critic:pro:High").returncode,
                1,
            )
            for role in ("maker", "worker", "implementer", "orchestrator"):
                self.assertEqual(
                    _run_guard("review-log", "--repo", tmp_repo, "--reviewer", f"{role}:pro:High").returncode,
                    1,
                )
            for bad_sha in ("abc", "zzzzzzz", "a" * 41):
                self.assertEqual(
                    _run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High", "--commit", bad_sha).returncode,
                    1,
                )
            self.assertEqual(
                _run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High", "--branch", "sk-" + "A1b2C3d4E5f6").returncode,
                1,
            )
            cfg_path = os.path.join(tmp_repo, ".agents", "mpm-config.json")
            os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
            with open(cfg_path, "w", encoding="utf-8") as f:
                f.write("{broken")
            self.assertEqual(
                _run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High").returncode,
                1,
            )

    def test_symlink_escape_rejected_on_audit_dir_and_file(self):
        with tempfile.TemporaryDirectory() as tmp_repo, tempfile.TemporaryDirectory() as outside:
            os.makedirs(os.path.join(tmp_repo, ".agents"), exist_ok=True)
            os.symlink(outside, os.path.join(tmp_repo, ".agents", "audit"))
            self.assertEqual(_run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High").returncode, 1)
            self.assertEqual(_run_guard("review-log", "--repo", tmp_repo, "--query").returncode, 1)

        with tempfile.TemporaryDirectory() as tmp_repo, tempfile.TemporaryDirectory() as outside:
            audit_dir = os.path.join(tmp_repo, ".agents", "audit")
            os.makedirs(audit_dir, exist_ok=True)
            os.symlink(os.path.join(outside, "escaped.jsonl"), os.path.join(audit_dir, "review-log.jsonl"))
            self.assertEqual(_run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High").returncode, 1)
            self.assertEqual(_run_guard("review-log", "--repo", tmp_repo, "--query").returncode, 1)

    def test_query_missing_filters_newest_first_limit_and_corrupt_lines(self):
        with tempfile.TemporaryDirectory() as tmp_repo:
            empty = _run_guard("review-log", "--repo", tmp_repo, "--query")
            self.assertEqual(empty.returncode, 0, empty.stderr)
            self.assertEqual(
                json.loads(empty.stdout),
                {"count": 0, "total_matched": 0, "corrupt_lines": 0, "entries": []},
            )

            _run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High", "--commit", "1111aaaa", "--round", "1")
            _run_guard("review-log", "--repo", tmp_repo, "--reviewer", "security-auditor:pro:High", "--commit", "1111bbbb", "--round", "2")
            _run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High", "--commit", "2222cccc", "--round", "3")

            log_path = os.path.join(tmp_repo, ".agents", "audit", "review-log.jsonl")
            with open(log_path, "a", encoding="utf-8") as f:
                f.write("{not-valid-json\n")
                f.write("[1,2,3]\n")

            res = _run_guard("review-log", "--repo", tmp_repo, "--query", "--limit", "2")
            self.assertEqual(res.returncode, 0)
            self.assertIn("corrupt line", res.stderr.lower())
            data = json.loads(res.stdout)
            self.assertEqual(data["count"], 2)
            self.assertEqual(data["total_matched"], 3)
            self.assertEqual(data["corrupt_lines"], 2)
            self.assertEqual([e["commit"] for e in data["entries"]], ["2222cccc", "1111bbbb"])

            by_commit = json.loads(_run_guard("review-log", "--repo", tmp_repo, "--query", "--commit", "1111").stdout)
            self.assertEqual([e["commit"] for e in by_commit["entries"]], ["1111bbbb", "1111aaaa"])

            by_role = json.loads(_run_guard("review-log", "--repo", tmp_repo, "--query", "--role", "code_critic").stdout)
            self.assertEqual([e["commit"] for e in by_role["entries"]], ["2222cccc", "1111aaaa"])

            self.assertEqual(_run_guard("review-log", "--repo", tmp_repo, "--query", "--commit", "ab").returncode, 1)
            self.assertEqual(_run_guard("review-log", "--repo", tmp_repo, "--query", "--limit", "0").returncode, 1)
            self.assertEqual(_run_guard("review-log", "--repo", tmp_repo, "--query", "--limit", "501").returncode, 1)

    def test_rejects_trailing_newline_commit_and_in_repo_log_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp_repo:
            self.assertEqual(
                _run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High", "--commit", "abcdef1\n").returncode,
                1,
            )
            self.assertEqual(
                _run_guard("review-log", "--repo", tmp_repo, "--query", "--commit", "abcd\n").returncode,
                1,
            )

        with tempfile.TemporaryDirectory() as tmp_repo:
            audit_dir = os.path.join(tmp_repo, ".agents", "audit")
            os.makedirs(audit_dir, exist_ok=True)
            dangling_target = os.path.join(tmp_repo, "created_via_symlink.jsonl")
            os.symlink(dangling_target, os.path.join(audit_dir, "review-log.jsonl"))
            self.assertEqual(
                _run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High").returncode,
                1,
            )
            self.assertFalse(os.path.exists(dangling_target))

        with tempfile.TemporaryDirectory() as tmp_repo:
            readme = os.path.join(tmp_repo, "README.md")
            with open(readme, "w", encoding="utf-8") as f:
                f.write("original\n")
            audit_dir = os.path.join(tmp_repo, ".agents", "audit")
            os.makedirs(audit_dir, exist_ok=True)
            os.symlink(readme, os.path.join(audit_dir, "review-log.jsonl"))
            self.assertEqual(
                _run_guard("review-log", "--repo", tmp_repo, "--reviewer", "code-critic:pro:High").returncode,
                1,
            )
            with open(readme, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), "original\n")


if __name__ == "__main__":
    unittest.main()
