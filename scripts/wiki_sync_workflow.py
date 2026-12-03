#!/usr/bin/env python3
"""Self-contained background wiki synchronization workflow for Antigravity run_workflow.

Orchestrates a 3-agent pipeline (Analyst -> Editor -> Reviewer) to keep .agents/knowledge/
hierarchical wiki, memories.md, GEMINI.md/AGENTS.md, and docs/adr/ aligned with recent changes.
Compatible with Python >= 3.8 and stdlib only.
"""

import datetime
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any, Dict, List, Optional, Tuple, Union

# JSON Schemas for structured output validation (no additionalProperties, no oneOf/anyOf)
ANALYST_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "needs_update": {"type": "boolean"},
        "reason": {"type": "string"},
        "targets": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "file": {"type": "string"},
                    "action": {"type": "string"},
                    "section": {"type": "string"},
                    "exact_facts": {"type": "array", "items": {"type": "string"}},
                    "stale_text_to_replace": {"type": "string"},
                },
                "required": ["file", "action", "exact_facts"],
            },
        },
        "memories_update": {
            "type": "object",
            "properties": {
                "should_update": {"type": "boolean"},
                "section": {"type": "string"},
                "entry": {"type": "string"},
            },
            "required": ["should_update"],
        },
        "index_updates": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": [
        "needs_update",
        "reason",
        "targets",
        "memories_update",
        "index_updates",
    ],
}

EDITOR_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "edited_files": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
        "memories_bytes": {"type": "integer"},
    },
    "required": ["edited_files", "summary"],
}

REVIEWER_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string"},
        "summary": {"type": "string"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "severity": {"type": "string"},
                    "file": {"type": "string"},
                    "defect": {"type": "string"},
                    "required_fix": {"type": "string"},
                },
                "required": ["id", "severity", "file", "defect", "required_fix"],
            },
        },
    },
    "required": ["verdict", "summary", "findings"],
}


def resolve_workspace(args_dict: Optional[Dict[str, Any]], workspaces: Optional[Tuple[Any, ...]]) -> Path:
    """Resolve the target workspace root directory from args or WORKSPACES."""
    ws_arg = (args_dict or {}).get("workspace")
    if ws_arg and str(ws_arg).strip():
        return Path(str(ws_arg).strip()).resolve()
    if workspaces and len(workspaces) > 0 and workspaces[0]:
        return Path(str(workspaces[0])).resolve()
    return Path.cwd().resolve()


def discover_knowledge_tree(workspace: Path) -> Dict[str, Any]:
    """Inspect knowledge directory, authority index, memories, adapters, and ADRs."""
    knowledge_dir = workspace / ".agents" / "knowledge"
    has_dir = knowledge_dir.is_dir()
    knowledge_files: List[str] = []
    memories_bytes = 0
    memories_path: Optional[str] = None
    index_path: Optional[str] = None

    if has_dir:
        try:
            for p in sorted(knowledge_dir.rglob("*.md")):
                if p.is_file():
                    rel = str(p.relative_to(workspace))
                    knowledge_files.append(rel)
                    if p.name == "memories.md":
                        memories_path = str(p)
                        try:
                            memories_bytes = p.stat().st_size
                        except OSError:
                            memories_bytes = 0
                    elif p.name == "00-INDEX.md":
                        index_path = str(p)
        except OSError:
            pass

    gemini_path = workspace / "GEMINI.md"
    agents_path = workspace / "AGENTS.md"
    adr_dir = workspace / "docs" / "adr"
    adr_files: List[str] = []
    if adr_dir.is_dir():
        try:
            for p in sorted(adr_dir.glob("*.md")):
                if p.is_file():
                    adr_files.append(str(p.relative_to(workspace)))
        except OSError:
            pass

    return {
        "has_knowledge_dir": has_dir,
        "knowledge_dir": str(knowledge_dir) if has_dir else None,
        "knowledge_files": knowledge_files[:100],
        "total_knowledge_files": len(knowledge_files),
        "has_gemini": gemini_path.is_file(),
        "has_agents": agents_path.is_file(),
        "has_adr": adr_dir.is_dir(),
        "adr_files": adr_files[:50],
        "memories_path": memories_path,
        "memories_bytes": memories_bytes,
        "index_path": index_path,
    }


