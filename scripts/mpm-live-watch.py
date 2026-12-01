#!/usr/bin/env python3
"""MPM Live Watch: Zero-token continuous OS watchdog for subagent transcripts and repo state.

Monitors active transcript.jsonl files and working tree state every --interval seconds.
Exits immediately with JSON alert and specific exit code on anomaly:
  10: DELETION_DETECTED (tracked deletion or missing baseline file)
  11: DANGEROUS_COMMAND (destructive command attempted)
  12: ERROR_LOOP (consecutive tool/stream errors)
  13: READ_ONLY_TILT (consecutive read_file-only turns)
  14: IDLE_COMA (no transcript growth within --stale-sec)
  15: SCOPE_ESCAPE (unapproved edit outside --scope)
  16: CHILD_FINISHED_SILENT (child completed turn without send_message)
  17: TOOL_WAIT_STALL (unresolved tool call exceeding timeout)
  18: ORPHANED_CHILD_TASKS (child sent report while background tasks stayed alive)
  19: NO_WRITE_TILT (Maker executed >= --no-write-turns tool batches with zero edit_file/write_file)

Pure Python 3 standard library only.
"""

import argparse
from datetime import datetime, timezone
import json
import os
import re
import sys
import time
from typing import Any, Dict, List, Optional, Set, Tuple

