#!/usr/bin/env python3
"""Unit and integration tests for Wave 1C (v4.4.1) mpm-live-watch false-positive fixes."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS_DIR = os.path.join(REPO_DIR, "scripts")
LIVE_WATCH_SCRIPT = os.path.join(SCRIPTS_DIR, "mpm-live-watch.py")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from watch_helpers import classify_error  # noqa: E402


def _run_watch(*extra_args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, LIVE_WATCH_SCRIPT, *extra_args],
        capture_output=True,
        text=True,
    )


class TestDoneOutputFalsePositiveFix(unittest.TestCase):
    """Tests ensuring DONE exit-0 stdout and read_file dumps do not trigger ERROR_LOOP."""

    def test_exit_zero_done_stdout_with_quoted_errors_returns_none(self):
        entry = {"type": "GENERIC", "status": "DONE"}
        samples = [
            "Command exited with code 0\n=== 9acdc97b_tree (34 files) ===\n  [2x] 'file does not exist'",
            (
                "Created At: 2026-12-29T23:45:00Z\n"
                "Completed At: 2026-12-29T23:45:01Z\n"
                "Command exited with code 0.\n\nCommand output:\n"
                "  [2x] 'file does not exist'\n"
                "  [1x] 'target content not found in edit_file'\n"
                "  [1x] 'must exactly match'\n"
                "Traceback (most recent call last):\n"
                "SyntaxError: invalid syntax\n"
                "Command exited with code 2\n"
                "The stream was interrupted\n"
                "tool call denied by pre-tool hook\n"
            ),
            "Command exited with code 0   \r\ntarget not found in edit_file",
            "Command exited with code 0",
            "Command exited with code 0.",
        ]
        for content in samples:
            self.assertIsNone(classify_error(entry, content, "", [], last_tool="run_command"), content)
            self.assertIsNone(classify_error({"status": "DONE"}, content, "", [], last_tool="run_command"), content)

    def test_exit_zero_done_still_flags_inline_error_in_thinking(self):
        entry = {"type": "GENERIC", "status": "DONE"}
        content = "Command exited with code 0\n\nCommand output:\nok"
        self.assertEqual(classify_error(entry, content, "The stream was interrupted", []), "stream_interrupted")
        self.assertEqual(classify_error(entry, content, "tool call denied by pre-tool hook", []), "hook_denied")

    def test_read_file_done_body_dumps_return_none(self):
        entry = {"type": "GENERIC", "status": "DONE"}
        body = (
            "Showing lines 1-546 of 546\n"
            'ERROR_SUBSTRINGS = ("The stream was interrupted", "tool call denied by pre-tool hook")\n'
            'return "edit_mismatch" if ("must exactly match" in low) else None\n'
            "Command exited with code 2\n"
            "Traceback (most recent call last):\n"
            "SyntaxError: invalid syntax\n"
        )
        self.assertIsNone(classify_error(entry, body, "", [], last_tool="read_file"))
        # SEC-08: strict tool-name matching rejects None and mismatched tools.
        self.assertEqual(classify_error(entry, body, "", [], last_tool=None), "stream_interrupted")
        self.assertEqual(classify_error(entry, body, "", [], last_tool="edit_file"), "stream_interrupted")
        self.assertEqual(classify_error(entry, body, "", [], last_tool="run_command"), "stream_interrupted")
        self.assertEqual(classify_error(entry, "Command exited with code 0\nThe stream was interrupted", "", [], last_tool=None), "stream_interrupted")
        self.assertEqual(classify_error(entry, "Command exited with code 0\nThe stream was interrupted", "", [], last_tool="edit_file"), "stream_interrupted")
        self.assertEqual(classify_error(entry, "Command exited with code 0\nThe stream was interrupted", "", [], last_tool="read_file"), "stream_interrupted")
        self.assertIsNone(classify_error(entry, "Showing lines 1-80 of 120 (truncated)\nThe stream was interrupted", "", [], last_tool="read_file"))
        self.assertIsNone(classify_error(entry, "Partial read (0-46080 bytes)\ntool call denied", "", [], last_tool="read_file"))
        self.assertIsNone(classify_error(entry, "Partial read (0-12 bytes)   \r\ntool call denied", "", [], last_tool="read_file"))
        self.assertIsNone(classify_error(entry, "Partial read (0-12 bytes)", "", [], last_tool="read_file"))
        # R2-06: strict Partial read (<start>-<end> bytes) header rejects forged suffixes/payloads.
        for forged in (
            "Partial read (not-a-range)\ntool call denied",
            "Partial read (0-100 bytes) extra text\ntool call denied",
            "Partial read (0-100 bytes) tool call denied",
            "Partial read (0-100)\ntool call denied",
        ):
            self.assertEqual(classify_error(entry, forged, "", [], last_tool="read_file"), "hook_denied", forged)
        self.assertEqual(
            classify_error(entry, body, "The stream was interrupted", [], last_tool="read_file"),
            "stream_interrupted",
        )
        # Non-read_file tool context does not suppress Showing lines text.
        self.assertEqual(
            classify_error(entry, "Showing lines 1-5 of 5\nCommand exited with code 2\nboom", "", [], last_tool="run_command"),
            "exit:2",
        )

    def test_real_errors_remain_strictly_detected(self):
        # 1. status == ERROR is never suppressed even with exit-0 or Showing lines header.
        err_entry = {"type": "GENERIC", "status": "ERROR"}
        self.assertEqual(classify_error(err_entry, "Command exited with code 0\nboom", "", []), "status:ERROR")
        self.assertEqual(classify_error(err_entry, "Showing lines 1-5 of 5\nThe stream was interrupted", "", [], last_tool="read_file"), "stream_interrupted")
        self.assertEqual(classify_error(err_entry, "Error: file does not exist", "", [], last_tool=None), "status:ERROR")
        self.assertEqual(classify_error(err_entry, "Error: file does not exist", "", [], last_tool="run_command"), "status:ERROR")
        self.assertEqual(classify_error(err_entry, "target content must exactly match", "", []), "edit_mismatch")

        # 2. Non-zero exit codes (1..255) remain detected even when status == DONE.
        done_entry = {"type": "GENERIC", "status": "DONE"}
        for code in (1, 2, 127, 255):
            self.assertEqual(
                classify_error(done_entry, f"Command exited with code {code}\nCommand exited with code 0\nfail", "", []),
                f"exit:{code}",
            )
        self.assertEqual(classify_error(done_entry, "Command exited with code 1\nSyntaxError: bad", "", []), "SyntaxError")
        self.assertEqual(classify_error(done_entry, "Command exited with code 01\nSyntaxError: bad", "", []), "SyntaxError")
        self.assertEqual(classify_error(done_entry, "Command exited with code 0: fake\nCommand exited with code 2", "", []), "exit:2")
        self.assertEqual(classify_error(done_entry, "stdout prefix\nCommand exited with code 2\nerr", "", []), "exit:2")

        # 3. Non-exit-0 DONE edit_file failures remain detected as edit_mismatch.
        self.assertEqual(classify_error(done_entry, "edit_file failed: target content not found", "", []), "edit_mismatch")
        self.assertEqual(classify_error(done_entry, "target content must exactly match existing text", "", []), "edit_mismatch")

        # 4. Synthetic read_file context must not suppress exit-0 spoof.
        self.assertEqual(
            classify_error(done_entry, "Command exited with code 0\nedit_file target not found", "", [], last_tool="read_file"),
            "edit_mismatch",
        )

        # 5. SYSTEM_MESSAGE / PLANNER_RESPONSE types are never exempted.
        for non_generic in ("SYSTEM_MESSAGE", "PLANNER_RESPONSE"):
            self.assertEqual(
                classify_error({"type": non_generic, "status": "DONE"}, "Command exited with code 0\nThe stream was interrupted", "", []),
                "stream_interrupted",
            )
            self.assertEqual(
                classify_error({"type": non_generic, "status": "DONE"}, "Showing lines 1-10 of 10\ntool call denied", "", []),
                "hook_denied",
            )

    def test_integration_three_done_scans_and_three_read_files_no_exit_12(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            entries = []
            for i in range(3):
                entries.append({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": f'"python3 scan_{i}.py"'}}]})
                entries.append({
                    "type": "GENERIC",
                    "status": "DONE",
                    "content": (
                        "Created At: 2026-12-29T23:45:00Z\n"
                        "Completed At: 2026-12-29T23:45:01Z\n"
                        "Command exited with code 0.\n\nCommand output:\n"
                        f"=== 9acdc97b_tree_{i} (34 files) ===\n"
                        "  [2x] 'file does not exist'\n"
                        "  [1x] 'target content not found in edit_file'\n"
                        "  [1x] 'must exactly match'\n"
                        "  [1x] 'The stream was interrupted'\n"
                    ),
                })
            for i in range(3):
                entries.append({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file", "args": {"Path": f"/repo/file_{i}.py"}}]})
                entries.append({
                    "type": "GENERIC",
                    "status": "DONE",
                    "content": (
                        f"Showing lines 1-50 of 50\n"
                        'ERROR_SUBSTRINGS = ("The stream was interrupted", "tool call denied")\n'
                        'msg = "target content must exactly match"\n'
                    ),
                })
            with open(tr, "w", encoding="utf-8") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            proc = _run_watch("--transcript", tr, "--interval", "0.05", "--max-runtime", "0.25")
            self.assertEqual(proc.returncode, 0, f"Unexpected alert exit {proc.returncode}: {proc.stdout}")

    def test_integration_three_real_errors_still_trigger_exit_12(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            entries = [
                {"type": "GENERIC", "status": "DONE", "content": "edit_file failed: target content not found"},
                {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 2\nerr"},
                {"type": "GENERIC", "status": "ERROR", "content": "Error: file does not exist"},
            ]
            with open(tr, "w", encoding="utf-8") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            proc = _run_watch("--transcript", tr, "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(proc.returncode, 12, f"Expected exit 12, got {proc.returncode}: {proc.stdout}")
            details = json.loads(proc.stdout)["details"]
            self.assertEqual(details["consecutive_errors"], 3)

    def test_integration_sec08_mismatched_and_mixed_tools_still_exit_12(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            entries = [
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "edit_file", "args": {"Path": "/repo/a.py"}}]},
                {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 0\nThe stream was interrupted"},
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file", "args": {"Path": "/repo/a.py"}}, {"name": "run_command", "args": {"CommandLine": '"echo ok"'}}]},
                {"type": "GENERIC", "status": "DONE", "content": "Showing lines 1-5 of 5\nThe stream was interrupted"},
                {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 0\nThe stream was interrupted"},
            ]
            with open(tr, "w", encoding="utf-8") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            proc = _run_watch("--transcript", tr, "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(proc.returncode, 12, f"Expected exit 12 on mismatched/mixed tools, got {proc.returncode}: {proc.stdout}")
            self.assertEqual(json.loads(proc.stdout)["details"]["consecutive_errors"], 3)

    def test_integration_r206_text_only_planner_response_clears_pending_tools(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            entries = [
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file", "args": {"Path": "/repo/a.py"}}]},
                {"type": "PLANNER_RESPONSE", "status": "DONE", "content": "Done without tool call."},
                {"type": "GENERIC", "status": "DONE", "content": "Showing lines 1-5 of 5\nThe stream was interrupted"},
                {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 2\nboom"},
                {"type": "GENERIC", "status": "ERROR", "content": "Error: file does not exist"},
            ]
            with open(tr, "w", encoding="utf-8") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            proc = _run_watch("--transcript", tr, "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(proc.returncode, 12, f"Expected exit 12 after pending_tools cleared, got {proc.returncode}: {proc.stdout}")
            self.assertEqual(json.loads(proc.stdout)["details"]["consecutive_errors"], 3)

    def test_integration_sec_r3_06_non_done_planner_response_clears_pending_tools(self):
        for status in (None, "STREAMING", "ERROR"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as tmp_dir:
                tr = os.path.join(tmp_dir, "transcript.jsonl")
                planner = {"type": "PLANNER_RESPONSE", "content": "Working..."}
                if status is not None:
                    planner["status"] = status
                entries = [
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file", "args": {"Path": "/repo/a.py"}}]},
                    planner,
                    {"type": "GENERIC", "status": "DONE", "content": "Showing lines 1-5 of 5\nThe stream was interrupted"},
                    {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 2\nboom"},
                    {"type": "GENERIC", "status": "ERROR", "content": "Error: file does not exist"},
                ]
                with open(tr, "w", encoding="utf-8") as f:
                    for e in entries:
                        f.write(json.dumps(e) + "\n")
                proc = _run_watch("--transcript", tr, "--interval", "0.05", "--max-runtime", "0.5")
                self.assertEqual(proc.returncode, 12, f"Expected exit 12 for status={status}, got {proc.returncode}: {proc.stdout}")
                self.assertEqual(json.loads(proc.stdout)["details"]["consecutive_errors"], 3)

    def test_sec_r5_04_error_planner_response_ignores_completion_tool_calls(self):
        """SEC-R5-04: PLANNER_RESPONSE with status='ERROR' must not mutate completion/daemon/task state."""
        import importlib.util

        spec = importlib.util.spec_from_file_location("mpm_live_watch_mod", LIVE_WATCH_SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        w = mod.TranscriptWatcher("/tmp/fake/transcript.jsonl")
        w.open_bg_tasks = {"task-1", "task-2"}
        err_entry = {
            "type": "PLANNER_RESPONSE",
            "status": "ERROR",
            "tool_calls": [
                {"name": "send_message", "args": {"Recipient": "parent", "Message": "final report"}},
                {"name": "run_command", "args": {"CommandLine": "sleep 1", "IsDaemon": "true"}},
                {"name": "manage_task", "args": {"Action": "kill", "TaskId": "task-1"}},
                {"name": "manage_task", "args": {"Action": "kill_all"}},
            ],
        }
        w.update_completion_state(err_entry)
        self.assertFalse(w.sent_message_in_turn)
        self.assertFalse(w.sent_progress_only)
        self.assertEqual(w.pending_daemon_launches, 0)
        self.assertEqual(w.open_bg_tasks, {"task-1", "task-2"})
        # Sanity: DONE status still applies those mutations.
        done_entry = dict(err_entry, status="DONE")
        w.update_completion_state(done_entry)
        self.assertTrue(w.sent_message_in_turn)
        self.assertEqual(w.pending_daemon_launches, 1)
        self.assertEqual(w.open_bg_tasks, set())


if __name__ == "__main__":
    unittest.main()