def collect_git_context(workspace: Path) -> str:
    """Collect git status and diff statistics if within a git repository (5s non-fatal timeout)."""
    git_dir = workspace / ".git"
    if not git_dir.exists():
        return ""
    try:
        status_proc = subprocess.run(
            ["git", "-C", str(workspace), "status", "-s"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        diff_proc = subprocess.run(
            ["git", "-C", str(workspace), "diff", "--stat"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        parts = []
        if status_proc.returncode == 0 and status_proc.stdout.strip():
            parts.append(f"git status -s:\n{status_proc.stdout.strip()}")
        if diff_proc.returncode == 0 and diff_proc.stdout.strip():
            parts.append(f"git diff --stat:\n{diff_proc.stdout.strip()}")
        return "\n\n".join(parts)
    except Exception:
        return ""


async def run_wiki_sync(
    args_dict: Optional[Dict[str, Any]] = None,
    workspaces: Optional[Tuple[Any, ...]] = None,
    agent_fn: Any = None,
    phase_fn: Any = None,
    log_fn: Any = None,
) -> Dict[str, Any]:
    """Execute the 3-agent background wiki synchronization workflow."""
    args = args_dict or {}
    ws_tuple = workspaces or ()
    _log = log_fn if callable(log_fn) else (lambda *m: None)
    _phase = phase_fn if callable(phase_fn) else (lambda n: None)

    workspace = resolve_workspace(args, ws_tuple)
    _log(f"Resolved workspace: {workspace}")

    tree = discover_knowledge_tree(workspace)
    if not tree["has_knowledge_dir"] or len(tree["knowledge_files"]) == 0:
        _log("Skipping wiki sync: no .agents/knowledge directory or markdown files found.")
        return {
            "status": "SKIPPED",
            "reason": "no .agents/knowledge directory",
            "rounds": 0,
        }

    if not callable(agent_fn):
        _log("Error: agent primitive not available in workflow environment.")
        return {
            "status": "ERROR",
            "reason": "agent primitive unavailable",
            "rounds": 0,
        }

    task_summary = str(args.get("task_summary", "")).strip()
    changed_files = args.get("changed_files", [])
    review_lessons = args.get("review_lessons", [])
    git_ctx = collect_git_context(workspace)

    # Phase 1: Wiki Analyst
    _phase("Phase 1 — Wiki Analysis")
    _log("Starting Phase 1: Wiki Analyst (model=pro)...")

    analyst_prompt = (
        f"You are the Wiki Analyst in a background documentation synchronization workflow.\n"
        f"Your task is to analyze whether recent task changes warrant updates to the workspace wiki.\n\n"
        f"Workspace: {workspace}\n"
        f"Task Summary: {task_summary or 'No task summary provided'}\n"
        f"Changed Files: {json.dumps(changed_files)}\n"
        f"Review Lessons: {json.dumps(review_lessons)}\n\n"
        f"Existing Knowledge Tree:\n{json.dumps(tree, indent=2)}\n\n"
    )
    if git_ctx:
        analyst_prompt += f"Git Context:\n{git_ctx}\n\n"

    analyst_prompt += (
        "Analysis Rules:\n"
        "1. Check existing wiki files: 00-INDEX.md, memories.md, GEMINI.md/AGENTS.md, and topic docs in .agents/knowledge/.\n"
        "2. If changes are purely trivial (cosmetic, typos, internal refactor with 0 architectural, contract, gotcha, or operational shifts), set needs_update=false.\n"
        "3. If updates are needed, specify:\n"
        "   - targets: exact file path, action ('update' or 'create'), section, exact_facts (bullet facts to add), and stale_text_to_replace (if any).\n"
        "   - memories_update: should_update (bool), section ('CRITICAL', 'Environment', 'Decisions', 'Patterns', 'Gotchas'), and entry formatted as '- [YYYY-MM-DD] <fact>'.\n"
        "   - index_updates: list of updates for 00-INDEX.md (e.g. updating 'Last Consolidated / Verified' date, new document rows).\n"
    )

    analyst_result = await agent_fn(
        prompt=analyst_prompt,
        schema=ANALYST_SCHEMA,
        role="Wiki Analyst",
        model="pro",
    )

    if not isinstance(analyst_result, dict):
        _log("Error: Analyst returned invalid non-dict result.")
        return {"status": "ERROR", "reason": "invalid analyst response", "rounds": 0}

    if not analyst_result.get("needs_update", False):
        reason = analyst_result.get("reason", "no knowledge updates required")
        _log(f"Wiki Analyst concluded NO_OP: {reason}")
        return {
            "status": "NO_OP",
            "reason": reason,
            "rounds": 0,
        }

    edit_plan = {
        "reason": analyst_result.get("reason", ""),
        "targets": analyst_result.get("targets", []),
        "memories_update": analyst_result.get("memories_update", {}),
        "index_updates": analyst_result.get("index_updates", []),
    }

    max_rework = args.get("max_rework_rounds", 3)
    try:
        max_rounds = min(max(int(max_rework), 1), 5)
    except (ValueError, TypeError):
        max_rounds = 3

    all_edited_files: List[str] = []
    previous_findings: List[Dict[str, Any]] = []
    reviewer_summary = ""
    today_str = datetime.date.today().isoformat()

    # Phase 2 & 3: Editor & Reviewer Loop
    for round_num in range(1, max_rounds + 1):
        _phase(f"Phase 2 — Wiki Edit (Round {round_num})")
        editor_model = "flash" if round_num == 1 else "pro"
        _log(f"Running Wiki Editor (Round {round_num}, model={editor_model})...")

        editor_prompt = (
            f"You are the Wiki Editor (Round {round_num}) in a background wiki sync workflow.\n"
            f"Your task is to implement documentation updates according to the Analyst's edit plan.\n\n"
            f"Workspace: {workspace}\n"
            f"Task Summary: {task_summary}\n"
            f"Changed Files: {json.dumps(changed_files)}\n"
            f"Analyst Edit Plan:\n{json.dumps(edit_plan, indent=2)}\n\n"
            f"Strict Knowledge Authoring Rules:\n"
            f"1. memories.md size cap: MUST remain <= 4,096 bytes. Format entries as '- [{today_str}] <concise fact>' in the appropriate section (CRITICAL, Environment, Decisions, Patterns, Gotchas). Follow FIFO eviction when section is full.\n"
            f"2. Never add YAML frontmatter to root GEMINI.md or AGENTS.md.\n"
            f"3. In 00-INDEX.md and updated docs, update '> **Last Consolidated / Verified:** {today_str}'.\n"
            f"4. Preserve existing documentation structure, tone, and comments.\n"
            f"5. Use native file tools only (read_file, write_file, edit_file).\n"
            f"6. FORBIDDEN: Do NOT edit source code or test files outside .agents/knowledge/, GEMINI.md, AGENTS.md, docs/adr/.\n"
            f"7. FORBIDDEN: Do NOT run git commit, git push, or rm.\n"
        )

        if round_num >= 2 and previous_findings:
            editor_prompt += (
                f"\nPREVIOUS REVIEW FINDINGS (Round {round_num - 1} FAILED):\n"
                f"Reviewer Summary: {reviewer_summary}\n"
                f"Unresolved Findings:\n{json.dumps(previous_findings, indent=2)}\n"
                f"MANDATORY: You must address and fix every single finding listed above.\n"
            )

        editor_result = await agent_fn(
            prompt=editor_prompt,
            schema=EDITOR_SCHEMA,
            role=f"Wiki Editor (Round {round_num})" if round_num > 1 else "Wiki Editor",
            model=editor_model,
        )

        if not isinstance(editor_result, dict):
            _log(f"Error: Editor round {round_num} returned non-dict result.")
            editor_result = {"edited_files": [], "summary": "error"}

        round_edited = editor_result.get("edited_files", [])
        for fpath in round_edited:
            if fpath not in all_edited_files:
                all_edited_files.append(fpath)

        # Phase 3: Wiki Reviewer (Context-Isolated from Editor reasoning)
        _phase(f"Phase 3 — Wiki Review (Round {round_num})")
        _log(f"Running Wiki Reviewer (Round {round_num}, model=pro)...")

        reviewer_prompt = (
            f"You are the Wiki Reviewer (Round {round_num}) in a background wiki sync workflow.\n"
            f"You are context-isolated from the Editor's internal reasoning to provide an objective audit.\n\n"
            f"Workspace: {workspace}\n"
            f"Changed Code Files (source of truth for factual accuracy): {json.dumps(changed_files)}\n"
            f"Analyst Edit Plan: {json.dumps(edit_plan, indent=2)}\n"
            f"Files Edited by Editor (paths only): {json.dumps(round_edited)}\n\n"
            f"Audit Acceptance Criteria:\n"
            f"1. Factual accuracy: Verify statements in edited docs match live code on disk.\n"
            f"2. Authority & Links: Check 00-INDEX.md links and 'Last Consolidated / Verified' dates.\n"
            f"3. memories.md integrity: Verify <= 4,096 bytes and strict 5-section FIFO format '- [YYYY-MM-DD] ...'.\n"
            f"4. Adapter clean: Verify 0 YAML frontmatter in GEMINI.md / AGENTS.md.\n"
            f"5. Scope safety: Verify 0 non-documentation file mutations.\n"
            f"6. Plan coverage: Verify 100% coverage of the Analyst edit plan.\n\n"
            f"Verdict Instructions:\n"
            f"- Return verdict='APPROVE' if all criteria pass.\n"
            f"- Return verdict='BLOCK' or 'WARN' with concrete findings (id, severity, file, defect, required_fix) if issues remain.\n"
        )

        reviewer_result = await agent_fn(
            prompt=reviewer_prompt,
            schema=REVIEWER_SCHEMA,
            role=f"Wiki Reviewer (Round {round_num})",
            model="pro",
        )

        if not isinstance(reviewer_result, dict):
            _log(f"Error: Reviewer round {round_num} returned non-dict result.")
            reviewer_result = {"verdict": "BLOCK", "summary": "Invalid reviewer response", "findings": []}

        verdict = str(reviewer_result.get("verdict", "")).strip().upper()
        summary = str(reviewer_result.get("summary", ""))
        findings = reviewer_result.get("findings", [])

        if verdict == "APPROVE":
            _log(f"Wiki Reviewer APPROVED on round {round_num}.")
            return {
                "status": "APPROVED",
                "rounds": round_num,
                "edited_files": all_edited_files,
                "summary": summary,
            }

        _log(f"Wiki Reviewer returned {verdict} on round {round_num} with {len(findings)} finding(s).")
        previous_findings = findings
        reviewer_summary = summary

    _log(f"Wiki sync reached max_rounds ({max_rounds}) without full approval.")
    return {
        "status": "NEEDS_ATTENTION",
        "rounds": max_rounds,
        "edited_files": all_edited_files,
        "unresolved_findings": previous_findings,
        "summary": reviewer_summary,
    }


# Top-level execution under Antigravity run_workflow
_workflow_result = await run_wiki_sync(
    args_dict=globals().get("args", {}),
    workspaces=globals().get("WORKSPACES", ()),
    agent_fn=globals().get("agent"),
    phase_fn=globals().get("phase"),
    log_fn=globals().get("log"),
)
print(json.dumps(_workflow_result, ensure_ascii=False, indent=2))
