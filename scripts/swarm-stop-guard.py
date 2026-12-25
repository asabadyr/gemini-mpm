#!/usr/bin/env python3
"""Antigravity Stop hook preventing silent /swarm coordinator stalls.

Inspects Stop hook metadata, .system_generated/swarm/{swarm,members}.json, and
the latest merged logical turn in transcript_full.jsonl (falling back to
transcriptPath). Fails open on malformed inputs, worker conversations, Q&A,
clean summaries, and active continuation turns. Pure Python >=3.8 stdlib only.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any, Dict, List, Optional, Set, Tuple

SCRIPTS_DIR = os.path.abspath(os.path.dirname(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from stop_guard_checks import DONE_RE as _DONE_RE, check_unresolved_self_check, has_dangling_question_promise  # noqa: E402
from watch_helpers import extract_conv_id, is_read_only_role_entry, save_checkpoint  # noqa: E402

DELEGATION_TOOLS: Set[str] = {"swarm", "swarm_wait", "post_message", "invoke_subagent", "run_workflow", "run_command"}
NON_WORKER_ROLES: Set[str] = {"coordinator", "monitor", "narrator"}
ACTIVE_PHASES: Set[str] = {"", "RUNNING", "WORKING", "ACTIVE"}
TRIGGER_STEP_TYPES: Set[str] = {"USER_INPUT", "SYSTEM_MESSAGE"}

_FENCED_CODE_RE = re.compile(
    r"(?m)^[ \t]*(?:(`{3,})[^`\n]*\n[\s\S]*?^[ \t]*\1`*[ \t]*$|(~{3,})[^\n]*\n[\s\S]*?^[ \t]*\2~*[ \t]*$)"
)
_INLINE_CODE_RE = re.compile(r"`+[^`\n]*`+")
_MD_LINK_RE = re.compile(r"\[[^\]]*\]\([^)\s]+(?:\([^)\s]*\)[^)\s]*)*\)")
_BARE_URL_RE = re.compile(r"(?:sidecar|https?|file)://[^\s<>)\]]+", re.IGNORECASE)

_QA_PHRASE_RE = re.compile(
    r"(?:^|[\s.!?;:\u2014-])(?:"
    r"подскажите|уточните|выберите|подтвердите|какой\s+вариант|каким\s+вариантом|"
    r"нужно\s+ли|делать\s+ли|продолжать\s+ли|согласны\s+ли|ждать\s+ли|"
    r"жду\s+(?:вашего\s+)?(?:ответа|подтверждения|решения)|please\s+confirm|which\s+option|"
    r"should\s+i\s+(?:proceed|continue|run|start|go)|would\s+you\s+like|do\s+you\s+want\s+me\s+to|"
    r"let\s+me\s+know|please\s+(?:advise|clarify|choose|specify)|can\s+you\s+confirm|"
    r"waiting\s+for\s+(?:your|user)\s+(?:approval|confirmation|input|answer|reply))\b",
    re.IGNORECASE,
)
_LAUNCH_RE = re.compile(
    r"(?:\b(?:запускаю|передаю(?:\s+данные)?|направляю|отправляю|делегирую|поднимаю|стартую)\b|"
    r"\b(?:launching|spawning|handing\s+off|delegating(?:\s+to)?|dispatching)\b|"
    r"\bstarting\s+(?:wave|worker|agent|collector|analyst|verifier|critic|review|audit|collection|analysis)\b)",
    re.IGNORECASE,
)
_ONGOING_RE = re.compile(
    r"(?:\b(?:переходим\s+к|продолжаем|жд[её]м\s+завершения|ожидаем\s+завершения|следующ(?:ая|ий)\s+(?:волна|этап|шаг))\b|"
    r"\b(?:moving\s+to\s+(?:the\s+)?next\s+(?:wave|phase|step)|proceeding\s+(?:straight\s+)?to|"
    r"waiting\s+on\s+(?!the\s+user\b|your\b)|"
    r"waiting\s+for\s+(?:workers?|completion|the\s+(?:wave|build|test|run|verifier|collector|analyst))|"
    r"continuing\s+(?:with|to)\s+(?:the\s+)?next)\b)",
    re.IGNORECASE,
)
_CLAUSE_SPLIT_RE = re.compile(r"[.!?;:\n\u2014]|--")
_NEG_PREFIX_RE = re.compile(
    r"(?:^|\b)(?:(?:won['\u2019]t|can['\u2019]t|don['\u2019]t|doesn['\u2019]t|didn['\u2019]t|"
    r"wouldn['\u2019]t|shouldn['\u2019]t|isn['\u2019]t|aren['\u2019]t|haven['\u2019]t|hasn['\u2019]t|"
    r"will\s+not|would\s+not|do\s+not|does\s+not|did\s+not|are\s+not|is\s+not|have\s+not|has\s+not|"
    r"cannot|never|not|without|avoid|не|без|ни)(?:\s+\w+){0,4}"
    r"|no(?:\s+(?:need|plans?|reason)\s+(?:to|for))?)\s*$",
    re.IGNORECASE,
)
_CLAUSE_COND_RE = re.compile(r"(?:^|\b)(?:если|когда|раз|при\s+условии|if|when|unless|in\s+case|assuming|provided\s+that)\b", re.IGNORECASE)
_CLAUSE_SKIP_RE = re.compile(r"(?:^|\b)(?:вместо|до|после|before|after|instead\s+of|skip|skipped)(?:\s+\w+){0,2}\s*$", re.IGNORECASE)
_MODEL_PLACEHOLDER_RE = re.compile(r"\bMODEL_PLACEHOLDER_M\d+\b")
_RAW_MODEL_KEY_RE = re.compile(r"""(?m)^\s*(?:-\s+)?model:\s*["']?MODEL_PLACEHOLDER_M\d+\b""")
_RAW_CHATS_KEY_RE = re.compile(r"(?m)^\s*chats:\s*$")
_RAW_AGENT_TYPE_RE = re.compile(r"(?m)^\s*(?:-\s+)?agent_type:\s*\S+")
_RAW_YAML_ID_RE = re.compile(r"(?m)^\s*-\s+id:\s*\S+")
_STOP_HOOK_CONT_RE = re.compile(
    r"^(?:(?:Created|Completed) At:[^\n]*\r?\n)*\s*"
    r"(?:The following is a <SYSTEM_MESSAGE>[^\n]*\s*<SYSTEM_MESSAGE>\s*)?"
    r"stop hook blocked termination:",
    re.IGNORECASE,
)
_WATCH_EXIT_RE = re.compile(r'"exit_code"\s*:\s*(?:1[0-9]|20)\b')
_WATCH_ALERT_RE = re.compile(r'"alert"\s*:\s*"[A-Z_]{4,}"')
_STATE_DIR_ENV = "AGY_MPM_STOP_GUARD_STATE_DIR"


