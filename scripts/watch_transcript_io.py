#!/usr/bin/env python3
"""Transcript JSONL IO, untruncated lookup, and background-task state helpers.

Pure Python 3 standard library only (zero local module dependencies).
"""

import json
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple

IGNORE_BG_PREFIXES = (
    "Showing lines ",
    "Partial read (",
    "The tool's output was truncated",
    "Command exited with code",
    "Command output:",
)
_TRANSCRIPT_HEADER_RE = re.compile(r"^(?:(?:Created|Completed) At:[^\n]*\r?\n)+")
BG_TASK_START_RE = re.compile(
    r"^Tool is running as a background task with task id:\s*([A-Za-z0-9_./-]+)"
)
BG_TASK_CLOSED_PATTERNS = (
    re.compile(r'Task id\s+"([^"]+)"\s+finished with result:'),
    re.compile(r'Task(?:\s+id)?\s+"([^"]+)"\s+(?:was\s+)?cancell?ed'),
)
BG_GENERIC_CLOSED_PATTERNS = (
    re.compile(r'^Task id\s+"([^"]+)"\s+finished with result:'),
    re.compile(r'^Task(?:\s+id)?\s+"([^"]+)"\s+(?:was\s+)?cancell?ed'),
)
_FULL_TAIL_BYTES = 2 * 1024 * 1024
_TRUNCATED_SUFFIX_RE = re.compile(r"\n<truncated \d+ bytes>$")
_MAX_PROGRESS_MSG_LEN = 240
_FINAL_VERDICT_RE = re.compile(
    r"(?:^|[^A-Za-z0-9])(?:DONE|APPROV(?:E|ED)|BLOCK(?:ED)?|WARN(?:ING)?|"
    r"COMPLET(?:E|ED)|FINISHED|FINAL(?:\s+REPORT)?|PASS(?:ED)?|FAIL(?:ED)?|ERRORS?|"
    r"LGTM|READY\s+(?:TO\s+MERGE|FOR\s+REVIEW)|SHIP\s+IT|WRAPPED\s+UP|"
    r"ALL\s+CHECKS\s+GREEN|ZERO\s+DEFECTS)(?:$|[^A-Za-z0-9])"
    r"|(?:^|[^A-Za-z0-9])VERDICT\s*:",
    re.IGNORECASE,
)
_BENIGN_PROGRESS_PHRASE_RE = re.compile(
    r"\b(?:0\s+errors?|error\s+handling|phase\s+\d+\s+complete|done\s+uploading)\b",
    re.IGNORECASE,
)
_PROGRESS_MARKER_RE = re.compile(
    r"^(?:[\s#*\[`_>]+)?(?:"
    r"(?:TARBALL_UPLOADED|BUILD_STARTED|IN_PROGRESS|WAITING_FOR_TASK)(?![A-Za-z0-9_])"
    r"|STATUS:\s*(?:PROGRESS|RUNNING)(?![A-Za-z0-9_])"
    r"|MILESTONE:|PROGRESS:|CHECKPOINT:"
    r")",
    re.IGNORECASE,
)


def is_progress_only_message(raw_msg: Any) -> bool:
    """Return True for a concise single-line progress marker with no final verdict."""
    if isinstance(raw_msg, str) and "\n<truncated " in raw_msg:
        return False
    msg = str(decode_tool_arg(raw_msg) or "").strip()
    if not msg or len(msg) > _MAX_PROGRESS_MSG_LEN or "\n" in msg or "\r" in msg:
        return False
    if not _PROGRESS_MARKER_RE.match(msg):
        return False
    return not _FINAL_VERDICT_RE.search(_BENIGN_PROGRESS_PHRASE_RE.sub("", msg))


def count_read_file_only_calls(tool_calls: List[Dict[str, Any]]) -> int:
    """Return read_file count when all non-update_focus calls in a turn are read_file, else 0."""
    non_focus = [c.get("name") for c in tool_calls if c.get("name") != "update_focus"]
    return len(non_focus) if non_focus and all(name == "read_file" for name in non_focus) else 0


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


def strip_transcript_headers(txt: str) -> str:
    """Strip leading whitespace and Created/Completed At transcript header lines."""
    return _TRANSCRIPT_HEADER_RE.sub("", txt.lstrip()).lstrip()


def task_id_matches(a: str, b: str) -> bool:
    """Return True when task IDs match exactly or across <conv>/task suffix."""
    return a == b or a.endswith("/" + b) or b.endswith("/" + a)


def extract_closed_bg_task_ids(txt: str, step_type: Any) -> List[str]:
    """Extract background task IDs closed by a transcript entry without matching quoted tool output."""
    if not txt:
        return []
    body = strip_transcript_headers(txt)
    if not body or body.startswith(IGNORE_BG_PREFIXES):
        return []
    if step_type in ("SYSTEM_MESSAGE", "CORTEX_STEP_TYPE_SYSTEM_MESSAGE"):
        return [tid for pat in BG_TASK_CLOSED_PATTERNS for tid in pat.findall(body)]
    if step_type in ("GENERIC", "CORTEX_STEP_TYPE_GENERIC", None):
        hits: List[str] = []
        for pat in BG_GENERIC_CLOSED_PATTERNS:
            m = pat.match(body)
            if m:
                hits.append(m.group(1))
        return hits
    return []


