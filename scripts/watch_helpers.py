#!/usr/bin/env python3
"""Stateless transcript decoding, error classification, LOC, and checkpoint helpers.

Pure Python 3 standard library only.
"""

from datetime import datetime, timezone
import json
import os
import re
import tempfile
from typing import Any, Dict, List, Match, Optional, Set, Tuple

ERROR_SUBSTRINGS = ("The stream was interrupted", "tool call denied by pre-tool hook", "tool call denied")
IGNORE_BG_PREFIXES = (
    "Showing lines ",
    "Partial read (",
    "The tool's output was truncated",
    "Command exited with code",
    "Command output:",
)
BG_TASK_START_RE = re.compile(
    r"^(?:Created At:[^\n]*\n)?Tool is running as a background task with task id:\s*([A-Za-z0-9_./-]+)"
)
VERIFIER_CMD_RE = re.compile(
    r"\b(?:pytest|unittest|ruff|mypy|pyright|flake8|black|cargo|clippy|eslint|tsc|vitest|jest|"
    r"go\s+test|npm\s+(?:test|run\s+(?:lint|typecheck|test|build))|biome)\b"
)
WC_LINE_RE = re.compile(r"^\s*(\d+)\s+([^\s]+)\s*$", re.MULTILINE)

_TRUNCATED_SUFFIX_RE = re.compile(r"\n<truncated \d+ bytes>$")
_TRUNC_BYTES_RE = re.compile(r"\n<truncated (\d+) bytes>$")
_EXIT_CODE_RE = re.compile(r"(?:^|\n)Command exited with code ([1-9]\d*)")
_BENIGN_EXIT1_CMD_RE = re.compile(r"^(?:grep|rg|egrep|fgrep|diff|cmp|test|\[|git\s+grep|git\s+diff)\b")
_MYPY_ERR_RE = re.compile(r"([^\s:/\\]+\.py):\d+:(?:\d+:)?\s*error:.*\[[a-z0-9-]+\]")
_RUFF_CODE_RE = re.compile(r"\.py:\d+:\d+:\s*([A-Z]{1,4}\d{3,4})\b")
_CARGO_ERR_RE = re.compile(r"\berror\[E\d+\]|\bcould not compile\b")


def decode_tool_arg(val: Any) -> Any:
    """Decode Antigravity JSON-stringified tool arguments with raw fallback."""
    if not isinstance(val, str):
        return val
    s = val.strip()
    if not s or (s[0] not in ('"', "[", "{") and s not in ("true", "false", "null")):
        return val
    try:
        return json.loads(s)
    except Exception:
        if s[0] == '"' and "\n<truncated " in s:
            body = _TRUNCATED_SUFFIX_RE.sub("", s)
            if (len(body) - len(body.rstrip("\\"))) % 2 == 1:
                body = body[:-1]
            try:
                return json.loads(body + '"')
            except Exception:
                pass
    return val


def decode_str_list(val: Any) -> List[str]:
    """Decode JSON-stringified or plain list/string into a list of non-empty strings."""
    decoded = decode_tool_arg(val)
    if isinstance(decoded, list):
        return [str(decode_tool_arg(item)) for item in decoded if item]
    return [decoded.strip()] if isinstance(decoded, str) and decoded.strip() else []


