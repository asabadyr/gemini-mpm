#!/usr/bin/env python3
"""Unit tests for deterministic Visible Self-Check Stop-hook enforcement (stdlib-only)."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS_DIR = os.path.join(REPO_DIR, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import stop_guard_checks  # noqa: E402


def _load_stop_guard():
    path = os.path.join(SCRIPTS_DIR, "swarm-stop-guard.py")
    spec = importlib.util.spec_from_file_location("swarm_stop_guard_mod", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


STOP_GUARD = _load_stop_guard()

_SYS_PREAMBLE = (
    "The following is a <SYSTEM_MESSAGE> not actually sent by the user. "
    "It is provided by the system as important information to pay attention to.\n\n"
    "<SYSTEM_MESSAGE>\n"
)


class TestVisibleSelfCheckGuard(unittest.TestCase):
    """Test suite for check_unresolved_self_check and Stop-hook integration."""

    def _write_transcript(self, base_dir: str, conv_id: str, entries: list) -> str:
        logs_dir = os.path.join(base_dir, ".gemini", "antigravity", "brain", conv_id, ".system_generated", "logs")
        os.makedirs(logs_dir, exist_ok=True)
        tpath = os.path.join(logs_dir, "transcript.jsonl")
        with open(tpath, "w", encoding="utf-8") as f:
            for entry in entries:
                f.write(json.dumps(entry) + "\n")
        return tpath

    def _setup_swarm(self, base_dir: str, conv_id: str, entries: list, working: bool = False) -> str:
        swarm_dir = os.path.join(base_dir, ".gemini", "antigravity", "brain", conv_id, ".system_generated", "swarm")
        os.makedirs(swarm_dir, exist_ok=True)
        with open(os.path.join(swarm_dir, "swarm.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "swarm_id": conv_id}, f)
        members = {
            "coordinator": {
                "conversation_id": conv_id,
                "role": "coordinator",
                "phase": "RUNNING",
                "desired_state": "RUNNING",
                "wake_mode": "mentions",
                "killed": False,
            }
        }
        if working:
            members["analyst"] = {
                "conversation_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                "role": "worker",
                "phase": "RUNNING",
                "desired_state": "RUNNING",
                "wake_mode": "working",
                "killed": False,
            }
        with open(os.path.join(swarm_dir, "members.json"), "w", encoding="utf-8") as f:
            json.dump({"title": "Self-Check Swarm", "members": members}, f)
        return self._write_transcript(base_dir, conv_id, entries)

    @staticmethod
    def _payload(conv_id: str, tpath: str) -> dict:
        return {
            "hookEventName": "Stop",
            "conversationId": conv_id,
            "transcriptPath": tpath,
            "terminationReason": "NO_TOOL_CALL",
            "fullyIdle": True,
            "continuationActive": False,
        }

    def _check(self, text: str, tools=None):
        return stop_guard_checks.check_unresolved_self_check(
            text, set(tools or ()), STOP_GUARD._strip_for_intent
        )

    def test_missing_section_and_empty_text_allow(self):
        self.assertIsNone(self._check(""))
        self.assertIsNone(self._check("   \n\t  "))
        self.assertIsNone(self._check("Analysis complete. ACTION_REQUIRED mentioned outside section."))

    def test_clean_pass_na_and_lowercase_blocked_prose_allow(self):
        cases = (
            "### Visible Self-Check\n| # | Check | Status |\n|---|---|---|\n| 1 | Units | PASS — ms verified |\n| 4 | Cohort | N/A — single host |",
            "### Visible Self-Check\n| 1 | Units | PASS — caught blocked write |\n| 2 | API | N/A — not blocked on external API |",
            "### Visible Self-Check\n- 1. Units: PASS — regex `ACTION_REQUIRED` checks tokens.",
            "### Visible Self-Check\n| 1 | Units | PASS — checks for `ACTION_REQUIRED` tokens |",
            "### Visible Self-Check\n| 1 | Check regex `ACTION_REQUIRED` | PASS |",
            "### Visible Self-Check\n| 1 | Units | PASS — `BLOCKED` is unused here |",
            "### Visible Self-Check\n- Summary: 0 ACTION_REQUIRED, 0 BLOCKED.",
            "### Visible Self-Check\n- Summary: no ACTION_REQUIRED, no BLOCKED.",
            "### Visible Self-Check\n- ACTION_REQUIRED: 0\n- BLOCKED: none",
            "### Visible Self-Check\n- ACTION_REQUIRED (0)\n- нет ACTION_REQUIRED\n- без BLOCKED",
            "### Visible Self-Check\n- 0 blocked, no blocked items remaining.",
            "### Visible Self-Check\n- ACTION_REQUIRED: 0 items",
            "### Visible Self-Check\n- Note: `ACTION_REQUIRED` is documented here.",
            "### Visible Self-Check\n- 1. Units: PASS — `MY_ACTION_REQUIRED_FLAG` unchanged.",
            "### Visible Self-Check\n- **PASS:** `ACTION_REQUIRED` is not triggered.",
            "### Visible Self-Check\n- **Note:** `ACTION_REQUIRED` is documented here.",
        )
        for text in cases:
            with self.subTest(text=text):
                self.assertIsNone(self._check(text))

    def test_open_action_required_and_blocked_trigger_continue(self):
        cases = (
            "### Visible Self-Check\n| 1 | Units | ACTION_REQUIRED — verify ms vs s |",
            "## Visible Self-Check\n| 1 | Units | **ACTION_REQUIRED** |",
            "**Visible Self-Check**\n- **1.** action_required: confirm GiB vs GB",
            "**Visible Self-Check** (Cycle 1)\n- **1.** BLOCKED: missing credentials",
            "### Visible Self-Check\n- **1.** status: blocked (awaiting DB access)",
            "### Visible Self-Check\n- **1.** статус: blocked (нет доступа)",
            "### Visible Self-Check\n| 1 | Units | `ACTION_REQUIRED` |",
            "### Visible Self-Check\n| 1 | Units | **`BLOCKED`** — timeout |",
            "### Visible Self-Check\n- **1. Units:** `ACTION_REQUIRED` — verify ms vs s",
            "### Visible Self-Check\n- **1.** `ACTION_REQUIRED`: verify ms vs s",
            "### Visible Self-Check\n| 1 | Units | Status: `blocked` |",
            "### Visible Self-Check\n| 1 | Units | `status: blocked` |",
            "### Visible Self-Check\n| 1 | Units | 0 | ACTION_REQUIRED |",
            "### Visible Self-Check\n- 1. Units: ACTION_REQUIRED — no control cohort",
            "### Visible Self-Check\n- 1. Units: ACTION_REQUIRED: verify 0 rows vs empty",
            "### Visible Self-Check — Cycle 1\n- 1. Units: ACTION_REQUIRED\n- Summary: 0 BLOCKED",
            "### 6-Point Visible Self-Check\n| 1 | Units | ACTION_REQUIRED: 0 rows reconciled |",
            "### Visible Self-Check\n- 1. Not verified: ACTION_REQUIRED",
            "**Visible Self-Check**\n**1. Units:**\nACTION_REQUIRED — verify ms vs s",
            "**Visible Self-Check**\n**Item 1 — Units**\nBLOCKED — missing credentials",
            "### Visible Self-Check\n- **1. Note on units:** `ACTION_REQUIRED` — verify ms vs s",
            "### Visible Self-Check\n- **1. Check fixed cost:** `ACTION_REQUIRED` — check USD",
            "### Visible Self-Check\n- **1. Pass-through latency:** `ACTION_REQUIRED` — check ms",
            "### Visible Self-Check\n- **1. Resolved incidents:** `BLOCKED` — missing DB",
            "### Visible Self-Check\n- **1. Dimensional & Unit Consistency Check (ms vs s):** `ACTION_REQUIRED` — verify",
            "### Visible Self-Check\n- **1. Консистентность размерностей и единиц измерения:** `ACTION_REQUIRED` — проверить",
        )
        for text in cases:
            with self.subTest(text=text):
                reason = self._check(text)
                self.assertIsInstance(reason, str)
                self.assertIn("Visible Self-Check", reason)

    def test_fenced_code_blocks_and_section_boundaries(self):
        fenced_heading = (
            "Example template:\n```markdown\n### Visible Self-Check\n"
            "| 1 | Units | ACTION_REQUIRED |\n```\nDone."
        )
        self.assertIsNone(self._check(fenced_heading))

        tilde_heading = (
            "~~~md\n### Visible Self-Check\n- 1. BLOCKED: demo\n~~~\nDone."
        )
        self.assertIsNone(self._check(tilde_heading))

        fenced_body_only = (
            "### Visible Self-Check\n```md\n| 1 | Units | ACTION_REQUIRED |\n```\n| 1 | Units | PASS |"
        )
        self.assertIsNone(self._check(fenced_body_only))

        heading_in_inline = "Use `### Visible Self-Check` with ACTION_REQUIRED when uncertain."
        self.assertIsNone(self._check(heading_in_inline))

        next_heading_bounds = (
            "### Visible Self-Check\n| 1 | Units | PASS |\n\n"
            "### Follow-up Notes\n- ACTION_REQUIRED in next sprint."
        )
        self.assertIsNone(self._check(next_heading_bounds))

        nested_sub_heading_still_checked = (
            "## Visible Self-Check\n#### Details\n- 1. Units: ACTION_REQUIRED"
        )
        self.assertIsNotNone(self._check(nested_sub_heading_still_checked))

        later_open_section_overrides_earlier_disposition = (
            "### Visible Self-Check\n| 1 | Units | ACTION_REQUIRED |\n\n"
            "### Self-Check Disposition\n| 1 | FIXED | Done |\n\n"
            "### Visible Self-Check\n| 2 | Cohort | BLOCKED — missing baseline |"
        )
        self.assertIsNotNone(self._check(later_open_section_overrides_earlier_disposition))

    def test_handling_tools_exempt(self):
        open_text = "### Visible Self-Check\n| 1 | Units | ACTION_REQUIRED — verify ms vs s |"
        for tool in ("send_message", "post_message", "invoke_subagent", "swarm", "ask_question", "run_workflow"):
            with self.subTest(tool=tool):
                self.assertIsNone(self._check(open_text, tools={tool}))
        # Non-handling read/wait/shell tools must still trigger continue
        for tool in ("read_file", "grep_search", "swarm_wait", "run_command"):
            with self.subTest(non_handling=tool):
                self.assertIsNotNone(self._check(open_text, tools={tool}))

    def test_disposition_sections_en_and_ru(self):
        open_prefix = "### Visible Self-Check\n| 1 | Units | ACTION_REQUIRED — ms vs s |\n\n"
        closed_cases = (
            open_prefix + "### Self-Check Disposition\n| 1 | FIXED | Converted ms to s. |",
            open_prefix + "### Self-Check Disposition\n| 1 | DISMISSED | Single-node benchmark. |",
            open_prefix + "### Self-Check Disposition\n| 1 | RESOLVED | Verified 0 NEED_WORK remaining. |",
            open_prefix + "### Ответ по Visible Self-Check\n- 1. Исправлено: пересчитал в мс.",
            open_prefix + "### Разбор Visible Self-Check\n- 1. Отклонено: ложное срабатывание.",
            open_prefix + "**Self-Check Disposition**\n- 1. FIXED — done.",
            "### Visible Self-Check\n| 1 | Units | `ACTION_REQUIRED` |\n\n### Self-Check Disposition\n| 1 | `FIXED` | Converted ms to s. |",
            open_prefix + "### Self-Check Disposition\n| 1 | `DISMISSED` | Single-node. |",
            open_prefix + "### Self-Check Disposition\n- 1. `RESOLVED` — verified.",
            open_prefix + "### Self-Check Disposition\n| 1 | FIXED | Replaced `ACTION_REQUIRED` with PASS |",
            "## Visible Self-Check\n| 1 | Units | ACTION_REQUIRED |\n\n### Self-Check Disposition\n| 1 | FIXED | Done |",
            "### Visible Self-Check\n| 1 | Units | ACTION_REQUIRED |\n\n**Self-Check Disposition**\n**1. Units:**\nFIXED — verified",
            open_prefix + "### Self-Check Disposition\n| 1 | FIXED | Проблема закрыта (раньше было открыто). |",
        )
        for text in closed_cases:
            with self.subTest(closed=text):
                self.assertIsNone(self._check(text))

        still_open_cases = (
            open_prefix + "### Self-Check Disposition\n| 1 | NEED_WORK | Missing control cohort. |",
            open_prefix + "### Self-Check Disposition\n| 1 | FIXED | OK |\n| 2 | ACTION_REQUIRED | Open |",
            open_prefix + "### Ответ по Visible Self-Check\n- 1. BLOCKED — нет доступа к логам.",
            open_prefix + "### Self-Check Disposition\n- Pending.",
            open_prefix + "### Self-Check Disposition\n| 1 | `NEED_WORK` | Still open. |",
            open_prefix + "### Self-Check Disposition\n- 1. still open — missing logs",
            open_prefix + "### Ответ по Visible Self-Check\n| 1 | открыто | Ждём логов |",
            open_prefix + "### Self-Check Disposition\n- 1. Status: open — waiting on DB",
        )
        for text in still_open_cases:
            with self.subTest(open=text):
                self.assertIsNotNone(self._check(text))

    def test_circuit_breaker_escalation_requires_question_mark(self):
        open_prefix = "### Visible Self-Check\n| 1 | Units | ACTION_REQUIRED — ms vs s |\n\n"
        allow_cases = (
            open_prefix + "3/3 circuit breaker tripped; escalating to operator. Override or collect more logs?",
            open_prefix + "Сработал предохранитель 3/3 — передаю решение пользователю. Остановиться или изменить фильтр?",
            open_prefix + "Hit 3/3 retries — pause here or override?",
            open_prefix + "No resolution after 3/3 cycles — escalating to operator. Override or continue?",
            open_prefix + "Not resolved after 3/3 cycles — escalating to operator. Override or continue?",
            open_prefix + "Haven't resolved this at 3/3 circuit breaker — override?",
            open_prefix + "Не удалось устранить за 3/3 попытки, эскалирую оператору. Выберите вариант?",
        )
        for text in allow_cases:
            with self.subTest(allow=text):
                self.assertIsNone(self._check(text))

        continue_cases = (
            open_prefix + "Reached 3/3 circuit breaker; escalating to operator.",
            open_prefix + "Предохранитель 3/3 сработал, эскалация оператору.",
            open_prefix + "3/3 checks passed. Should I deploy?",
            open_prefix + "Check https://example.com/?a=1 — 3/3 circuit breaker escalating to operator.",
            open_prefix + "```md\n3/3 circuit breaker escalating to operator?\n```",
            open_prefix + "`3/3 circuit breaker escalating?`",
            open_prefix + "We have not hit the 3/3 circuit breaker yet — operator review later. Thoughts?",
            open_prefix + "Не достигли предохранителя 3/3 — спросить оператора позже?",
        )
        for text in continue_cases:
            with self.subTest(cont=text):
                self.assertIsNotNone(self._check(text))

    def test_non_swarm_and_retry_cap_and_anchor_reset(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            state_dir = os.path.join(tmp_dir, "state")
            cid = "12121212-1212-4212-8212-121212121212"
            open_reply = "### Visible Self-Check\n| 1 | Units | ACTION_REQUIRED — verify ms vs s |"
            entries = [
                {"type": "USER_INPUT", "step_index": 1, "created_at": "2026-12-25T10:00:00Z", "content": "Analyze"},
                {"type": "PLANNER_RESPONSE", "step_index": 2, "tool_calls": [], "content": open_reply},
            ]
            tpath = self._write_transcript(tmp_dir, cid, entries)
            with mock.patch.dict(os.environ, {"AGY_MPM_STOP_GUARD_STATE_DIR": state_dir}):
                r1 = STOP_GUARD.evaluate_stop_payload(self._payload(cid, tpath))
                self.assertEqual(r1.get("decision"), "continue")
                self.assertIn("Visible Self-Check", r1.get("reason", ""))

                entries.extend([
                    {"type": "SYSTEM_MESSAGE", "step_index": 3, "content": _SYS_PREAMBLE + "Stop hook blocked termination: " + r1["reason"]},
                    {"type": "PLANNER_RESPONSE", "step_index": 4, "tool_calls": [], "content": open_reply},
                ])
                self._write_transcript(tmp_dir, cid, entries)
                r2 = STOP_GUARD.evaluate_stop_payload(self._payload(cid, tpath))
                self.assertEqual(r2.get("decision"), "allow")

                # New USER_INPUT resets retry cap
                entries.extend([
                    {"type": "USER_INPUT", "step_index": 5, "created_at": "2026-12-25T10:05:00Z", "content": "Recheck"},
                    {"type": "PLANNER_RESPONSE", "step_index": 6, "tool_calls": [], "content": open_reply},
                ])
                self._write_transcript(tmp_dir, cid, entries)
                r3 = STOP_GUARD.evaluate_stop_payload(self._payload(cid, tpath))
                self.assertEqual(r3.get("decision"), "continue")

    def test_swarm_coordinator_path_and_backward_compat(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            state_dir = os.path.join(tmp_dir, "state")
            cid = "34343434-3434-4434-8434-343434343434"
            open_reply = "### Visible Self-Check\n| 1 | Cohort | BLOCKED — missing control |"
            entries = [
                {"type": "USER_INPUT", "step_index": 10, "created_at": "2026-12-25T11:00:00Z", "content": "Summarize"},
                {"type": "PLANNER_RESPONSE", "step_index": 11, "tool_calls": [], "content": open_reply},
            ]
            tpath = self._setup_swarm(tmp_dir, cid, entries, working=False)
            with mock.patch.dict(os.environ, {"AGY_MPM_STOP_GUARD_STATE_DIR": state_dir}):
                r1 = STOP_GUARD.evaluate_stop_payload(self._payload(cid, tpath))
                self.assertEqual(r1.get("decision"), "continue")
                self.assertIn("Visible Self-Check", r1.get("reason", ""))

                # Continuation capped at max_retries=1
                entries.extend([
                    {"type": "SYSTEM_MESSAGE", "step_index": 12, "content": _SYS_PREAMBLE + "Stop hook blocked termination: " + r1["reason"]},
                    {"type": "PLANNER_RESPONSE", "step_index": 13, "tool_calls": [], "content": open_reply},
                ])
                self._setup_swarm(tmp_dir, cid, entries, working=False)
                r2 = STOP_GUARD.evaluate_stop_payload(self._payload(cid, tpath))
                self.assertEqual(r2.get("decision"), "allow")

                # Handling tool (post_message) allows immediately
                entries_handled = [
                    {"type": "USER_INPUT", "step_index": 20, "created_at": "2026-12-25T11:10:00Z", "content": "Summarize"},
                    {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "post_message", "args": {}}], "content": ""},
                    {"type": "PLANNER_RESPONSE", "step_index": 21, "tool_calls": [], "content": open_reply},
                ]
                tpath_h = self._setup_swarm(tmp_dir, cid, entries_handled, working=False)
                self.assertEqual(STOP_GUARD.evaluate_stop_payload(self._payload(cid, tpath_h)).get("decision"), "allow")

                # Active worker path still triggers when no delegation tool ran
                entries_w = [
                    {"type": "USER_INPUT", "step_index": 30, "created_at": "2026-12-25T11:20:00Z", "content": "Status"},
                    {"type": "PLANNER_RESPONSE", "step_index": 31, "tool_calls": [], "content": open_reply},
                ]
                tpath_w = self._setup_swarm(tmp_dir, cid, entries_w, working=True)
                self.assertEqual(STOP_GUARD.evaluate_stop_payload(self._payload(cid, tpath_w)).get("decision"), "continue")

                # swarm + run_command and swarm + swarm_wait must still enforce unresolved self-check
                for non_closing_tool in ("run_command", "swarm_wait"):
                    entries_nc = [
                        {"type": "USER_INPUT", "step_index": 40 if non_closing_tool == "run_command" else 50, "created_at": "2026-12-25T11:30:00Z", "content": "Check"},
                        {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": non_closing_tool, "args": {}}], "content": ""},
                        {"type": "PLANNER_RESPONSE", "step_index": 41 if non_closing_tool == "run_command" else 51, "tool_calls": [], "content": open_reply},
                    ]
                    tpath_nc = self._setup_swarm(tmp_dir, cid, entries_nc, working=False)
                    with self.subTest(tool=non_closing_tool):
                        self.assertEqual(STOP_GUARD.evaluate_stop_payload(self._payload(cid, tpath_nc)).get("decision"), "continue")

                # Backward-compatible 2-argument call _evaluate_coordinator(tfile, members)
                from pathlib import Path
                res_2arg = STOP_GUARD._evaluate_coordinator(Path(tpath_w), [])
                self.assertEqual(res_2arg.get("decision"), "continue")


if __name__ == "__main__":
    unittest.main()