def iter_jsonl_growth(path: str, offset: int) -> Tuple[List[Tuple[int, Dict[str, Any]]], int]:
    """Read complete JSONL entries from byte offset; returns ([(end_pos, entry)], tail_offset)."""
    entries: List[Tuple[int, Dict[str, Any]]] = []
    cur = offset
    with open(path, "rb") as f:
        f.seek(offset)
        for raw in iter(f.readline, b""):
            end_pos, s = f.tell(), raw.decode("utf-8", errors="replace").strip()
            if not s:
                cur = end_pos
                continue
            try:
                obj = json.loads(s)
            except Exception:
                if not raw.endswith(b"\n"):
                    break
                cur = end_pos
                continue
            if isinstance(obj, dict):
                entries.append((end_pos, obj))
            cur = end_pos
    return entries, cur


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


def _extract_full_cmd(obj: Dict[str, Any], call_idx: int, run_ord: int) -> Optional[str]:
    calls = obj.get("tool_calls") or (obj.get("plannerResponse") or {}).get("toolCalls") or []
    if not isinstance(calls, list):
        return None
    if 0 <= call_idx < len(calls) and isinstance(calls[call_idx], dict) and calls[call_idx].get("name") == "run_command":
        chosen: Optional[Dict[str, Any]] = calls[call_idx]
    else:
        rc = [c for c in calls if isinstance(c, dict) and c.get("name") == "run_command"]
        chosen = rc[run_ord] if 0 <= run_ord < len(rc) else None
    raw = (chosen.get("args") or {}).get("CommandLine") if chosen is not None else None
    return str(decode_tool_arg(raw)) if raw is not None else None


def _match_full_entry(raw: bytes, step_index: Any, created_at: Any, step_type: Any, tok: bytes) -> Optional[Dict[str, Any]]:
    if b"run_command" not in raw or (tok and tok not in raw):
        return None
    try:
        obj = json.loads(raw.decode("utf-8", errors="replace").strip())
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None
    if step_index is not None:
        si = obj.get("step_index")
        return obj if (not isinstance(si, bool) and si == step_index) else None
    return obj if (created_at and obj.get("created_at") == created_at and (not step_type or obj.get("type") in (None, step_type))) else None


def _scan_full_stream(f: Any, limit: int, step_idx: Any, created_at: Any, step_type: Any, tok: bytes) -> Optional[Dict[str, Any]]:
    f.seek(0)
    for raw in iter(f.readline, b""):
        hit = _match_full_entry(raw, step_idx, created_at, step_type, tok)
        if hit is not None:
            return hit
        if f.tell() > limit:
            break
    return None


def lookup_full_run_command(transcript_path: str, entry: Dict[str, Any], call_idx: int, run_ord: int = 0) -> Optional[str]:
    """Resolve untruncated run_command CommandLine from sibling transcript_full.jsonl."""
    full_path = os.path.join(os.path.dirname(transcript_path), "transcript_full.jsonl")
    step_idx, created_at, step_type = entry.get("step_index"), entry.get("created_at"), entry.get("type")
    if not os.path.isfile(full_path) or (step_idx is None and not created_at):
        return None
    tok = str(step_idx if step_idx is not None else created_at).encode("utf-8", errors="ignore")
    try:
        with open(full_path, "rb") as f:
            start = max(0, os.fstat(f.fileno()).st_size - _FULL_TAIL_BYTES)
            f.seek(start)
            for raw in reversed(f.read().splitlines()[1 if start > 0 else 0 :]):
                hit = _match_full_entry(raw, step_idx, created_at, step_type, tok)
                if hit is not None:
                    return _extract_full_cmd(hit, call_idx, run_ord)
            hit = _scan_full_stream(f, start, step_idx, created_at, step_type, tok) if start > 0 else None
            return _extract_full_cmd(hit, call_idx, run_ord) if hit is not None else None
    except Exception:
        return None


def _closed_ids_from_line(raw: bytes, candidate_tasks: Set[str]) -> Set[str]:
    low = raw.lower()
    if b"finished with result:" not in low and b"canceled" not in low and b"cancelled" not in low:
        return set()
    try:
        obj = json.loads(raw.decode("utf-8", errors="replace").strip())
    except Exception:
        return set()
    if not isinstance(obj, dict):
        return set()
    sub = obj.get("systemMessage")
    txt = obj.get("content") if isinstance(obj.get("content"), str) else (sub.get("systemMessage", "") if isinstance(sub, dict) else "")
    hits = extract_closed_bg_task_ids(txt, obj.get("type"))
    return {c for c in candidate_tasks for tid in hits if task_id_matches(c, tid)}


def _scan_closed_tasks_file(path: str, candidate_tasks: Set[str]) -> Set[str]:
    if not os.path.isfile(path):
        return set()
    found: Set[str] = set()
    try:
        with open(path, "rb") as f:
            for raw in f:
                found.update(_closed_ids_from_line(raw, candidate_tasks))
                if len(found) == len(candidate_tasks):
                    break
    except Exception:
        return found
    return found


def find_closed_bg_tasks(transcript_path: str, candidate_tasks: Set[str]) -> Set[str]:
    """Scan compact and sibling full transcripts for finished/cancelled task notices."""
    if not candidate_tasks:
        return set()
    full_path = os.path.join(os.path.dirname(transcript_path), "transcript_full.jsonl")
    paths = [transcript_path] + ([full_path] if os.path.isfile(full_path) and os.path.realpath(full_path) != os.path.realpath(transcript_path) else [])
    closed: Set[str] = set()
    for p in paths:
        if len(closed) == len(candidate_tasks):
            break
        closed.update(_scan_closed_tasks_file(p, candidate_tasks))
    return closed
