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


if __name__ == "__main__":
    unittest.main()