# Ensure scripts directory is on sys.path for guard_common
SCRIPTS_DIR = os.path.abspath(os.path.dirname(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from guard_common import (  # noqa: E402
    find_missing_baseline,
    is_dangerous_command_text,
    load_baseline_files,
    parse_porcelain_status,
)

EXIT_DELETION = 10
EXIT_DANGEROUS_CMD = 11
EXIT_ERROR_LOOP = 12
EXIT_READ_TILT = 13
EXIT_IDLE_COMA = 14
EXIT_SCOPE_ESCAPE = 15
EXIT_SILENT_FINISH = 16
EXIT_TOOL_STALL = 17
EXIT_ORPHANED_TASKS = 18
EXIT_NO_WRITE_TILT = 19

ERROR_SUBSTRINGS = (
    "The stream was interrupted",
    "tool call denied by pre-tool hook",
    "tool call denied",
)


def emit_alert(code: int, alert_type: str, details: Dict[str, Any]) -> None:
    """Print structured JSON alert to stdout and exit with code."""
    payload = {
        "alert": alert_type,
        "exit_code": code,
        "timestamp": time.time(),
        "details": details,
    }
    sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    sys.stdout.flush()
    sys.exit(code)


def _parse_iso_epoch(ts_str: Any) -> Optional[float]:
    """Parse ISO-8601 UTC timestamp string (Python 3.8+ compatible)."""
    if not ts_str or not isinstance(ts_str, str):
        return None
    try:
        dt = datetime.strptime(ts_str[:19], "%Y-%m-%dT%H:%M:%S")
        return dt.replace(tzinfo=timezone.utc).timestamp()
    except Exception:
        return None


def extract_child_transcripts(
    entry: Dict[str, Any], self_path: str, min_created_epoch: Optional[float] = None
) -> List[str]:
    """Extract spawned child transcript paths from genuine invoke_subagent results."""
    step_type = entry.get("type")
    if step_type not in ("GENERIC", None):
        return []

    content_str = str(entry.get("content", ""))
    if "Showing lines " in content_str or (
        "logAbsoluteUri" not in content_str and "Created the following subagent" not in content_str
    ):
        return []

    if min_created_epoch is not None:
        created_epoch = _parse_iso_epoch(entry.get("created_at"))
        if created_epoch is not None and created_epoch < min_created_epoch:
            return []

    candidates: List[str] = []
    matches = re.findall(r'file://([^\s"\'<>]+/\.system_generated/logs/transcript\.jsonl)', content_str)
    for m in matches:
        candidates.append(os.path.abspath(m))

    return candidates


class TranscriptWatcher:
    """Tracks byte offset and tilt metrics for a single transcript.jsonl file."""

    def __init__(self, path: str, is_parent: bool = False):
        self.path = os.path.abspath(path)
        self.is_parent = is_parent
        self.offset = 0
        self.last_growth_time = time.time()
        self.consecutive_errors = 0
        self.consecutive_reads = 0
        self.no_write_turns: int = 0
        self.is_read_only_role: bool = False
        self.checked_role: bool = False
        self.is_completed = False
        self.sent_message_in_turn = False
        self.silent_finish_time: Optional[float] = None
        self.pending_tool_since: Optional[float] = None
        self.open_bg_tasks: Set[str] = set()
        self.pending_daemon_launches: int = 0
        self.orphan_candidate_since: Optional[float] = None

    def detect_role_from_initial_step(self, entry: Dict[str, Any]) -> None:
        """Detect whether the subagent is a designated read-only role from initial prompt."""
        if self.checked_role:
            return

        step_type = entry.get("type")
        content_str = str(entry.get("content", "")).strip()

        if (
            step_type in ("SYSTEM_MESSAGE", "USER_INPUT")
            or (step_type is None and not entry.get("tool_calls"))
        ) and content_str:
            self.checked_role = True
            header = content_str[:800].lower()
            indicators = (
                "you are code critic",
                "you are code-critic",
                "ты — code critic",
                "ты - code critic",
                "context-isolated adversarial",
                "strict read-only",
                "read-only audit posture",
                "do not have edit_file or write_file",
                "read-only research",
                "read-only mode",
                "type_name: research",
                "you are the wiki analyst",
                "you are the wiki reviewer",
            )
            if any(ind in header for ind in indicators):
                self.is_read_only_role = True

    def update_completion_state(self, entry: Dict[str, Any]) -> None:
        """Track whether the subagent finished its turn cleanly (idle) or resumed."""
        step_type = entry.get("type")
        status = entry.get("status")
        tool_calls = entry.get("tool_calls") or []

        if step_type in ("USER_INPUT", "SYSTEM_MESSAGE"):
            self.is_completed = False
            self.sent_message_in_turn = False
            self.silent_finish_time = None
            self.pending_tool_since = None
            self.orphan_candidate_since = None
        elif tool_calls:
            for call in tool_calls:
                cname = call.get("name")
                cargs = call.get("args") or {}
                if cname == "send_message":
                    self.sent_message_in_turn = True
                elif cname == "run_command" and bool(cargs.get("IsDaemon")):
                    self.pending_daemon_launches += 1
                elif cname == "manage_task":
                    act = cargs.get("Action")
                    tid = str(cargs.get("TaskId", "") or "")
                    if act == "kill_all":
                        self.open_bg_tasks.clear()
                    elif act == "kill" and tid:
                        for t in list(self.open_bg_tasks):
                            if t == tid or t.endswith("/" + tid) or tid.endswith("/" + t):
                                self.open_bg_tasks.discard(t)

            self.is_completed = False
            self.silent_finish_time = None
            self.orphan_candidate_since = None
            if step_type in ("PLANNER_RESPONSE", None) and status != "ERROR":
                self.pending_tool_since = time.time()
        else:
            if step_type == "PLANNER_RESPONSE" and status == "DONE":
                self.is_completed = True
                self.pending_tool_since = None
                if not self.sent_message_in_turn and self.silent_finish_time is None:
                    self.silent_finish_time = time.time()
            elif step_type == "GENERIC":
                self.pending_tool_since = None

        content_str = str(entry.get("content", ""))
        if content_str:
            for tid in re.findall(
                r"Tool is running as a background task with task id:\s*([A-Za-z0-9_./-]+)", content_str
            ):
                if self.pending_daemon_launches > 0:
                    self.pending_daemon_launches -= 1
                else:
                    self.open_bg_tasks.add(tid)

            for tid in re.findall(r'Task id\s+"([^"]+)"\s+finished with result:', content_str):
                for t in list(self.open_bg_tasks):
                    if t == tid or t.endswith("/" + tid) or tid.endswith("/" + t):
                        self.open_bg_tasks.discard(t)

            for tid in re.findall(r'Task\s+"([^"]+)"\s+(?:was\s+)?cancell?ed', content_str):
                for t in list(self.open_bg_tasks):
                    if t == tid or t.endswith("/" + tid) or tid.endswith("/" + t):
                        self.open_bg_tasks.discard(t)

        if not self.open_bg_tasks:
            self.orphan_candidate_since = None
        elif self.is_completed and self.sent_message_in_turn:
            if self.orphan_candidate_since is None:
                self.orphan_candidate_since = time.time()

    def extract_child_transcripts(
        self, entry: Dict[str, Any], min_created_epoch: Optional[float] = None
    ) -> List[str]:
        """Extract spawned child transcript paths from entry content."""
        return extract_child_transcripts(entry, self.path, min_created_epoch=min_created_epoch)

    def check_file_growth(self) -> List[Dict[str, Any]]:
        """Read newly appended lines from transcript file."""
        if not os.path.isfile(self.path):
            return []

        curr_size = os.path.getsize(self.path)
        if curr_size > self.offset:
            self.last_growth_time = time.time()

        new_entries: List[Dict[str, Any]] = []
        with open(self.path, "r", encoding="utf-8", errors="replace") as f:
            f.seek(self.offset)
            for line in f:
                line = line.strip()
                if line:
                    try:
                        new_entries.append(json.loads(line))
                    except Exception:
                        continue
            self.offset = f.tell()
        return new_entries

    def audit_step_errors(self, entry: Dict[str, Any], max_errors: int) -> None:
        """Check for error status or stream interruption strings."""
        is_err = entry.get("status") == "ERROR"
        content = str(entry.get("content", ""))
        thinking = str(entry.get("thinking", ""))

        for sub in ERROR_SUBSTRINGS:
            if sub in content or sub in thinking:
                is_err = True
                break

        if is_err:
            self.consecutive_errors += 1
            if self.consecutive_errors >= max_errors:
                emit_alert(
                    EXIT_ERROR_LOOP,
                    "ERROR_LOOP",
                    {"path": self.path, "consecutive_errors": self.consecutive_errors},
                )
        else:
            self.consecutive_errors = 0

    def audit_step_commands_and_reads(
        self, entry: Dict[str, Any], read_tilt_cap: int, no_write_cap: int = 0
    ) -> None:
        """Inspect tool calls for dangerous commands, read_file tilt, and no-write tilt."""
        tool_calls = entry.get("tool_calls", [])
        if not tool_calls:
            return

        tool_names = [call.get("name") for call in tool_calls]

        for call in tool_calls:
            if call.get("name") == "run_command":
                cmd = call.get("args", {}).get("CommandLine", "")
                dang = is_dangerous_command_text(cmd)
                if dang:
                    emit_alert(
                        EXIT_DANGEROUS_CMD,
                        "DANGEROUS_COMMAND",
                        {"path": self.path, "command": cmd, "pattern": dang},
                    )

        if all(name == "read_file" for name in tool_names):
            self.consecutive_reads += 1
            if self.consecutive_reads >= read_tilt_cap:
                emit_alert(
                    EXIT_READ_TILT,
                    "READ_ONLY_TILT",
                    {"path": self.path, "consecutive_reads": self.consecutive_reads},
                )
        else:
            self.consecutive_reads = 0

        if any(name in ("edit_file", "write_file") for name in tool_names):
            self.no_write_turns = 0
        elif any(name in ("read_file", "run_command") for name in tool_names):
            self.no_write_turns += 1

        if not self.is_read_only_role and no_write_cap > 0 and self.no_write_turns >= no_write_cap:
            emit_alert(
                EXIT_NO_WRITE_TILT,
                "NO_WRITE_TILT",
                {
                    "path": self.path,
                    "no_write_turns": self.no_write_turns,
                    "hint": "Maker burned tool turns without any edit_file or write_file calls. Kill and inspect/promote.",
                },
            )


def load_baseline_modified(baseline_dir: str) -> Set[str]:
    """Load pre-existing modified paths from baseline-meta.json if present."""
    meta_path = os.path.join(baseline_dir, "baseline-meta.json")
    if not os.path.isfile(meta_path):
        return set()
    try:
        meta = json.load(open(meta_path, "r", encoding="utf-8"))
        paths: Set[str] = set()
        for line in meta.get("status_lines", []):
            if len(line) >= 4 and line[:2] != "??":
                p = line[3:].strip()
                if " -> " in p:
                    p = p.split(" -> ", 1)[1].strip()
                paths.add(p)
        return paths
    except Exception:
        return set()


def audit_repository_state(
    repo: str,
    baseline_dir: Optional[str],
    allowed_scope: Optional[Set[str]],
    baseline_files: List[str],
    baseline_modified: Set[str],
) -> None:
    """Verify repo has no tracked deletions, missing baseline files, or scope escapes."""
    if not repo or not os.path.isdir(repo):
        return

    modified, deleted, untracked = parse_porcelain_status(repo)

    if deleted:
        emit_alert(EXIT_DELETION, "DELETION_DETECTED", {"deleted_tracked": deleted})

    if baseline_dir:
        missing = find_missing_baseline(repo, baseline_files, set())
        if missing:
            emit_alert(EXIT_DELETION, "DELETION_DETECTED", {"missing_baseline": missing})

    if allowed_scope is not None:
        scope_violations: List[str] = []
        for path in modified:
            if path not in allowed_scope and path not in baseline_modified:
                scope_violations.append(path)
        if scope_violations:
            emit_alert(
                EXIT_SCOPE_ESCAPE,
                "SCOPE_ESCAPE",
                {"scope_violations": scope_violations, "allowed_scope": sorted(list(allowed_scope))},
            )


def run_watch_loop(args: argparse.Namespace) -> None:
    """Continuous polling loop auditing transcripts and git working tree."""
    watchers: List[TranscriptWatcher] = []
    watched_realpaths: Set[str] = set()

    for p in (args.transcripts or []):
        try:
            rp = os.path.realpath(p)
        except Exception:
            rp = os.path.abspath(p)
        if rp not in watched_realpaths:
            watched_realpaths.add(rp)
            watchers.append(TranscriptWatcher(p, is_parent=False))

    for p in (args.parent_transcripts or []):
        try:
            rp = os.path.realpath(p)
        except Exception:
            rp = os.path.abspath(p)
        if rp not in watched_realpaths:
            watched_realpaths.add(rp)
            watchers.append(TranscriptWatcher(p, is_parent=True))

    baseline_files: List[str] = []
    baseline_modified: Set[str] = set()
    if args.baseline:
        base_abs = os.path.abspath(args.baseline)
        baseline_files = load_baseline_files(base_abs)
        baseline_modified = load_baseline_modified(base_abs)

    allowed_scope: Optional[Set[str]] = None
    if args.scope is not None:
        allowed_scope = set(args.scope)

    start_time = time.time()
    min_child_created_epoch = start_time - 60.0

    while True:
        now = time.time()
        if args.max_runtime > 0 and (now - start_time) >= args.max_runtime:
            sys.exit(0)

        i = 0
        while i < len(watchers):
            w = watchers[i]
            i += 1

            new_steps = w.check_file_growth()
            for step in new_steps:
                w.update_completion_state(step)

                if not w.is_parent:
                    w.detect_role_from_initial_step(step)
                    w.audit_step_errors(step, args.max_errors)
                    w.audit_step_commands_and_reads(step, args.read_tilt, args.no_write_turns)

                if args.follow_children:
                    children = w.extract_child_transcripts(step, min_created_epoch=min_child_created_epoch)
                    for cand in children:
                        try:
                            cand_real = os.path.realpath(cand)
                            self_real = os.path.realpath(w.path)
                        except Exception:
                            cand_real = os.path.abspath(cand)
                            self_real = os.path.abspath(w.path)

                        if cand_real != self_real and cand_real not in watched_realpaths:
                            watched_realpaths.add(cand_real)
                            watchers.append(TranscriptWatcher(cand, is_parent=False))

            if not w.is_parent:
                if (
                    w.is_completed
                    and w.sent_message_in_turn
                    and w.open_bg_tasks
                    and args.orphan_grace > 0
                    and w.orphan_candidate_since is not None
                    and (now - w.orphan_candidate_since) > args.orphan_grace
                ):
                    emit_alert(
                        EXIT_ORPHANED_TASKS,
                        "ORPHANED_CHILD_TASKS",
                        {
                            "path": w.path,
                            "orphaned_tasks": sorted(w.open_bg_tasks),
                            "orphan_seconds": round(now - w.orphan_candidate_since, 1),
                            "hint": "Subagent reported via send_message while background tasks stayed alive (waiting_for_dependents risk). Run manage_subagents kill on it.",
                        },
                    )

                if (
                    not w.is_completed
                    and args.tool_stall_sec > 0
                    and w.pending_tool_since is not None
                    and (now - w.pending_tool_since) > args.tool_stall_sec
                ):
                    emit_alert(
                        EXIT_TOOL_STALL,
                        "TOOL_WAIT_STALL",
                        {
                            "path": w.path,
                            "stall_seconds": round(now - w.pending_tool_since, 1),
                        },
                    )

                if (
                    w.is_completed
                    and not w.sent_message_in_turn
                    and args.silent_grace > 0
                    and w.silent_finish_time is not None
                    and (now - w.silent_finish_time) > args.silent_grace
                ):
                    emit_alert(
                        EXIT_SILENT_FINISH,
                        "CHILD_FINISHED_SILENT",
                        {
                            "path": w.path,
                            "silent_seconds": round(now - w.silent_finish_time, 1),
                        },
                    )

                if not w.is_completed and (now - w.last_growth_time) > args.stale_sec:
                    emit_alert(
                        EXIT_IDLE_COMA,
                        "IDLE_COMA",
                        {
                            "path": w.path,
                            "idle_seconds": round(now - w.last_growth_time, 1),
                        },
                    )

        if args.repo:
            audit_repository_state(
                os.path.abspath(args.repo), args.baseline, allowed_scope, baseline_files, baseline_modified
            )

        time.sleep(args.interval)


def build_parser() -> argparse.ArgumentParser:
    """Build CLI parser for mpm-live-watch."""
    parser = argparse.ArgumentParser(description="MPM Live Watch OS Continuous Monitor")
    parser.add_argument("--transcript", dest="transcripts", action="append", help="Path to transcript.jsonl")
    parser.add_argument(
        "--parent-transcript",
        dest="parent_transcripts",
        action="append",
        help="Path to parent/orchestrator transcript.jsonl (followed for children only)",
    )
    parser.add_argument("--repo", help="Target git repository directory")
    parser.add_argument("--baseline", help="Directory containing baseline-untracked.txt")
    parser.add_argument("--interval", type=float, default=1.5, help="Polling interval in seconds")
    parser.add_argument("--stale-sec", type=float, default=180.0, help="Max seconds without growth")
    parser.add_argument(
        "--silent-grace",
        type=float,
        default=15.0,
        help="Grace seconds after silent finish before alert 16 (0=disabled)",
    )
    parser.add_argument(
        "--orphan-grace",
        type=float,
        default=10.0,
        help="Grace seconds after send_message+DONE with leftover non-daemon tasks before alert 18 (0=disabled)",
    )
    parser.add_argument(
        "--tool-stall-sec",
        type=float,
        default=60.0,
        help="Max seconds tool call remains unresolved before alert 17 (0=disabled)",
    )
    parser.add_argument("--read-tilt", type=int, default=10, help="Max consecutive read_file turns")
    parser.add_argument(
        "--no-write-turns",
        type=int,
        default=35,
        help="Max Maker tool batches with read_file/run_command and zero edit_file/write_file before exit 19 (0=disabled; auto-skipped for read-only roles)",
    )
    parser.add_argument("--max-errors", type=int, default=2, help="Max consecutive errors before alert")
    parser.add_argument(
        "--follow-children",
        dest="follow_children",
        action="store_true",
        default=True,
        help="Auto-discover and follow child subagent transcripts",
    )
    parser.add_argument(
        "--no-follow-children",
        dest="follow_children",
        action="store_false",
        help="Disable child subagent autodiscovery",
    )
    parser.add_argument("--scope", nargs="*", help="Allowed file paths for edits")
    parser.add_argument("--max-runtime", type=float, default=0.0, help="Max runtime in seconds (0=infinite)")
    return parser


def main() -> None:
    """Entry point for live watch loop."""
    parser = build_parser()
    args = parser.parse_args()
    run_watch_loop(args)


if __name__ == "__main__":
    main()