def _allow() -> Dict[str, str]:
    return {"decision": "allow"}


def _continue(reason: str) -> Dict[str, str]:
    return {"decision": "continue", "reason": reason}


def _load_json_dict(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _is_safe_id(conv_id: str) -> bool:
    return bool(conv_id) and "/" not in conv_id and "\\" not in conv_id and ".." not in conv_id


def _find_swarm_dir(transcript_path: str, conv_id: str) -> Optional[Path]:
    candidates: List[Path] = []
    if transcript_path:
        tp = Path(transcript_path)
        candidates.extend((tp.resolve().parent.parent / "swarm", tp.parent.parent / "swarm"))
    if _is_safe_id(conv_id):
        home = Path.home()
        for app_dir in (".gemini/antigravity", ".gemini/antigravity-cli", ".gemini/antigravity-ide"):
            candidates.append(home / app_dir / "brain" / conv_id / ".system_generated" / "swarm")
    for cand in candidates:
        if (cand / "swarm.json").is_file() and (cand / "members.json").is_file():
            return cand
    return None


def _iter_members(members_raw: Any) -> Optional[List[Tuple[str, Dict[str, Any]]]]:
    if isinstance(members_raw, dict):
        return [(str(k), v) for k, v in members_raw.items() if isinstance(v, dict)]
    if isinstance(members_raw, list):
        return [(str(e.get("name") or i), e) for i, e in enumerate(members_raw) if isinstance(e, dict)]
    return None


def _is_coordinator_session(
    swarm_data: Dict[str, Any], members: List[Tuple[str, Dict[str, Any]]], conv_id: str
) -> bool:
    if not conv_id:
        return False
    matched_coord = False
    for name, member in members:
        m_cid = str(member.get("conversation_id") or member.get("conversationId") or "").strip()
        if m_cid != conv_id:
            continue
        role = str(member.get("role") or "").strip().lower()
        if role == "coordinator" or name.lower() == "coordinator":
            matched_coord = True
        else:
            return False
    swarm_id = str(swarm_data.get("swarm_id") or swarm_data.get("swarmId") or "").strip()
    return matched_coord or swarm_id == conv_id


def _is_working_worker(name: str, member: Dict[str, Any]) -> bool:
    role = str(member.get("role") or "").strip().lower()
    if role in NON_WORKER_ROLES or name.strip().lower() in NON_WORKER_ROLES or member.get("killed") is True:
        return False
    phase = str(member.get("phase") or "").strip().upper()
    desired = str(member.get("desired_state") or member.get("desiredState") or "").strip().upper()
    if phase not in ACTIVE_PHASES or desired not in ACTIVE_PHASES:
        return False
    explicit = str(member.get("state") or member.get("status") or "").strip().lower()
    if explicit:
        return explicit == "working"
    return str(member.get("wake_mode") or member.get("wakeMode") or "").strip().lower() == "working"


def _resolve_transcript_file(transcript_path: str) -> Optional[Path]:
    if not transcript_path:
        return None
    tp = Path(transcript_path)
    full_tp = tp.with_name("transcript_full.jsonl")
    if tp.name != "transcript_full.jsonl" and full_tp.is_file() and full_tp.stat().st_size > 0:
        return full_tp
    return tp if tp.is_file() else None


def _normalize_step_type(entry: Dict[str, Any]) -> str:
    raw = str(entry.get("type") or "").strip().upper()
    if raw.startswith("CORTEX_STEP_TYPE_"):
        raw = raw[len("CORTEX_STEP_TYPE_") :]
    if raw:
        return raw
    for key, mapped in (
        ("userInput", "USER_INPUT"), ("user_input", "USER_INPUT"),
        ("systemMessage", "SYSTEM_MESSAGE"), ("system_message", "SYSTEM_MESSAGE"),
        ("plannerResponse", "PLANNER_RESPONSE"), ("planner_response", "PLANNER_RESPONSE"),
    ):
        if key in entry:
            return mapped
    return ""


def _parse_jsonl_chunk(raw_text: str, drop_first: bool) -> List[Dict[str, Any]]:
    lines = raw_text.splitlines()[1:] if drop_first else raw_text.splitlines()
    entries: List[Dict[str, Any]] = []
    for line in lines:
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except Exception:
            continue
        if isinstance(obj, dict):
            entries.append(obj)
    return entries


def _group_turns(entries: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
    turns: List[List[Dict[str, Any]]] = []
    curr: List[Dict[str, Any]] = []
    in_trigger_batch = False
    for entry in entries:
        if _normalize_step_type(entry) in TRIGGER_STEP_TYPES:
            if not in_trigger_batch and curr:
                turns.append(curr)
                curr = []
            in_trigger_batch = True
        else:
            in_trigger_batch = False
        curr.append(entry)
    if curr:
        turns.append(curr)
    return turns


def _entry_sys_text(entry: Dict[str, Any]) -> str:
    content = entry.get("content")
    if isinstance(content, str):
        return content
    sub = entry.get("systemMessage")
    return sub.get("systemMessage", "") if isinstance(sub, dict) and isinstance(sub.get("systemMessage"), str) else ""


def _is_stop_hook_continuation_turn(turn: List[Dict[str, Any]]) -> bool:
    saw_trigger = False
    for entry in turn:
        st = _normalize_step_type(entry)
        if st not in TRIGGER_STEP_TYPES:
            break
        saw_trigger = True
        if st != "SYSTEM_MESSAGE" or not _STOP_HOOK_CONT_RE.match(_entry_sys_text(entry).lstrip()):
            return False
    return saw_trigger


def _find_anchor_turn(turns: List[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    idx = len(turns) - 1
    while idx > 0 and _is_stop_hook_continuation_turn(turns[idx]):
        idx -= 1
    return turns[idx] if turns else []


def _read_tail_turns(path: Path, need_anchor: bool = False) -> List[List[Dict[str, Any]]]:
    try:
        size = path.stat().st_size
    except Exception:
        return []
    if size <= 0:
        return []
    window = 524288
    while True:
        offset = max(0, size - window)
        with path.open("rb") as f:
            f.seek(offset)
            raw = f.read().decode("utf-8", errors="replace")
        turns = _group_turns(_parse_jsonl_chunk(raw, drop_first=(offset > 0)))
        anchor_ok = (not need_anchor) or any(not _is_stop_hook_continuation_turn(t) for t in turns[1:])
        if offset == 0 or (len(turns) >= 2 and anchor_ok):
            return turns
        window *= 4


def _read_last_turn(path: Path) -> List[Dict[str, Any]]:
    turns = _read_tail_turns(path, need_anchor=False)
    return turns[-1] if turns else []


def _extract_tool_names(entry: Dict[str, Any], obj: Dict[str, Any]) -> List[str]:
    raw_calls: Any = None
    for container in (entry, obj):
        for key in ("tool_calls", "toolCalls"):
            val = container.get(key)
            if isinstance(val, list) and val:
                raw_calls = val
                break
        if raw_calls is not None:
            break
    if not isinstance(raw_calls, list):
        return []
    return [str(c.get("name") or c.get("toolName") or "").strip() for c in raw_calls if isinstance(c, dict) and str(c.get("name") or c.get("toolName") or "").strip()]


def _extract_planner_info(entry: Dict[str, Any]) -> Tuple[List[str], str]:
    sub = entry.get("plannerResponse") or entry.get("planner_response")
    obj = sub if isinstance(sub, dict) else entry
    names = _extract_tool_names(entry, obj)
    raw_content = entry.get("content")
    if isinstance(raw_content, str) and raw_content.strip():
        return names, raw_content
    for key in ("response", "content"):
        alt = obj.get(key)
        if isinstance(alt, str) and alt.strip():
            return names, alt
    return names, ""


def _extract_turn_details(turn: List[Dict[str, Any]]) -> Tuple[Set[str], List[str], str, str]:
    tools_in_turn: Set[str] = set()
    last_tools: List[str] = []
    final_text = last_text = ""
    for entry in turn:
        if _normalize_step_type(entry) != "PLANNER_RESPONSE":
            continue
        names, content = _extract_planner_info(entry)
        tools_in_turn.update(names)
        last_tools, last_text = names, content
        if content.strip():
            final_text = content
    return tools_in_turn, last_tools, final_text, last_text


def _strip_for_intent(text: str) -> str:
    cleaned = _MD_LINK_RE.sub(" ", _INLINE_CODE_RE.sub(" ", _FENCED_CODE_RE.sub(" ", text)))
    return _BARE_URL_RE.sub(" ", cleaned)


def _active_clause_before(text: str, start: int) -> str:
    seg = text[max(0, start - 96) : start]
    last_sep = -1
    for sep in _CLAUSE_SPLIT_RE.finditer(seg):
        last_sep = sep.end()
    return seg[last_sep:] if last_sep >= 0 else seg


def _last_match_pos(text: str, pattern: re.Pattern, allow_clause_skip: bool) -> int:
    last_pos = -1
    for match in pattern.finditer(text):
        clause = _active_clause_before(text, match.start())
        if _NEG_PREFIX_RE.search(clause):
            continue
        if allow_clause_skip and (_CLAUSE_COND_RE.search(clause) or _CLAUSE_SKIP_RE.search(clause)):
            continue
        last_pos = match.start()
    return last_pos


def _is_qa_exempt(stripped: str, last_action_pos: int) -> bool:
    if _QA_PHRASE_RE.search(stripped):
        return True
    q_pos = stripped.rfind("?")
    return q_pos >= 0 and q_pos > last_action_pos


def _check_stop_preconditions(payload: Dict[str, Any]) -> bool:
    term = str(payload.get("terminationReason") or payload.get("termination_reason") or "").strip()
    if term not in ("NO_TOOL_CALL", "EXECUTOR_TERMINATION_REASON_NO_TOOL_CALL"):
        return False
    idle = payload["fullyIdle"] if "fullyIdle" in payload else payload.get("fully_idle")
    cont = payload["continuationActive"] if "continuationActive" in payload else payload.get("continuation_active")
    return idle is True and cont is not True and not str(payload.get("error") or "").strip()


def _is_watchdog_alert_text(text: str) -> bool:
    return bool(_WATCH_EXIT_RE.search(text) and _WATCH_ALERT_RE.search(text))


def _is_likely_child_worker(tfile: Path) -> bool:
    try:
        with tfile.open("r", encoding="utf-8", errors="replace") as f:
            first_raw = f.readline(32768).strip()
        obj = json.loads(first_raw) if first_raw else None
    except Exception:
        return False
    if not isinstance(obj, dict) or _normalize_step_type(obj) != "SYSTEM_MESSAGE":
        return False
    if is_read_only_role_entry(obj)[1]:
        return True
    raw_txt = _entry_sys_text(obj)
    low = raw_txt.lower()
    return ("you are running as a subagent" in low) or ("[message]" in low and "sender=" in low and not _is_watchdog_alert_text(raw_txt))


def _has_raw_chats_dump(text: str) -> bool:
    if not text:
        return False
    unfenced = _INLINE_CODE_RE.sub(" ", _FENCED_CODE_RE.sub(" ", text))
    if _RAW_MODEL_KEY_RE.search(unfenced):
        return True
    has_chats = bool(_RAW_CHATS_KEY_RE.search(unfenced))
    has_fields = bool(_RAW_AGENT_TYPE_RE.search(unfenced) or _RAW_YAML_ID_RE.search(unfenced))
    return (has_chats and has_fields) or bool(_MODEL_PLACEHOLDER_RE.search(unfenced) and (has_chats or has_fields))


def _is_post_watchdog_alert_turn(turn: List[Dict[str, Any]]) -> bool:
    last_trigger_alert = False
    for entry in turn:
        st = _normalize_step_type(entry)
        if st == "USER_INPUT":
            last_trigger_alert = False
        elif st == "SYSTEM_MESSAGE":
            last_trigger_alert = _is_watchdog_alert_text(_entry_sys_text(entry))
        elif st == "PLANNER_RESPONSE":
            break
    return last_trigger_alert


def _turn_fingerprint(turn: List[Dict[str, Any]]) -> str:
    seed = turn[0] if turn else {}
    parts = (str(seed.get("step_index", "")), str(seed.get("created_at", "")), _entry_sys_text(seed)[:200], _normalize_step_type(seed))
    return hashlib.sha256("|".join(parts).encode("utf-8", errors="ignore")).hexdigest()[:16]


def _consume_retry(conv_id: str, rule_key: str, turn_fp: str, max_retries: int) -> bool:
    if not _is_safe_id(conv_id):
        return False
    state_dir = os.environ.get(_STATE_DIR_ENV) or os.path.join(tempfile.gettempdir(), "agy-mpm-stop-guard-state")
    try:
        os.makedirs(state_dir, exist_ok=True)
    except Exception:
        return False
    if not os.access(state_dir, os.W_OK):
        return False
    state_path = Path(state_dir) / f"{conv_id}.json"
    data = _load_json_dict(state_path) or {}
    rules = data.get("rules") if isinstance(data.get("rules"), dict) else {}
    prev = rules.get(rule_key) if isinstance(rules.get(rule_key), dict) else {}
    count = int(prev.get("count", 0)) if prev.get("fp") == turn_fp else 0
    if count >= max_retries:
        return False
    rules[rule_key], data["rules"] = {"fp": turn_fp, "count": count + 1}, rules
    return bool(save_checkpoint(str(state_path), data))


def _evaluate_non_swarm(tfile: Path, conv_id: str) -> Dict[str, str]:
    if _is_likely_child_worker(tfile):
        return _allow()
    turns = _read_tail_turns(tfile, need_anchor=True)
    if not turns:
        return _allow()
    turn, anchor_turn = turns[-1], _find_anchor_turn(turns)
    tools_in_turn, last_tools, final_text, last_text = _extract_turn_details(turn)
    if not last_tools and _has_raw_chats_dump(last_text):
        if _consume_retry(conv_id, "raw_dump", _turn_fingerprint(anchor_turn), max_retries=2):
            return _continue(
                "Stop Guard: Detected malformed raw chats:/MODEL_PLACEHOLDER_ output with 0 tool calls. "
                "Inspect live state and continue with a proper prose reply or tool call."
            )
        return _allow()
    if not tools_in_turn and _is_post_watchdog_alert_turn(turn):
        stripped = _strip_for_intent(final_text)
        if (
            not _is_qa_exempt(stripped, -1)
            and not _DONE_RE.search(stripped)
            and _consume_retry(conv_id, "post_watch_alert", _turn_fingerprint(turn), max_retries=1)
        ):
            return _continue(
                "Stop Guard: Received an mpm-live-watch alert (exit 10..20) and stopped with 0 tool calls. "
                "Inspect the alerted transcript/task state or deliver an explicit final/user-confirmation reply."
            )
    sc_reason = check_unresolved_self_check(final_text, tools_in_turn, _strip_for_intent)
    if sc_reason and _consume_retry(conv_id, "visible_self_check", _turn_fingerprint(anchor_turn), max_retries=1):
        return _continue(sc_reason)
    if (
        has_dangling_question_promise(final_text, tools_in_turn, _strip_for_intent, _NEG_PREFIX_RE, _CLAUSE_SPLIT_RE)
        and _consume_retry(conv_id, "dangling_question", _turn_fingerprint(anchor_turn), max_retries=1)
    ):
        return _continue(
            "Stop Guard: Your reply promised clarifying questions for the user to answer, but neither called "
            "ask_question nor included any '?' question. Call ask_question now "
            "(or, only if ask_question is unavailable, list concise numbered questions ending with '?')."
        )
    return _allow()


def _evaluate_coordinator(tfile: Path, members: List[Tuple[str, Dict[str, Any]]], conv_id: str = "") -> Dict[str, str]:
    turns = _read_tail_turns(tfile, need_anchor=True)
    tools_in_turn, _, final_text, _ = _extract_turn_details(turns[-1]) if turns else (set(), [], "", "")
    if not final_text.strip():
        return _allow()
    if not (tools_in_turn & DELEGATION_TOOLS):
        stripped = _strip_for_intent(final_text)
        working_count = sum(1 for name, m in members if _is_working_worker(name, m))
        last_launch = _last_match_pos(stripped, _LAUNCH_RE, allow_clause_skip=True)
        last_done = _last_match_pos(stripped, _DONE_RE, allow_clause_skip=False)
        if working_count == 0:
            if not _is_qa_exempt(stripped, last_launch) and last_launch > last_done:
                return _continue(
                    "Swarm Stop Guard: Reply announced launching or handing off work while 0 delegation/wait tools "
                    "(swarm, swarm_wait, post_message, invoke_subagent, run_workflow, run_command) ran and 0 workers "
                    "are active. Execute swarm(add/model) or post_message and swarm_wait now."
                )
        else:
            last_ongoing = _last_match_pos(stripped, _ONGOING_RE, allow_clause_skip=True)
            last_transition = max(last_launch, last_ongoing)
            if not _is_qa_exempt(stripped, last_transition) and "read_board" in tools_in_turn and last_transition > last_done:
                return _continue(
                    f"Swarm Stop Guard: read_board ran and reply indicates ongoing execution while {working_count} worker(s) "
                    "remain active without swarm_wait or delegation tools. Call swarm_wait (or spawn/message next wave) now."
                )
    sc_reason = check_unresolved_self_check(final_text, tools_in_turn, _strip_for_intent)
    if sc_reason and (not conv_id or _consume_retry(conv_id, "visible_self_check", _turn_fingerprint(_find_anchor_turn(turns)), max_retries=1)):
        return _continue(sc_reason)
    return _allow()


def _load_coordinator_from_dir(
    swarm_dir: Path, tpath: str, conv_id: str,
) -> Optional[Tuple[Path, List[Tuple[str, Dict[str, Any]]]]]:
    swarm_data = _load_json_dict(swarm_dir / "swarm.json")
    members_data = _load_json_dict(swarm_dir / "members.json")
    members = _iter_members(members_data.get("members")) if members_data else None
    if not swarm_data or members is None or not _is_coordinator_session(swarm_data, members, conv_id):
        return None
    tfile = _resolve_transcript_file(tpath)
    return (tfile, members) if tfile else None


def evaluate_stop_payload(payload: Dict[str, Any]) -> Dict[str, str]:
    """Evaluate Stop hook payload and return continue or allow decision."""
    if not isinstance(payload, dict) or not _check_stop_preconditions(payload):
        return _allow()
    tpath = str(payload.get("transcriptPath") or payload.get("transcript_path") or "").strip()
    conv_id = str(payload.get("conversationId") or payload.get("conversation_id") or "").strip() or extract_conv_id(tpath) or ""
    swarm_dir = _find_swarm_dir(tpath, conv_id)
    if not swarm_dir:
        tfile = _resolve_transcript_file(tpath)
        return _evaluate_non_swarm(tfile, conv_id) if tfile else _allow()
    ctx = _load_coordinator_from_dir(swarm_dir, tpath, conv_id)
    return _evaluate_coordinator(*ctx, conv_id=conv_id) if ctx is not None else _allow()


def main() -> None:
    """Read Stop hook JSON from stdin, evaluate coordinator state, emit decision JSON."""
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        result = evaluate_stop_payload(payload) if isinstance(payload, dict) else _allow()
    except Exception:
        result = _allow()
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    sys.exit(0)


if __name__ == "__main__":
    main()