def parse_iso_epoch(ts_str: Any) -> Optional[float]:
    """Parse ISO-8601 UTC timestamp string (Python 3.8+ compatible)."""
    if not ts_str or not isinstance(ts_str, str):
        return None
    try:
        return datetime.strptime(ts_str[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    except Exception:
        return None


def extract_conv_id(path: str) -> Optional[str]:
    """Extract conversation UUID from /brain/<uuid>/... path if present."""
    m = re.search(r"/brain/([0-9a-f-]{8,})/", path.replace("\\", "/"))
    return m.group(1) if m else None


def is_foreign_task_id(tid: str, self_conv_id: Optional[str]) -> bool:
    """Return True when tid encodes a foreign <uuid>/task-... different from self_conv_id."""
    return bool(self_conv_id and "/" in tid and tid.split("/", 1)[0] != self_conv_id)


def is_trivial_focus_ok(entry: Dict[str, Any]) -> bool:
    """Return True for non-substantive update_focus OK GENERIC receipts."""
    if entry.get("type") != "GENERIC" or entry.get("status") == "ERROR":
        return False
    stripped = str(entry.get("content", "")).strip()
    if stripped == "OK":
        return True
    lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
    return bool(lines) and lines[-1] == "OK" and all(
        ln.startswith(("Created At:", "Completed At:", "OK")) for ln in lines
    )


def _classify_inline_error(combined: str) -> Optional[str]:
    """Match high-priority inline stream/hook error substrings."""
    for sub in ERROR_SUBSTRINGS:
        if sub in combined:
            return "stream_interrupted" if "stream was interrupted" in sub.lower() else "hook_denied"
    return None


def _is_benign_exit1(m_exit: Optional[Match[str]], status: Any, content: str, last_cmds: List[str]) -> bool:
    """Return True when exit code 1 comes from a benign search/diff command."""
    if not m_exit or m_exit.group(1) != "1" or status == "ERROR":
        return False
    recent = last_cmds[-1].strip() if last_cmds else ""
    if not recent or not _BENIGN_EXIT1_CMD_RE.search(recent):
        return False
    return not any(t in content for t in ("Traceback", "SyntaxError", "error:", "ERROR:"))


def _classify_tool_output_error(content: str, low: str, m_exit: Optional[Match[str]], last_cmds: List[str]) -> Optional[str]:
    """Classify compiler, linter, test-runner, or edit mismatch output errors."""
    if "SyntaxError:" in content or "IndentationError:" in content:
        return "SyntaxError"
    m_mypy = _MYPY_ERR_RE.search(content)
    if m_mypy:
        return f"mypy:{os.path.basename(m_mypy.group(1))}"
    m_ruff = _RUFF_CODE_RE.search(content)
    if m_ruff:
        return f"ruff:{m_ruff.group(1)}"
    if "=== FAILURES ===" in content or "\nFAILED " in content:
        return "pytest:fail"
    if last_cmds and "pytest" in last_cmds[-1] and m_exit:
        return "pytest:fail"
    if _CARGO_ERR_RE.search(content):
        return "cargo:err"
    return "edit_mismatch" if ("must exactly match" in low or "occurred multiple times" in low) else None


def classify_error(entry: Dict[str, Any], content: str, thinking: str, last_cmds: List[str]) -> Optional[str]:
    """Return normalized error class or None when entry is not an error."""
    inline_err = _classify_inline_error(f"{content}\n{thinking}" if thinking else content)
    if inline_err:
        return inline_err
    status, m_exit, low = entry.get("status"), _EXIT_CODE_RE.search(content), content.lower()
    if status != "ERROR" and not m_exit:
        edit_miss = ("target" in low and "not found" in low and "edit_file" in low) or "must exactly match" in low
        return "edit_mismatch" if edit_miss else None
    if _is_benign_exit1(m_exit, status, content, last_cmds):
        return None
    specific = _classify_tool_output_error(content, low, m_exit, last_cmds)
    return specific or (f"exit:{m_exit.group(1)}" if m_exit else "status:ERROR")


def seq_non_convergent(vals: List[int]) -> bool:
    """Return True if >=3 sizes oscillate in direction or churn without net change."""
    if len(vals) < 3:
        return False
    deltas = [vals[i] - vals[i - 1] for i in range(1, len(vals))]
    if any((deltas[i - 1] > 0 and deltas[i] < 0) or (deltas[i - 1] < 0 and deltas[i] > 0) for i in range(1, len(deltas))):
        return True
    tail = vals[-3:]
    return (max(tail) - min(tail)) <= max(2, int(0.02 * max(1, max(tail))))


def count_disk_lines(path: str) -> Optional[int]:
    """Count lines on disk if file exists."""
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as f:
            return sum(1 for _ in f)
    except Exception:
        return None


def matches_deliverable(norm_path: str, deliverables: List[str], repo: Optional[str]) -> bool:
    """Return True if written/edited path matches any configured --deliverable."""
    if not deliverables or not norm_path:
        return False
    norm_unix = norm_path.replace("\\", "/")
    for raw_d in deliverables:
        d_norm = os.path.normpath(raw_d).replace("\\", "/")
        if norm_unix == d_norm or norm_unix.endswith("/" + d_norm.lstrip("./")) or ("/" not in d_norm and os.path.basename(norm_unix) == d_norm):
            return True
        if repo and norm_unix == os.path.normpath(os.path.join(repo, raw_d)).replace("\\", "/"):
            return True
    return False


def _parse_full_write_line(line: str, pending: List[Tuple[Optional[str], str, int]]) -> None:
    """Append untruncated write_file LOC records parsed from one transcript_full line."""
    s = line.strip()
    if not s or "write_file" not in s:
        return
    try:
        obj = json.loads(s)
    except Exception:
        return
    for call in obj.get("tool_calls") or []:
        if call.get("name") != "write_file":
            continue
        cargs = call.get("args") or {}
        p = os.path.normpath(str(decode_tool_arg(cargs.get("Path")) or ""))
        txt = str(decode_tool_arg(cargs.get("Content")) or "")
        if p and "<truncated " not in txt:
            pending.append((obj.get("created_at"), p, txt.count("\n") + (0 if txt.endswith("\n") else 1)))


def read_new_full_writes(transcript_path: str, full_offset: int, pending: List[Tuple[Optional[str], str, int]]) -> int:
    """Incrementally index untruncated write_file LOC from sibling transcript_full.jsonl."""
    full_path = os.path.join(os.path.dirname(transcript_path), "transcript_full.jsonl")
    if not os.path.isfile(full_path):
        return full_offset
    try:
        with open(full_path, "r", encoding="utf-8", errors="replace") as f:
            f.seek(full_offset)
            for line in f:
                _parse_full_write_line(line, pending)
            return f.tell()
    except Exception:
        return full_offset


def _pop_pending_full_loc(raw_path: str, pending_full: List[Tuple[Optional[str], str, int]], created_at: Optional[str]) -> Optional[int]:
    """Pop and return matching full write_file LOC record if present."""
    base = os.path.basename(raw_path)
    for idx, (c_at, p_loc, full_loc) in enumerate(pending_full):
        path_ok = p_loc == raw_path or os.path.basename(p_loc) == base
        time_ok = not created_at or not c_at or c_at == created_at
        if path_ok and time_ok:
            pending_full.pop(idx)
            return full_loc
    return None


def measure_write_size(
    raw_path: str, raw_content: Any, repo: Optional[str], pending_full: List[Tuple[Optional[str], str, int]],
    created_at: Optional[str] = None,
) -> Tuple[Optional[int], Optional[int]]:
    """Measure written file LOC and bytes without counting newlines on truncated Content."""
    decoded_txt = str(decode_tool_arg(raw_content) or "")
    m_tr = _TRUNC_BYTES_RE.search(raw_content) if isinstance(raw_content, str) else None
    if m_tr is None and decoded_txt:
        return decoded_txt.count("\n") + (0 if decoded_txt.endswith("\n") else 1), len(decoded_txt.encode("utf-8"))
    full_loc = _pop_pending_full_loc(raw_path, pending_full, created_at)
    if full_loc is not None:
        return full_loc, None
    disk_p = raw_path if os.path.isabs(raw_path) else (os.path.join(repo, raw_path) if repo else raw_path)
    byte_len = (len(decoded_txt.encode("utf-8")) + int(m_tr.group(1))) if m_tr else None
    return count_disk_lines(disk_p), byte_len


def extract_child_transcripts(entry: Dict[str, Any], self_path: str, min_created_epoch: Optional[float] = None) -> List[str]:
    """Extract spawned child transcript paths from genuine invoke_subagent results."""
    if entry.get("type") not in ("GENERIC", None):
        return []
    content_str = str(entry.get("content", ""))
    if "Showing lines " in content_str or ("logAbsoluteUri" not in content_str and "Created the following subagent" not in content_str):
        return []
    if min_created_epoch is not None:
        ep = parse_iso_epoch(entry.get("created_at"))
        if ep is not None and ep < min_created_epoch:
            return []
    return [os.path.abspath(m) for m in re.findall(r'file://([^\s"\'<>]+/\.system_generated/logs/transcript\.jsonl)', content_str)]


def load_checkpoint(path: Optional[str]) -> Dict[str, Any]:
    """Load JSON checkpoint file if present and valid."""
    default: Dict[str, Any] = {
        "version": 1, "session_start_epoch": 0.0, "last_extend_epoch": 0.0,
        "extension_count": 0, "files": {}, "active_children": [], "retired_children": [],
    }
    if not path or not os.path.isfile(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            default.update(data)
    except Exception:
        pass
    return default


def save_checkpoint(path: Optional[str], state: Dict[str, Any]) -> None:
    """Persist JSON checkpoint atomically."""
    if not path:
        return
    abs_path = os.path.abspath(path)
    parent = os.path.dirname(abs_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".mpm-watch-", suffix=".json", dir=parent or None)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
        os.replace(tmp_path, abs_path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass


def load_baseline_modified(baseline_dir: str) -> Set[str]:
    """Load pre-existing modified paths from baseline-meta.json if present."""
    meta_path = os.path.join(baseline_dir, "baseline-meta.json")
    if not os.path.isfile(meta_path):
        return set()
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        return {
            (line[3:].strip().split(" -> ", 1)[1].strip() if " -> " in line[3:] else line[3:].strip())
            for line in meta.get("status_lines", [])
            if len(line) >= 4 and line[:2] != "??"
        }
    except Exception:
        return set()


def _past_grace(since: Optional[float], now: float, grace: float) -> bool:
    """Return True when positive grace window has elapsed since timestamp."""
    return grace > 0 and since is not None and (now - since) > grace


def check_child_stall_alerts(
    path: str, is_completed: bool, sent_msg: bool, open_bg_tasks: Set[str],
    orphan_since: Optional[float], pending_tool_since: Optional[float],
    silent_since: Optional[float], last_growth: float, args: Any, now: float, on_alert: Any,
) -> None:
    """Evaluate orphan tasks (18), tool wait stall (17), silent finish (16), and idle coma (14)."""
    if is_completed and sent_msg and open_bg_tasks and _past_grace(orphan_since, now, args.orphan_grace):
        on_alert(18, "ORPHANED_CHILD_TASKS", {
            "path": path, "orphaned_tasks": sorted(open_bg_tasks),
            "orphan_seconds": round(now - orphan_since, 1),  # type: ignore[operator]
            "hint": "Subagent reported via send_message while background tasks stayed alive. Run manage_subagents kill.",
        })
    if not is_completed and _past_grace(pending_tool_since, now, args.tool_stall_sec):
        on_alert(17, "TOOL_WAIT_STALL", {"path": path, "stall_seconds": round(now - pending_tool_since, 1)})  # type: ignore[operator]
    if is_completed and not sent_msg and _past_grace(silent_since, now, args.silent_grace):
        on_alert(16, "CHILD_FINISHED_SILENT", {"path": path, "silent_seconds": round(now - silent_since, 1)})  # type: ignore[operator]
    if not is_completed and (now - last_growth) > args.stale_sec:
        on_alert(14, "IDLE_COMA", {"path": path, "idle_seconds": round(now - last_growth, 1)})


def filter_rewrite_window(
    events: List[Dict[str, Any]], fails: List[Tuple[int, float]],
    curr_turn: int, curr_epoch: float, win_turns: int, win_sec: float,
) -> Tuple[List[Dict[str, Any]], List[Tuple[int, float]]]:
    """Filter write events and verifier failures to the active rewrite sliding window."""
    kept = [ev for ev in events if (curr_turn - ev["turn"]) <= win_turns and (curr_epoch - ev["epoch"]) <= win_sec]
    kept_fails = [f for f in fails if (curr_turn - f[0]) <= win_turns and (curr_epoch - f[1]) <= win_sec]
    return kept, kept_fails


def detect_rewrite_loop(kept: List[Dict[str, Any]], kept_fails: List[Tuple[int, float]]) -> Tuple[bool, List[int], bool]:
    """Check whether >=3 windowed full writes show >=2 failures or non-convergent sizes."""
    if len(kept) < 3:
        return False, [], False
    locs = [ev["loc"] for ev in kept if ev.get("loc") is not None]
    byte_lens = [ev["bytes"] for ev in kept if ev.get("bytes") is not None]
    osc = seq_non_convergent(locs) or (len(locs) < 3 and seq_non_convergent(byte_lens))
    return (len(kept_fails) >= 2 or osc), locs, osc


def match_verifier_write_targets(
    write_history: Dict[str, List[Dict[str, Any]]], err_class: str, content: str, last_cmd: str,
) -> List[str]:
    """Match failed verifier output against recently written files (fallback to latest)."""
    mypy_base = err_class.split(":", 1)[1] if err_class.startswith("mypy:") else ""
    matched = [
        wp for wp, evs in write_history.items() if evs and (
            (mypy_base and os.path.basename(wp) == mypy_base)
            or os.path.basename(wp) in content or os.path.basename(wp) in last_cmd
        )
    ]
    if matched:
        return matched
    active = [(evs[-1]["turn"], wp) for wp, evs in write_history.items() if evs]
    return [max(active)[1]] if active else []


def is_no_write_tilt(turns: int, elapsed: float, has_deliv: bool, args: Any) -> bool:
    """Return True if turn count or elapsed time breaches no-write thresholds."""
    eff_sec = (480.0 if has_deliv else 900.0) if args.no_write_sec is None else args.no_write_sec
    if args.no_write_turns > 0 and turns >= args.no_write_turns:
        return True
    return eff_sec > 0 and turns >= args.min_no_write_turns and elapsed >= eff_sec


def compute_no_write_elapsed(
    latest_ep: Optional[float], step_start: Optional[float], wall_start: Optional[float], now: float,
) -> float:
    """Compute max elapsed no-write duration from transcript timestamps and wall clock."""
    step_el = (latest_ep - step_start) if (latest_ep is not None and step_start is not None) else 0.0
    wall_el = (now - wall_start) if wall_start is not None else 0.0
    return max(0.0, step_el, wall_el)


def init_watch_checkpoint(args: Any, now: float) -> Tuple[Dict[str, Any], Set[str], Dict[str, Any]]:
    """Initialize checkpoint metadata, retired IDs, and per-file saved state."""
    ckpt = load_checkpoint(args.checkpoint)
    ckpt["session_start_epoch"] = ckpt.get("session_start_epoch") or now
    if args.after_epoch is not None and args.after_epoch > float(ckpt.get("last_extend_epoch", 0.0)):
        ckpt["last_extend_epoch"] = float(args.after_epoch)
        ckpt["extension_count"] = int(ckpt.get("extension_count", 0)) + 1
    return ckpt, set(ckpt.get("retired_children") or []), (ckpt.get("files") or {})


def watcher_matches_retired(path: str, realpath: str, conv_id: Optional[str], retired_ids: Set[str]) -> bool:
    """Return True if watcher corresponds to a retired conversation ID or path."""
    norm_p, norm_rp = path.replace("\\", "/"), realpath.replace("\\", "/")
    if realpath in retired_ids or path in retired_ids or (conv_id and conv_id in retired_ids):
        return True
    return any(f"/{cid}/" in norm_p or f"/{cid}/" in norm_rp for cid in retired_ids if cid)


READ_ONLY_INDICATORS = (
    "you are code critic", "you are code-critic", "ты — code critic", "ты - code critic",
    "context-isolated adversarial", "strict read-only", "read-only audit posture",
    "do not have edit_file or write_file", "read-only research", "read-only mode",
    "type_name: research", "you are the wiki analyst", "you are the wiki reviewer",
)


def is_read_only_role_entry(entry: Dict[str, Any]) -> Tuple[bool, bool]:
    """Return (checked, is_read_only) for initial prompt entry."""
    step_type, content_str = entry.get("type"), str(entry.get("content", "")).strip()
    if (step_type in ("SYSTEM_MESSAGE", "USER_INPUT") or (step_type is None and not entry.get("tool_calls"))) and content_str:
        header = content_str[:800].lower()
        return True, any(ind in header for ind in READ_ONLY_INDICATORS)
    return False, False


def extract_retired_subagents(entry: Dict[str, Any]) -> Tuple[Set[str], bool]:
    """Extract killed ConversationIds or kill_all signal from parent manage_subagents."""
    retired: Set[str] = set()
    kill_all = False
    for call in entry.get("tool_calls") or []:
        if call.get("name") == "manage_subagents":
            cargs = call.get("args") or {}
            act = decode_tool_arg(cargs.get("Action"))
            if act == "kill_all":
                kill_all = True
            elif act == "kill":
                retired.update(decode_str_list(cargs.get("ConversationIds")))
    return retired, kill_all


