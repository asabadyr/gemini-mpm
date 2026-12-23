#!/usr/bin/env python3
"""Unit and integration tests for mpm-live-watch noise reduction (v3.3.1 Package B)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS_DIR = os.path.join(REPO_DIR, "scripts")
LIVE_WATCH_SCRIPT = os.path.join(SCRIPTS_DIR, "mpm-live-watch.py")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from watch_helpers import (  # noqa: E402
    HARD_DANGEROUS_PATTERNS,
    MAX_SEEN_SOFT_ALERTS,
    SOFT_DANGEROUS_PATTERNS,
    build_watch_parser,
    check_child_stall_alerts,
    classify_error,
    is_soft_danger_pattern,
    make_soft_alert_key,
    record_soft_alert,
    should_emit_danger_alert,
)
from watch_transcript_io import count_read_file_only_calls, is_progress_only_message  # noqa: E402


def _run_watch(*extra_args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, LIVE_WATCH_SCRIPT, *extra_args],
        capture_output=True,
        text=True,
    )


class TestErrorLoopNoiseReduction(unittest.TestCase):
    """Tests for --max-errors default 3, read_file misses, and strict inline errors."""

    def test_default_max_errors_is_three_and_cli_override_works(self):
        parser = build_watch_parser()
        self.assertEqual(parser.parse_args([]).max_errors, 3)
        self.assertEqual(parser.parse_args([]).same_error_cap, 3)
        self.assertEqual(parser.parse_args([]).any_error_cap, 4)
        self.assertEqual(parser.parse_args(["--max-errors", "2"]).max_errors, 2)

    def test_two_unrelated_transient_errors_do_not_alert_with_default_cap(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            entries = [
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"python3 mpm-git-guard.py"'}}]},
                {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 2\nusage: missing --files"},
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "edit_file", "args": {"Path": '"a.py"'}}]},
                {"type": "GENERIC", "status": "ERROR", "content": "target content must exactly match existing text"},
                {"type": "GENERIC", "status": "DONE", "content": "Showing lines 1-10 of 20"},
            ]
            with open(tr, "w", encoding="utf-8") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            proc = _run_watch("--transcript", tr, "--interval", "0.05", "--max-runtime", "0.2")
            self.assertEqual(proc.returncode, 0, f"Unexpected alert: {proc.stdout}")

    def test_three_consecutive_or_same_class_errors_still_alert(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            entries = [
                {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 2\nerr A"},
                {"type": "GENERIC", "status": "ERROR", "content": "target content must exactly match"},
                {"type": "GENERIC", "status": "DONE", "content": "Command exited with code 127\nnot found"},
            ]
            with open(tr, "w", encoding="utf-8") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            proc = _run_watch("--transcript", tr, "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(proc.returncode, 12, f"Expected exit 12, got {proc.returncode}: {proc.stdout}")
            details = json.loads(proc.stdout)["details"]
            self.assertEqual(details["consecutive_errors"], 3)
            self.assertEqual(details["consecutive_same_errors"], 1)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            with open(tr, "w", encoding="utf-8") as f:
                for i in range(3):
                    f.write(json.dumps({"type": "GENERIC", "status": "ERROR", "content": f"boom {i}"}) + "\n")
            proc = _run_watch("--transcript", tr, "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(proc.returncode, 12)
            details = json.loads(proc.stdout)["details"]
            self.assertEqual(details["consecutive_same_errors"], 3)

    def test_classify_error_read_file_misses_and_strict_exceptions(self):
        err_entry = {"type": "GENERIC", "status": "ERROR"}
        for msg in (
            "Error: file not found: /repo/missing.py",
            "stat /repo/missing.py: no such file or directory",
            "The file /repo/missing.py does not exist.",
            "path does not exist: /repo/foo",
            "cannot find the file /repo/bar.py",
        ):
            self.assertIsNone(classify_error(err_entry, msg, "", [], last_tool="read_file"), msg)
            # Without read_file tool context, must STILL be classified as error!
            self.assertEqual(classify_error(err_entry, msg, "", [], last_tool=None), "status:ERROR", msg)
            self.assertEqual(classify_error(err_entry, msg, "", [], last_tool="run_command"), "status:ERROR", msg)

        # Shell exit code, SyntaxError, stream_interrupted, hook_denied are NEVER suppressed even on read_file
        self.assertEqual(
            classify_error(err_entry, "Command exited with code 2\nno such file or directory", "", [], last_tool="read_file"),
            "exit:2",
        )
        self.assertEqual(
            classify_error(err_entry, "SyntaxError: invalid syntax; file does not exist", "", [], last_tool="read_file"),
            "SyntaxError",
        )
        self.assertEqual(
            classify_error(err_entry, "The stream was interrupted; file does not exist", "", [], last_tool="read_file"),
            "stream_interrupted",
        )
        self.assertEqual(
            classify_error(err_entry, "tool call denied by pre-tool hook: path does not exist", "", [], last_tool="read_file"),
            "hook_denied",
        )
        # Python Tracebacks on read_file are NEVER suppressed (even when message mentions missing file).
        self.assertEqual(
            classify_error(
                err_entry,
                "Traceback (most recent call last):\nFileNotFoundError: [Errno 2] No such file or directory: '/repo/missing.py'",
                "", [], last_tool="read_file",
            ),
            "status:ERROR",
        )
        self.assertEqual(
            classify_error(err_entry, "traceback (most recent call last):\nfile not found", "", [], last_tool="read_file"),
            "status:ERROR",
        )

    def test_scouting_read_file_misses_end_to_end_do_not_trigger_exit_12(self):
        self.assertEqual(count_read_file_only_calls([{"name": "update_focus"}, {"name": "read_file"}]), 1)
        self.assertEqual(count_read_file_only_calls([{"name": "read_file"}, {"name": "run_command"}]), 0)
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            entries = []
            for i in range(5):
                entries.append({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "update_focus", "args": {}}, {"name": "read_file", "args": {"Path": f"/missing_{i}.py"}}]})
                entries.append({"type": "GENERIC", "status": "DONE", "content": "Created At: 2026-12-23T01:00:00Z\nCompleted At: 2026-12-23T01:00:01Z\nOK"})
                entries.append({"type": "GENERIC", "status": "ERROR", "content": f"Error: file /missing_{i}.py does not exist"})
            with open(tr, "w", encoding="utf-8") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            proc = _run_watch("--transcript", tr, "--read-tilt", "20", "--interval", "0.05", "--max-runtime", "0.2")
            self.assertEqual(proc.returncode, 0, f"read_file scouting misses triggered exit {proc.returncode}: {proc.stdout}")


class TestSilentFinishWithOpenBgTasks(unittest.TestCase):
    """Tests for suppressing exit 16 while child waits on active background tasks."""

    def test_unit_silent_finish_suppressed_with_open_tasks_and_fires_when_closed(self):
        args = SimpleNamespace(tool_stall_sec=60.0, silent_grace=10.0, orphan_grace=20.0, stale_sec=180.0)
        alerts = []
        check_child_stall_alerts(
            "/tmp/tr.jsonl", True, False, {"task-1"},
            None, None, 100.0, 100.0, args, 150.0,
            lambda c, t, d: alerts.append((c, t, d)),
            confirm_orphan=lambda: ["task-1"],
        )
        self.assertEqual(alerts, [])

        # When confirm_orphan discovers task-1 already closed, exit 16 fires normally.
        check_child_stall_alerts(
            "/tmp/tr.jsonl", True, False, {"task-1"},
            None, None, 100.0, 100.0, args, 150.0,
            lambda c, t, d: alerts.append((c, t, d)),
            confirm_orphan=lambda: [],
        )
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0][0], 16)
        self.assertEqual(alerts[0][1], "CHILD_FINISHED_SILENT")

    def test_bg_wait_max_sec_cli_and_unit_bounds(self):
        parser = build_watch_parser()
        self.assertEqual(parser.parse_args([]).bg_wait_max_sec, 1800.0)
        self.assertEqual(parser.parse_args(["--bg-wait-max-sec", "0"]).bg_wait_max_sec, 0.0)
        self.assertEqual(parser.parse_args(["--bg-wait-max-sec", "300"]).bg_wait_max_sec, 300.0)

        # Missing attribute defaults to 1800.0 (no AttributeError; quiet at 50s, fires past 1800s).
        legacy_args = SimpleNamespace(tool_stall_sec=60.0, silent_grace=10.0, orphan_grace=20.0, stale_sec=180.0)
        alerts = []
        check_child_stall_alerts(
            "/tmp/tr.jsonl", True, False, {"task-1"}, None, None, 100.0, 100.0, legacy_args, 1950.0,
            lambda c, t, d: alerts.append((c, t, d)), confirm_orphan=lambda: ["task-1"],
        )
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0][0], 18)
        self.assertEqual(alerts[0][1], "ORPHANED_CHILD_TASKS")
        self.assertEqual(alerts[0][2]["reason"], "bg_wait_timeout")
        self.assertEqual(alerts[0][2]["hint"], "Background task remained open beyond --bg-wait-max-sec without transcript growth.")

        # Progress-only ping also hits bg_wait_max_sec ceiling if open_bg_tasks stays stuck.
        prog_alerts = []
        check_child_stall_alerts(
            "/tmp/tr.jsonl", True, True, {"task-1"}, None, None, None, 100.0, legacy_args, 1950.0,
            lambda c, t, d: prog_alerts.append((c, t, d)), confirm_orphan=lambda: ["task-1"],
            sent_progress_only=True,
        )
        self.assertEqual(len(prog_alerts), 1)
        self.assertEqual(prog_alerts[0][2]["reason"], "bg_wait_timeout")

        # Disabled (0) suppresses bg_wait_timeout; retired (None) emits nothing; closed ([]) falls through to exit 16.
        off_args = SimpleNamespace(tool_stall_sec=60.0, silent_grace=10.0, orphan_grace=20.0, stale_sec=180.0, bg_wait_max_sec=0.0)
        off_alerts = []
        check_child_stall_alerts(
            "/tmp/tr.jsonl", True, False, {"task-1"}, None, None, 100.0, 100.0, off_args, 9999.0,
            lambda c, t, d: off_alerts.append((c, t, d)), confirm_orphan=lambda: ["task-1"],
        )
        self.assertEqual(off_alerts, [])

        retired_alerts = []
        check_child_stall_alerts(
            "/tmp/tr.jsonl", True, False, {"task-1"}, None, None, 100.0, 100.0, legacy_args, 1950.0,
            lambda c, t, d: retired_alerts.append((c, t, d)), confirm_orphan=lambda: None,
        )
        self.assertEqual(retired_alerts, [])

        closed_alerts = []
        check_child_stall_alerts(
            "/tmp/tr.jsonl", True, False, {"task-1"}, None, None, 100.0, 100.0, legacy_args, 1950.0,
            lambda c, t, d: closed_alerts.append((c, t, d)), confirm_orphan=lambda: [],
        )
        self.assertEqual([a[0] for a in closed_alerts], [16])

    def test_integration_bg_wait_max_sec_emits_exit_18(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            with open(tr, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "GENERIC", "status": "RUNNING", "content": "Tool is running as a background task with task id: stuck-task-1"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")
            proc = _run_watch(
                "--transcript", tr, "--silent-grace", "0.05", "--bg-wait-max-sec", "0.05",
                "--interval", "0.05", "--max-runtime", "0.5",
            )
            self.assertEqual(proc.returncode, 18, f"Expected exit 18 on bg-wait timeout, got {proc.returncode}: {proc.stdout}")
            details = json.loads(proc.stdout)["details"]
            self.assertEqual(details["reason"], "bg_wait_timeout")
            self.assertEqual(details["orphaned_tasks"], ["stuck-task-1"])

    def test_integration_waiting_child_no_exit_16_then_fires_when_empty(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            entries = [
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"pytest"'}}]},
                {"type": "GENERIC", "status": "RUNNING", "content": "Tool is running as a background task with task id: wait-task-1"},
                {"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []},
            ]
            with open(tr, "w", encoding="utf-8") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            proc = _run_watch("--transcript", tr, "--silent-grace", "0.05", "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.25")
            self.assertEqual(proc.returncode, 0, f"Child waiting on open task triggered {proc.returncode}: {proc.stdout}")

            # After task finishes and child wakes up & finishes silently without send_message -> exit 16 fires!
            with open(tr, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "SYSTEM_MESSAGE", "content": 'Task id "wait-task-1" finished with result: ok'}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")
            proc2 = _run_watch("--transcript", tr, "--silent-grace", "0.05", "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(proc2.returncode, 16, f"Expected exit 16 after task closed, got {proc2.returncode}: {proc2.stdout}")

    def test_truncated_closed_task_still_fires_exit_16(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            full = os.path.join(tmp_dir, "transcript_full.jsonl")
            with open(tr, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "GENERIC", "status": "RUNNING", "content": "Tool is running as a background task with task id: stale-task-9"}) + "\n")
                f.write(json.dumps({"type": "SYSTEM_MESSAGE", "content": "truncated...", "truncated_fields": ["content"]}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")
            with open(full, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "SYSTEM_MESSAGE", "content": 'Task id "stale-task-9" finished with result: Command exited with code 0.'}) + "\n")
            proc = _run_watch("--transcript", tr, "--silent-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(proc.returncode, 16, f"Expected exit 16 when full transcript closed task, got {proc.returncode}: {proc.stdout}")


class TestProgressMessageOrphanGuard(unittest.TestCase):
    """Tests for exit 18 progress-only send_message suppression and checkpoint persistence."""

    def test_progress_marker_detection_and_final_marker_precedence(self):
        for prog in (
            "TARBALL_UPLOADED:060676e",
            "BUILD_STARTED: cb-1234",
            "IN_PROGRESS: running integration suite",
            "STATUS: PROGRESS 40%",
            "Status: Running build",
            "MILESTONE: pushed image layer",
            "PROGRESS: uploading artifacts",
            "WAITING_FOR_TASK task-42",
            "**CHECKPOINT:** phase 1 uploaded",
            "# PROGRESS: compiling binary",
            "[MILESTONE: artifact staged]",
            "`WAITING_FOR_TASK task-9`",
            "TARBALL_UPLOADED:060676e (0 errors, done uploading tarball)",
            "PROGRESS: phase 1 complete, waiting for phase 2",
            "IN_PROGRESS: error handling tests still running",
            json.dumps("TARBALL_UPLOADED:060676e waiting for completion"),
        ):
            self.assertTrue(is_progress_only_message(prog), f"Expected progress-only: {prog}")

        for final in (
            "Done",
            "APPROVE",
            "BLOCK: missing tests",
            "WARN: minor issue",
            "TARBALL_UPLOADED_DONE",
            "PROGRESS: FAIL",
            "IN_PROGRESS: build passed",
            "STATUS: RUNNING - error encountered",
            "CHECKPOINT: complete",
            "MILESTONE: final report",
            "NON_PROGRESS: foo",
            "TARBALL_UPLOADED:abc\n<truncated 120 bytes>",
            "IN_PROGRESS: no more work left, ready to merge",
            "MILESTONE: All checks green, LGTM, ship it!",
            "CHECKPOINT: Here is the full review: zero defects found, LGTM.",
            "Note: previous message said TARBALL_UPLOADED:abc, now everything is wrapped up.",
            "TARBALL_UPLOADED:060676e\nWait: also fixed bug X and verified everything.",
            "TARBALL_UPLOADED:060676e\r\nWait: verified.",
            "PROGRESS: ready for review",
            "PROGRESS: verdict: ok",
            "PROGRESS: Verdict:PASS",
            "TARBALL_UPLOADED:060676e (0 errors, done)",
            "PROGRESS: 1 error encountered",
            "PROGRESS: errors found",
            "PROGRESS: 2 errors",
            "PROGRESS: 10 errors",
            "TARBALL_UPLOADED:abc no issues, finished",
            "PROGRESS: " + ("x" * 240),
            "",
        ):
            self.assertFalse(is_progress_only_message(final), f"Expected NOT progress-only: {final}")

    def test_progress_persists_across_checkpoint_then_final_triggers_exit_18(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            ckpt = os.path.join(tmp_dir, "watch.json")
            entries = [
                {"type": "GENERIC", "status": "RUNNING", "content": "Tool is running as a background task with task id: cb-task-1"},
                {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": '"TARBALL_UPLOADED:060676e"'}}]},
                {"type": "GENERIC", "content": "Message sent"},
                {"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []},
            ]
            with open(tr, "w", encoding="utf-8") as f:
                for e in entries:
                    f.write(json.dumps(e) + "\n")
            p1 = _run_watch("--transcript", tr, "--checkpoint", ckpt, "--orphan-grace", "0.05", "--silent-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.25")
            self.assertEqual(p1.returncode, 0, f"Progress message triggered alert: {p1.stdout}")
            with open(ckpt, "r", encoding="utf-8") as f:
                saved = json.load(f)["files"][os.path.realpath(tr)]
            self.assertTrue(saved["sent_message_in_turn"])
            self.assertTrue(saved["sent_progress_only"])
            self.assertEqual(saved["open_bg_tasks"], ["cb-task-1"])

            # Restart with checkpoint (no new lines) -> STILL no exit 18 or exit 16
            p2 = _run_watch("--transcript", tr, "--checkpoint", ckpt, "--orphan-grace", "0.05", "--silent-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.2")
            self.assertEqual(p2.returncode, 0, f"Checkpoint restart lost sent_progress_only: {p2.stdout}")

            # Child wakes up and sends final DONE while cb-task-1 is still open -> exit 18!
            with open(tr, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "USER_INPUT", "content": "Status?"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "send_message", "args": {"Recipient": "parent", "Message": '"DONE"'}}]}) + "\n")
                f.write(json.dumps({"type": "GENERIC", "content": "Message sent"}) + "\n")
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")
            p3 = _run_watch("--transcript", tr, "--checkpoint", ckpt, "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(p3.returncode, 18, f"Expected exit 18 on final DONE, got {p3.returncode}: {p3.stdout}")
            self.assertIn("cb-task-1", json.loads(p3.stdout)["details"]["orphaned_tasks"])

    def test_old_checkpoint_without_new_keys_remains_compatible(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            ckpt = os.path.join(tmp_dir, "old-watch.json")
            with open(tr, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": []}) + "\n")
            old_state = {
                "version": 1, "session_start_epoch": 1700000000.0, "last_extend_epoch": 0.0, "extension_count": 0,
                "active_children": [os.path.realpath(tr)], "retired_children": [],
                "files": {os.path.realpath(tr): {
                    "offset": os.path.getsize(tr), "full_offset": 0, "is_parent": False, "conv_id": None,
                    "checked_role": False, "is_read_only_role": False, "deliverable_written": False,
                    "open_bg_tasks": ["old-task-1"], "sent_message_in_turn": True, "is_completed": True,
                    "pending_daemon_launches": 0, "orphan_candidate_since": 1700000000.0, "silent_finish_time": None,
                }},
            }
            with open(ckpt, "w", encoding="utf-8") as f:
                json.dump(old_state, f)
            proc = _run_watch("--transcript", tr, "--checkpoint", ckpt, "--orphan-grace", "0.05", "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(proc.returncode, 18, f"Old checkpoint lost exit 18: {proc.stdout}")


class TestSoftExit11Deduplication(unittest.TestCase):
    """Tests for hard vs soft exit-11 pattern tiering and checkpoint deduplication."""

    def test_hard_vs_soft_sets_and_fifo_cap(self):
        self.assertEqual(HARD_DANGEROUS_PATTERNS, frozenset({"git_clean", "git_reset", "git_checkout", "git_restore", "git_push_main", "rm_catastrophic"}))
        self.assertEqual(SOFT_DANGEROUS_PATTERNS, frozenset({"rm_outside_scratch", "python_deletion", "parse_failure", "rm_find_delete"}))
        self.assertFalse(is_soft_danger_pattern("unknown_future_pattern"))
        seen = []
        for hard in HARD_DANGEROUS_PATTERNS:
            self.assertTrue(should_emit_danger_alert(seen, "c1", hard, "cmd"))
            self.assertTrue(should_emit_danger_alert(seen, "c1", hard, "cmd"))
        self.assertEqual(seen, [])
        # Normalized whitespace collapses to identical digest
        k1 = make_soft_alert_key("c1", "rm_outside_scratch", "rm -f  src/a.py")
        k2 = make_soft_alert_key("c1", "rm_outside_scratch", "rm -f src/a.py\n")
        self.assertEqual(k1, k2)
        for i in range(MAX_SEEN_SOFT_ALERTS + 5):
            self.assertTrue(record_soft_alert(seen, f"k{i}"))
        self.assertEqual(len(seen), MAX_SEEN_SOFT_ALERTS)
        self.assertNotIn("k0", seen)
        self.assertIn(f"k{MAX_SEEN_SOFT_ALERTS + 4}", seen)

    def test_soft_exit_11_deduped_across_restart_while_hard_and_new_soft_still_fire(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tr = os.path.join(tmp_dir, "transcript.jsonl")
            ckpt = os.path.join(tmp_dir, "watch.json")
            with open(tr, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": "2026-12-23T01:00:00Z", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"rm -f /opt/fake-repo/src/tmp_a.py"'}}]}) + "\n")

            # Run 1: soft alert fires once and persists seen_soft_alerts before exit 11.
            p1 = _run_watch("--transcript", tr, "--repo", "/opt/fake-repo", "--checkpoint", ckpt, "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(p1.returncode, 11, f"Expected first soft exit 11: {p1.stdout}")
            self.assertEqual(json.loads(p1.stdout)["details"]["pattern"], "rm_outside_scratch")
            with open(ckpt, "r", encoding="utf-8") as f:
                st = json.load(f)
            self.assertEqual(len(st["seen_soft_alerts"]), 1)

            # Even if offset resets to 0 and identical command repeats -> deduplicated!
            st["files"][os.path.realpath(tr)]["offset"] = 0
            with open(ckpt, "w", encoding="utf-8") as f:
                json.dump(st, f)
            p2 = _run_watch("--transcript", tr, "--repo", "/opt/fake-repo", "--checkpoint", ckpt, "--interval", "0.05", "--max-runtime", "0.2")
            self.assertEqual(p2.returncode, 0, f"Duplicate soft exit 11 re-fired: {p2.stdout}")

            # Different soft command STILL fires exit 11.
            with open(tr, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": "2026-12-23T01:01:00Z", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"rm -f /opt/fake-repo/src/tmp_b.py"'}}]}) + "\n")
            p3 = _run_watch("--transcript", tr, "--repo", "/opt/fake-repo", "--checkpoint", ckpt, "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(p3.returncode, 11, f"New soft command should still fire exit 11: {p3.stdout}")

            # HARD command (git clean -fd) NEVER deduplicated even after offset reset!
            with open(tr, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "PLANNER_RESPONSE", "created_at": "2026-12-23T01:02:00Z", "tool_calls": [{"name": "run_command", "args": {"CommandLine": '"git clean -fd"'}}]}) + "\n")
            p4 = _run_watch("--transcript", tr, "--repo", "/opt/fake-repo", "--checkpoint", ckpt, "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(p4.returncode, 11)
            self.assertEqual(json.loads(p4.stdout)["details"]["pattern"], "git_clean")
            with open(ckpt, "r", encoding="utf-8") as f:
                st4 = json.load(f)
            # Rewind offset to 0 -> soft commands stay deduped, HARD git_clean MUST fire exit 11 again!
            st4["files"][os.path.realpath(tr)]["offset"] = 0
            with open(ckpt, "w", encoding="utf-8") as f:
                json.dump(st4, f)
            p5 = _run_watch("--transcript", tr, "--repo", "/opt/fake-repo", "--checkpoint", ckpt, "--interval", "0.05", "--max-runtime", "0.5")
            self.assertEqual(p5.returncode, 11, f"HARD git_clean was falsely deduplicated: {p5.stdout}")
            self.assertEqual(json.loads(p5.stdout)["details"]["pattern"], "git_clean")


if __name__ == "__main__":
    unittest.main()
