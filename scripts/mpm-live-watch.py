#!/usr/bin/env python3
"""MPM Live Watch: Zero-token continuous OS watchdog for subagent transcripts and repo state.

Exits immediately with JSON alert and exit code on anomaly:
  10: DELETION_DETECTED | 11: DANGEROUS_COMMAND | 12: ERROR_LOOP | 13: READ_ONLY_TILT
  14: IDLE_COMA | 15: SCOPE_ESCAPE | 16: CHILD_FINISHED_SILENT | 17: TOOL_WAIT_STALL
  18: ORPHANED_CHILD_TASKS | 19: NO_WRITE_TILT | 20: WRITE_REWRITE_LOOP
Pure Python 3 standard library only.
"""

import argparse
import json
import os
import re
import sys
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

SCRIPTS_DIR = os.path.abspath(os.path.dirname(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from guard_common import (  # noqa: E402
    find_missing_baseline, is_dangerous_command_text, load_baseline_files,
    parse_porcelain_status, resolve_allowed_dirs,
)
from watch_helpers import (  # noqa: E402
    MAX_SEEN_SOFT_ALERTS, VERIFIER_CMD_RE, WC_LINE_RE, build_watch_parser,
    check_child_stall_alerts, classify_error, compute_no_write_elapsed,
    detect_rewrite_loop, extract_child_transcripts, extract_conv_id,
    extract_retired_subagents, filter_rewrite_window, init_watch_checkpoint,
    is_foreign_task_id, is_no_write_tilt, is_read_only_role_entry,
    is_trivial_focus_ok, load_baseline_modified, match_verifier_write_targets,
    matches_deliverable, measure_write_size, parse_iso_epoch, save_checkpoint,
    should_emit_danger_alert, watcher_matches_retired,
)
from watch_transcript_io import (  # noqa: E402
    BG_TASK_START_RE, IGNORE_BG_PREFIXES, decode_tool_arg as _decode_arg, extract_closed_bg_task_ids,
    find_closed_bg_tasks, is_progress_only_message, iter_jsonl_growth,
    lookup_full_run_command, read_new_full_writes, strip_transcript_headers,
    task_id_matches,
)

EXIT_DELETION, EXIT_DANGEROUS_CMD, EXIT_ERROR_LOOP = 10, 11, 12
EXIT_READ_TILT, EXIT_IDLE_COMA, EXIT_SCOPE_ESCAPE = 13, 14, 15
EXIT_SILENT_FINISH, EXIT_TOOL_STALL, EXIT_ORPHANED_TASKS = 16, 17, 18
EXIT_NO_WRITE_TILT, EXIT_WRITE_REWRITE_LOOP = 19, 20


class TranscriptWatcher:
    """Tracks byte offset and anomaly metrics for a single transcript.jsonl file."""

    def __init__(self, path: str, is_parent: bool = False, repo: Optional[str] = None, deliverables: Optional[List[str]] = None, after_epoch: Optional[float] = None, seen_soft_alerts: Optional[List[str]] = None):
        self.path = os.path.abspath(path)
        self.realpath = os.path.realpath(self.path)
        self.is_parent = is_parent
        self.repo = os.path.abspath(repo) if repo else None
        self.conv_id = extract_conv_id(self.path)
        self.deliverables, self.after_epoch = list(deliverables or []), after_epoch
        self.seen_soft_alerts: List[str] = seen_soft_alerts if seen_soft_alerts is not None else []
        self.allowed_dirs, self.brain_root = resolve_allowed_dirs({"transcriptPath": self.path})
        self.offset = self.full_offset = self.tool_turn_idx = 0
        self.last_growth_time = time.time()
        self.consecutive_errors = self.consecutive_same_errors = self.consecutive_reads = self.no_write_turns = 0
        self.last_error_class: Optional[str] = None
        self.error_window: List[Optional[str]] = []
        self.no_write_step_start = self.no_write_wall_start = self.latest_step_epoch = None
        self.deliverable_written = self.is_read_only_role = self.checked_role = self.is_completed = self.sent_message_in_turn = self.sent_progress_only = False
        self.silent_finish_time = self.pending_tool_since = self.orphan_candidate_since = None
        self.open_bg_tasks: Set[str] = set()
        self.pending_daemon_launches = self.pending_verifier_runs = self.pending_wc_runs = 0
        self.pending_tools: List[str] = []
        self._silent_bg_sig: Optional[Tuple[Any, ...]] = None
        self._silent_bg_checked_at = 0.0
        self.recent_run_cmds: List[str] = []
        self.write_history: Dict[str, List[Dict[str, Any]]] = {}
        self.write_failures: Dict[str, List[Tuple[int, float]]] = {}
        self.pending_full_writes: List[Tuple[Optional[str], str, int]] = []

    def to_checkpoint_dict(self) -> Dict[str, Any]:
        return {
            "offset": self.offset, "full_offset": self.full_offset, "is_parent": self.is_parent,
            "conv_id": self.conv_id, "checked_role": self.checked_role, "is_read_only_role": self.is_read_only_role,
            "deliverable_written": self.deliverable_written, "open_bg_tasks": sorted(self.open_bg_tasks),
            "sent_message_in_turn": self.sent_message_in_turn, "sent_progress_only": self.sent_progress_only,
            "is_completed": self.is_completed, "pending_daemon_launches": self.pending_daemon_launches,
            "pending_tools": list(self.pending_tools),
            "orphan_candidate_since": self.orphan_candidate_since, "silent_finish_time": self.silent_finish_time,
        }

    def load_checkpoint_dict(self, sf: Dict[str, Any], now: float) -> None:
        self.offset = int(sf.get("offset", 0))
        self.full_offset = int(sf.get("full_offset", 0))
        self.checked_role = bool(sf.get("checked_role", False))
        self.is_read_only_role = bool(sf.get("is_read_only_role", False))
        self.deliverable_written = bool(sf.get("deliverable_written", False))
        self.open_bg_tasks = set(sf.get("open_bg_tasks") or [])
        self.sent_message_in_turn = bool(sf.get("sent_message_in_turn", False))
        self.sent_progress_only = bool(sf.get("sent_progress_only", False))
        self.is_completed = bool(sf.get("is_completed", False))
        self.pending_daemon_launches = int(sf.get("pending_daemon_launches", 0))
        self.pending_tools = list(sf.get("pending_tools") or (["read_file"] * int(sf.get("pending_read_file_count", 0))))
        if self.is_completed and self.sent_message_in_turn and not self.sent_progress_only and self.open_bg_tasks:
            self.orphan_candidate_since = sf.get("orphan_candidate_since") or now
        elif self.is_completed and not self.sent_message_in_turn:
            self.silent_finish_time = sf.get("silent_finish_time") or now

    def _discard_task_id(self, tid: str) -> None:
        for t in list(self.open_bg_tasks):
            if task_id_matches(t, tid):
                self.open_bg_tasks.discard(t)

    def _is_pre_extend(self, entry: Dict[str, Any]) -> bool:
        if self.after_epoch is None:
            return False
        ep = parse_iso_epoch(entry.get("created_at"))
        return ep is not None and ep < self.after_epoch

    def detect_role_from_initial_step(self, entry: Dict[str, Any]) -> None:
        if not self.checked_role:
            checked, ro = is_read_only_role_entry(entry)
            if checked:
                self.checked_role, self.is_read_only_role = True, ro

    def _handle_completion_tool_call(self, call: Dict[str, Any]) -> None:
        cname, cargs = call.get("name"), call.get("args") or {}
        if cname == "send_message":
            is_prog = is_progress_only_message(cargs.get("Message"))
            self.sent_progress_only = is_prog if not self.sent_message_in_turn else (self.sent_progress_only and is_prog)
            self.sent_message_in_turn = True
            return
        if cname == "run_command" and str(_decode_arg(cargs.get("IsDaemon"))).lower() == "true":
            self.pending_daemon_launches += 1
            return
        if cname != "manage_task":
            return
        act, tid = _decode_arg(cargs.get("Action")), str(_decode_arg(cargs.get("TaskId")) or "")
        if act == "kill_all":
            self.open_bg_tasks.clear()
        elif act == "kill" and tid:
            self._discard_task_id(tid)

    def _apply_tool_calls_state(self, tool_calls: List[Dict[str, Any]], step_type: Any, status: Any) -> None:
        non_focus = [str(c.get("name") or "") for c in tool_calls if c.get("name") != "update_focus"]
        self.pending_tools = non_focus if (status != "ERROR" and non_focus and len(set(non_focus)) == 1) else []
        if status != "ERROR":
            for call in tool_calls:
                self._handle_completion_tool_call(call)
        self.is_completed = False
        self.silent_finish_time = self.orphan_candidate_since = None
        if step_type in ("PLANNER_RESPONSE", None) and status != "ERROR":
            self.pending_tool_since = time.time()

    def _update_bg_tasks_from_content(self, content_str: str, step_type: Any, status: Any) -> None:
        if not content_str:
            return
        body = strip_transcript_headers(content_str)
        if step_type in ("GENERIC", None) and status in (None, "RUNNING") and not body.startswith(IGNORE_BG_PREFIXES):
            m_bg = BG_TASK_START_RE.match(body)
            if m_bg and not is_foreign_task_id(m_bg.group(1), self.conv_id):
                if self.pending_daemon_launches > 0:
                    self.pending_daemon_launches -= 1
                else:
                    self.open_bg_tasks.add(m_bg.group(1))
        for tid in extract_closed_bg_task_ids(content_str, step_type):
            self._discard_task_id(tid)

    def update_completion_state(self, entry: Dict[str, Any]) -> None:
        step_type, status, tool_calls = entry.get("type"), entry.get("status"), entry.get("tool_calls") or []
        if step_type in ("USER_INPUT", "SYSTEM_MESSAGE"):
            self.is_completed = self.sent_message_in_turn = self.sent_progress_only = False
            self.pending_tools.clear()
            self.silent_finish_time = self.pending_tool_since = self.orphan_candidate_since = None
        elif tool_calls:
            self._apply_tool_calls_state(tool_calls, step_type, status)
        elif step_type == "PLANNER_RESPONSE":
            self.pending_tools.clear()
            if status == "DONE":
                self.is_completed, self.pending_tool_since = True, None
                self.silent_finish_time = self.silent_finish_time or (None if self.sent_message_in_turn else time.time())
        elif step_type == "GENERIC":
            self.pending_tool_since = None
        self._update_bg_tasks_from_content(str(entry.get("content", "")), step_type, status)
        if not self.open_bg_tasks or self.sent_progress_only:
            self.orphan_candidate_since = None
        elif self.is_completed and self.sent_message_in_turn and self.orphan_candidate_since is None:
            self.orphan_candidate_since = time.time()

    def check_file_growth(self) -> Tuple[List[Tuple[int, Dict[str, Any]]], int]:
        if not os.path.isfile(self.path):
            return [], self.offset
        if os.path.getsize(self.path) > self.offset:
            self.last_growth_time = time.time()
        return iter_jsonl_growth(self.path, self.offset)

    def _apply_wc_loc(self, norm_p: str, base: str, loc: int, args: argparse.Namespace, on_alert: Callable[..., None]) -> None:
        for wpath, events in self.write_history.items():
            if wpath != norm_p and os.path.basename(wpath) != base:
                continue
            for ev in reversed(events):
                if ev.get("loc") is None:
                    ev["loc"] = loc
                    break
            self._check_write_rewrite_loop(wpath, args, on_alert)

    def _record_wc_outputs(self, content: str, args: argparse.Namespace, on_alert: Callable[..., None]) -> None:
        for m in WC_LINE_RE.finditer(content):
            loc_str, raw_p = m.group(1), m.group(2)
            if raw_p != "total":
                norm_p = os.path.normpath(raw_p)
                self._apply_wc_loc(norm_p, os.path.basename(norm_p), int(loc_str), args, on_alert)

    def _check_write_rewrite_loop(self, path_key: str, args: argparse.Namespace, on_alert: Callable[..., None]) -> None:
        events = self.write_history.get(path_key, [])
        if not events:
            return
        kept, kept_fails = filter_rewrite_window(
            events, self.write_failures.get(path_key, []),
            self.tool_turn_idx, events[-1]["epoch"], args.rewrite_window, args.rewrite_window_sec,
        )
        self.write_history[path_key], self.write_failures[path_key] = kept, kept_fails
        triggered, locs, osc = detect_rewrite_loop(kept, kept_fails)
        if triggered:
            on_alert(EXIT_WRITE_REWRITE_LOOP, "WRITE_REWRITE_LOOP", {
                "path": self.path, "target_file": path_key, "write_count": len(kept),
                "failed_verifications": len(kept_fails), "observed_locs": locs, "oscillating": osc,
                "hint": "Repeated full write_file overwrites with failed verifications or oscillating sizes.",
            })

    def _link_verifier_failure(self, err_class: str, content: str, step_ep: float, args: argparse.Namespace, on_alert: Callable[..., None]) -> None:
        if not self.write_history:
            return
        last_cmd = self.recent_run_cmds[-1] if self.recent_run_cmds else ""
        for wp in match_verifier_write_targets(self.write_history, err_class, content, last_cmd):
            self.write_failures.setdefault(wp, []).append((self.tool_turn_idx, step_ep))
            self._check_write_rewrite_loop(wp, args, on_alert)

    def _consume_pending_tool(self, step_type: Any, entry: Dict[str, Any]) -> Optional[str]:
        if step_type == "GENERIC" and not is_trivial_focus_ok(entry) and self.pending_tools:
            return self.pending_tools.pop(0)
        return None

    def _record_non_error_step(self, step_type: Any, entry: Dict[str, Any], args: argparse.Namespace) -> None:
        if step_type in ("PLANNER_RESPONSE", "SYSTEM_MESSAGE", "USER_INPUT") or is_trivial_focus_ok(entry):
            return
        self.consecutive_errors = self.consecutive_same_errors = 0
        self.last_error_class = None
        self.error_window = (self.error_window + [None])[-args.error_window :]
        if step_type == "GENERIC":
            self.pending_verifier_runs = max(0, self.pending_verifier_runs - 1)

    def _check_error_thresholds(self, err_class: str, args: argparse.Namespace, on_alert: Callable[..., None]) -> None:
        same_cnt = sum(1 for e in self.error_window if e == err_class)
        any_cnt = sum(1 for e in self.error_window if e is not None)
        hit_same = args.same_error_cap > 0 and same_cnt >= args.same_error_cap
        hit_any = args.any_error_cap > 0 and any_cnt >= args.any_error_cap
        if self.consecutive_errors >= args.max_errors or hit_same or hit_any:
            on_alert(EXIT_ERROR_LOOP, "ERROR_LOOP", {
                "path": self.path, "error_class": err_class, "consecutive_errors": self.consecutive_errors,
                "consecutive_same_errors": self.consecutive_same_errors,
                "same_error_count": same_cnt, "window_error_count": any_cnt, "window_size": len(self.error_window),
            })

    def audit_step_errors(self, entry: Dict[str, Any], args: argparse.Namespace, on_alert: Callable[..., None]) -> None:
        if self._is_pre_extend(entry):
            return
        step_type, content, thinking = entry.get("type"), str(entry.get("content", "")), str(entry.get("thinking", ""))
        if step_type == "GENERIC" and self.pending_wc_runs > 0:
            self.pending_wc_runs -= 1
            self._record_wc_outputs(content, args, on_alert)
        err_class = classify_error(entry, content, thinking, self.recent_run_cmds, last_tool=self._consume_pending_tool(step_type, entry))
        if err_class is None:
            self._record_non_error_step(step_type, entry, args)
            return
        is_ver_err = self.pending_verifier_runs > 0 or err_class == "SyntaxError" or err_class.startswith(("mypy:", "ruff:", "pytest:", "cargo:"))
        if step_type == "GENERIC" and self.pending_verifier_runs > 0:
            self.pending_verifier_runs -= 1
        if is_ver_err:
            self._link_verifier_failure(err_class, content, parse_iso_epoch(entry.get("created_at")) or time.time(), args, on_alert)
        self.consecutive_errors += 1
        self.consecutive_same_errors = (self.consecutive_same_errors + 1) if err_class == self.last_error_class else 1
        self.last_error_class = err_class
        self.error_window = (self.error_window + [err_class])[-args.error_window :]
        self._check_error_thresholds(err_class, args, on_alert)

    def _check_run_command_danger(self, entry: Dict[str, Any], call_idx: int, run_ord: int, raw_cmd: Any) -> Tuple[str, Optional[str]]:
        cmd = str(_decode_arg(raw_cmd) or "")
        is_trunc = ("tool_calls" in (entry.get("truncated_fields") or ())) or (isinstance(raw_cmd, str) and "\n<truncated " in raw_cmd)
        if is_trunc:
            full_cmd = lookup_full_run_command(self.path, entry, call_idx, run_ord)
            cmd = full_cmd if full_cmd is not None else cmd
        cwd = self.repo or os.getcwd()
        dang = is_dangerous_command_text(cmd, cwd=cwd, allowed_dirs=self.allowed_dirs, brain_root=self.brain_root)
        if dang == "parse_failure" and not is_trunc:
            full_cmd = lookup_full_run_command(self.path, entry, call_idx, run_ord)
            if full_cmd is not None and full_cmd != cmd:
                cmd, dang = full_cmd, is_dangerous_command_text(full_cmd, cwd=cwd, allowed_dirs=self.allowed_dirs, brain_root=self.brain_root)
        return cmd, dang

    def _audit_run_command_call(
        self, entry: Dict[str, Any], call_idx: int, run_ord: int, cargs: Dict[str, Any],
        pre_extend: bool, on_alert: Callable[..., None],
    ) -> None:
        raw_cmd = cargs.get("CommandLine")
        if pre_extend:
            self.recent_run_cmds = (self.recent_run_cmds + [str(_decode_arg(raw_cmd) or "")])[-8:]
            return
        cmd, dang = self._check_run_command_danger(entry, call_idx, run_ord, raw_cmd)
        self.recent_run_cmds = (self.recent_run_cmds + [cmd])[-8:]
        if dang and should_emit_danger_alert(self.seen_soft_alerts, self.conv_id or self.realpath, dang, cmd):
            on_alert(EXIT_DANGEROUS_CMD, "DANGEROUS_COMMAND", {"path": self.path, "command": cmd, "pattern": dang})
        if VERIFIER_CMD_RE.search(cmd):
            self.pending_verifier_runs += 1
        if re.search(r"\bwc\s+.*-[a-zA-Z]*l", cmd):
            self.pending_wc_runs += 1

    def _audit_write_file_call(self, cargs: Dict[str, Any], step_ep: Optional[float], created_at: Any, args: argparse.Namespace, on_alert: Callable[..., None]) -> None:
        wpath = os.path.normpath(str(_decode_arg(cargs.get("Path")) or ""))
        if not wpath:
            return
        self.full_offset = read_new_full_writes(self.path, self.full_offset, self.pending_full_writes)
        loc, blen = measure_write_size(wpath, cargs.get("Content"), self.repo, self.pending_full_writes, created_at)
        self.write_history.setdefault(wpath, []).append({"turn": self.tool_turn_idx, "epoch": step_ep or time.time(), "loc": loc, "bytes": blen})
        self._check_write_rewrite_loop(wpath, args, on_alert)

    def _wrote_target_deliverable(self, call: Dict[str, Any]) -> bool:
        if call.get("name") not in ("edit_file", "write_file"):
            return False
        if not self.deliverables:
            return True
        path_arg = os.path.normpath(str(_decode_arg((call.get("args") or {}).get("Path")) or ""))
        return matches_deliverable(path_arg, self.deliverables, self.repo)

    def _update_read_write_tilt(self, tool_calls: List[Dict[str, Any]], step_ep: Optional[float], args: argparse.Namespace, on_alert: Callable[..., None]) -> None:
        tool_names = [call.get("name") for call in tool_calls]
        if all(name == "read_file" for name in tool_names):
            self.consecutive_reads += 1
            if self.consecutive_reads >= args.read_tilt:
                on_alert(EXIT_READ_TILT, "READ_ONLY_TILT", {"path": self.path, "consecutive_reads": self.consecutive_reads})
        else:
            self.consecutive_reads = 0
        if any(self._wrote_target_deliverable(call) for call in tool_calls):
            self.no_write_turns = 0
            self.no_write_step_start = self.no_write_wall_start = None
            self.deliverable_written = self.deliverable_written or bool(self.deliverables)
        elif any(name in ("read_file", "run_command") for name in tool_names):
            self.no_write_turns += 1
            self.no_write_wall_start = self.no_write_wall_start or time.time()
            if self.no_write_step_start is None and step_ep is not None:
                self.no_write_step_start = step_ep
        self.check_no_write_tilt(args, time.time(), on_alert)

    def audit_step_commands_and_reads(self, entry: Dict[str, Any], args: argparse.Namespace, on_alert: Callable[..., None]) -> None:
        tool_calls = entry.get("tool_calls") or []
        if not tool_calls:
            return
        pre_extend, step_ep = self._is_pre_extend(entry), parse_iso_epoch(entry.get("created_at"))
        if step_ep is not None and not pre_extend:
            self.latest_step_epoch = step_ep
        self.tool_turn_idx += 1
        run_ord = 0
        for call_idx, call in enumerate(tool_calls):
            cname, cargs = call.get("name"), call.get("args") or {}
            if cname == "run_command":
                self._audit_run_command_call(entry, call_idx, run_ord, cargs, pre_extend, on_alert)
                run_ord += 1
            elif cname == "write_file" and not pre_extend:
                self._audit_write_file_call(cargs, step_ep, entry.get("created_at"), args, on_alert)
        if not pre_extend:
            self._update_read_write_tilt(tool_calls, step_ep, args, on_alert)

    def check_no_write_tilt(self, args: argparse.Namespace, now: float, on_alert: Callable[..., None]) -> None:
        has_deliv = bool(self.deliverables)
        if (self.is_read_only_role and not has_deliv) or (has_deliv and self.deliverable_written):
            return
        if args.no_write_turns <= 0 and not (args.no_write_sec is not None and args.no_write_sec > 0):
            return
        elapsed = compute_no_write_elapsed(self.latest_step_epoch, self.no_write_step_start, self.no_write_wall_start, now)
        if is_no_write_tilt(self.no_write_turns, elapsed, has_deliv, args):
            on_alert(EXIT_NO_WRITE_TILT, "NO_WRITE_TILT", {
                "path": self.path, "no_write_turns": self.no_write_turns, "no_write_elapsed_sec": round(elapsed, 1),
                "deliverables": self.deliverables, "hint": "Burned turns/time without writing expected target/deliverable.",
            })


def audit_repository_state(
    repo: str, baseline_dir: Optional[str], allowed_scope: Optional[Set[str]],
    baseline_files: List[str], baseline_modified: Set[str], on_alert: Callable[..., None],
) -> None:
    if not repo or not os.path.isdir(repo):
        return
    modified, deleted, _ = parse_porcelain_status(repo)
    if deleted:
        on_alert(EXIT_DELETION, "DELETION_DETECTED", {"deleted_tracked": deleted})
    if baseline_dir:
        missing = find_missing_baseline(repo, baseline_files, set())
        if missing:
            on_alert(EXIT_DELETION, "DELETION_DETECTED", {"missing_baseline": missing})
    if allowed_scope is not None:
        violations = [p for p in modified if p not in allowed_scope and p not in baseline_modified]
        if violations:
            on_alert(EXIT_SCOPE_ESCAPE, "SCOPE_ESCAPE", {"scope_violations": violations, "allowed_scope": sorted(allowed_scope)})


def _apply_parent_retirements(step: Dict[str, Any], watchers: List[TranscriptWatcher], retired_ids: Set[str]) -> None:
    killed_ids, kill_all = extract_retired_subagents(step)
    if not (kill_all or killed_ids):
        return
    retired_ids.update(killed_ids)
    for cw in list(watchers):
        if not cw.is_parent and (kill_all or watcher_matches_retired(cw.path, cw.realpath, cw.conv_id, retired_ids)):
            retired_ids.update((cw.conv_id or cw.realpath, cw.realpath))
            watchers.remove(cw)


class WatchSession:
    """Owns active TranscriptWatchers, checkpoint persistence, and polling cycle."""

    def __init__(self, args: argparse.Namespace) -> None:
        self.args, self.start_time = args, time.time()
        self.ckpt, self.retired_ids, self.saved_files = init_watch_checkpoint(args, self.start_time)
        self.seen_soft_alerts: List[str] = list(self.ckpt.get("seen_soft_alerts") or [])
        self.watchers: List[TranscriptWatcher] = []
        self.watched_realpaths: Set[str] = set()
        self.repo_abs = os.path.abspath(args.repo) if args.repo else None
        self.baseline_files = load_baseline_files(os.path.abspath(args.baseline)) if args.baseline else []
        self.baseline_modified = load_baseline_modified(os.path.abspath(args.baseline)) if args.baseline else set()
        self.allowed_scope = set(args.scope) if args.scope is not None else None
        self.min_child_epoch = float(self.ckpt["session_start_epoch"]) - 60.0
        self._seed_initial_watchers()

    def _seed_initial_watchers(self) -> None:
        for p in (self.args.parent_transcripts or []):
            self.add_watcher(p, is_parent=True)
        for p in (self.args.transcripts or []):
            self.add_watcher(p, is_parent=False)
        if self.args.follow_children:
            for p in (self.ckpt.get("active_children") or []):
                self.add_watcher(p, is_parent=False)

    def add_watcher(self, p: str, is_parent: bool) -> None:
        abs_p = os.path.abspath(p)
        rp = os.path.realpath(abs_p)
        if rp in self.watched_realpaths:
            return
        w = TranscriptWatcher(
            abs_p, is_parent=is_parent, repo=self.repo_abs, deliverables=self.args.deliverables,
            after_epoch=self.args.after_epoch, seen_soft_alerts=self.seen_soft_alerts,
        )
        if not is_parent and watcher_matches_retired(w.path, w.realpath, w.conv_id, self.retired_ids):
            return
        sf = self.saved_files.get(rp) or self.saved_files.get(abs_p)
        if sf:
            w.load_checkpoint_dict(sf, self.start_time)
        self.watched_realpaths.add(rp)
        self.watchers.append(w)

    def persist(self) -> None:
        if not self.args.checkpoint:
            return
        files_map = dict(self.ckpt.get("files") or {})
        for w in self.watchers:
            files_map[w.realpath] = w.to_checkpoint_dict()
        self.ckpt["files"] = files_map
        self.ckpt["active_children"] = sorted({w.realpath for w in self.watchers if not w.is_parent})
        self.ckpt["retired_children"] = sorted(self.retired_ids)
        self.ckpt["seen_soft_alerts"] = list(self.seen_soft_alerts[-MAX_SEEN_SOFT_ALERTS:])
        save_checkpoint(self.args.checkpoint, self.ckpt)

    def alert(self, code: int, alert_type: str, details: Dict[str, Any]) -> None:
        self.persist()
        sys.stdout.write(json.dumps({"alert": alert_type, "exit_code": code, "timestamp": time.time(), "details": details}, indent=2) + "\n")
        sys.stdout.flush()
        sys.exit(code)

    def _poll_parent_alive(self, w: TranscriptWatcher, now: float) -> bool:
        for pw in [x for x in self.watchers if x.is_parent]:
            self._process_watcher(pw, now)
        return w in self.watchers

    def _confirm_orphans(self, w: TranscriptWatcher, now: float, throttle: bool = False) -> Optional[List[str]]:
        if not self._poll_parent_alive(w, now):
            return None
        full_p = os.path.join(os.path.dirname(w.path), "transcript_full.jsonl")
        sig = (w.offset, os.path.getsize(full_p) if os.path.isfile(full_p) else -1, tuple(sorted(w.open_bg_tasks)))
        if throttle and w._silent_bg_sig == sig and (now - w._silent_bg_checked_at) < 30.0:
            return sorted(w.open_bg_tasks)
        w._silent_bg_sig, w._silent_bg_checked_at = sig, now
        for tid in find_closed_bg_tasks(w.path, w.open_bg_tasks):
            w._discard_task_id(tid)
        if not w.open_bg_tasks:
            w.orphan_candidate_since = None
        return sorted(w.open_bg_tasks)

    def _process_watcher(self, w: TranscriptWatcher, now: float) -> None:
        entries, tail_offset = w.check_file_growth()
        for end_offset, step in entries:
            w.offset = end_offset
            w.update_completion_state(step)
            if w.is_parent:
                _apply_parent_retirements(step, self.watchers, self.retired_ids)
            else:
                w.detect_role_from_initial_step(step)
                w.audit_step_errors(step, self.args, self.alert)
                w.audit_step_commands_and_reads(step, self.args, self.alert)
            if self.args.follow_children:
                for cand in extract_child_transcripts(step, w.path, min_created_epoch=self.min_child_epoch):
                    if os.path.realpath(cand) != w.realpath:
                        self.add_watcher(cand, is_parent=False)
        w.offset = max(w.offset, tail_offset)
        if not w.is_parent and w in self.watchers:
            w.check_no_write_tilt(self.args, now, self.alert)
            check_child_stall_alerts(
                w.path, w.is_completed, w.sent_message_in_turn, w.open_bg_tasks,
                w.orphan_candidate_since, w.pending_tool_since, w.silent_finish_time,
                w.last_growth_time, self.args, now, self.alert,
                confirm_orphan=lambda: self._confirm_orphans(w, now, throttle=(not w.sent_message_in_turn)),
                confirm_alive=lambda: self._poll_parent_alive(w, now),
                sent_progress_only=w.sent_progress_only,
            )

    def run(self) -> None:
        while True:
            now = time.time()
            if self.args.max_runtime > 0 and (now - self.start_time) >= self.args.max_runtime:
                self.persist()
                sys.exit(0)
            ordered = [x for x in self.watchers if x.is_parent] + [x for x in self.watchers if not x.is_parent]
            for w in ordered:
                if w.is_parent or w in self.watchers:
                    self._process_watcher(w, now)
            if self.repo_abs:
                audit_repository_state(self.repo_abs, self.args.baseline, self.allowed_scope, self.baseline_files, self.baseline_modified, self.alert)
            self.persist()
            time.sleep(self.args.interval)


def run_watch_loop(args: argparse.Namespace) -> None:
    """Run continuous OS watchdog loop until max_runtime or anomaly exit."""
    WatchSession(args).run()


build_parser = build_watch_parser


if __name__ == "__main__":
    run_watch_loop(build_parser().parse_args())
