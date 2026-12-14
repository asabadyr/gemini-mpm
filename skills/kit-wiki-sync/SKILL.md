---
name: kit-wiki-sync
description: "Sync repository documentation and hierarchical knowledge base (.agents/knowledge/, GEMINI.md, 00-INDEX.md, memories.md) after accepted code changes via a 3-agent background workflow (Analyst -> Editor <-> Reviewer), or bootstrap a full verified KB from scratch via --init."
---

# `/kit-wiki-sync` — Post-Task Hierarchical Wiki Sync & Deep KB Init (`--init`)

Synchronize repository architecture documentation, master index (`00-INDEX.md`), bounded memory (`memories.md`), and project adapter (`GEMINI.md` / `AGENTS.md`) after code reviews and completed tasks reach `APPROVE` / `PASS`.

## Execution Trigger & Activation
- **Automated**: Dispatched as a non-blocking background workflow (`WaitMsBeforeAsync=0`) at the end of every accepted and reviewed task whenever `.agents/knowledge/` exists (per rule `04` §5).
- **Manual**: Run anytime via `/kit-wiki-sync` to reconcile documentation against recent code diffs or commit history.
- **Initial Onboarding (`--init`)**: Alias for `/kit-bootstrap --deep-kb`. For existing projects with zero prior AI memory/documentation, follow [`../kit-bootstrap/references/deep-kb-onboarding.md`](../kit-bootstrap/references/deep-kb-onboarding.md) directly: run `/kit-bootstrap --full` (or `--migrate`) first if `.agents/knowledge/` or `GEMINI.md` does not exist, then execute Surveyor -> parallel `Code Researchers` (`UNRESOLVED_AMBIGUITIES`) -> **Phase 2.5 Adaptive Owner Gate** (silent skip `>=90%`; else 1 batched confirmation `<90%`, tagged `[Verified by Owner YYYY-MM-DD]`) -> `KB Editor` -> **Round 1 Fact Critic** + **Round 2 Blind Cold-Start Reader & Comprehension Assessor** -> **Post-APPROVE `BRIEF.md` + `DEEP-DIVE.md`**.

---

## 1. Non-Blocking Workflow Invocation (`run_workflow`)

To avoid blocking the user or parent conversation, dispatch `run_workflow` with `WaitMsBeforeAsync=0`.

> [!IMPORTANT]
> `run_workflow` requires an absolute file path in `ScriptPath`. Resolve the path dynamically:
> `${AGY_PLUGINS_DIR:-$HOME/.gemini/config/plugins}/agy-mpm-core/scripts/wiki_sync_workflow.py`
> (Pass the resolved absolute path, e.g. expanded `${HOME}`, as `run_workflow` expects an absolute path).

### Workflow Arguments Schema (`Args`)

```json
{
  "workspace": "<absolute-workspace-path>",
  "task_summary": "<concise 1-2 sentence description of completed task>",
  "changed_files": ["<relative/or/absolute/path1>", "<path2>"],
  "review_lessons": "<verbatim review notes, critic findings, or postmortem insights>",
  "language": "en",
  "max_rework_rounds": 3
}
```

- `workspace` (*string*, required): Target workspace root containing `.agents/knowledge/`.
- `task_summary` (*string*, required): High-level summary of what was implemented or resolved.
- `changed_files` (*array of strings*, required): List of files created, modified, or deleted during the task.
- `review_lessons` (*string*, optional): Relevant takeaways from `code-critic` or verification to record in `memories.md` or postmortems.
- `language` (*string*, optional, default `"en"`): Active documentation language (`"en"` or `"ru"`).
- `max_rework_rounds` (*integer*, optional, default `3`): Maximum editor-reviewer rework iterations before stopping.

---

## 2. The 3-Agent Isolated Architecture

The background workflow orchestrates three context-isolated subagents to eliminate confirmation bias and prevent documentation drift:

```mermaid
flowchart TD
    A["Wiki Analyst (pro, high)"] -->|edit_plan or needs_update: false| B["Wiki Editor (flash, med -> pro)"]
    B -->|applied doc diffs| C["Wiki Reviewer (pro, high)"]
    C -->|BLOCK + findings| B
    C -->|APPROVE| D["Workflow Complete (Notification)"]
```

1. **Wiki Analyst (`pro`, high effort)**:
   - Scans `changed_files`, live git diff, `00-INDEX.md`, and affected documentation files.
   - Determines whether documentation updates are needed. If purely internal cosmetic refactoring with zero architectural or contract impact, emits `{"needs_update": false}` and exits immediately.
   - If updates are required, produces an exact `edit_plan` specifying target documentation paths, sections, and concise bullet points to add or update.

2. **Wiki Editor (`flash`, medium effort; auto-promotes to `pro`, high effort on retry)**:
   - Reads target files (`.agents/knowledge/*`, `GEMINI.md`, `00-INDEX.md`, `memories.md`).
   - Applies the approved `edit_plan` using native file editing tools.
   - Enforces `04-memory-knowledge-adr.md` invariants:
     - ISO timestamps (`[YYYY-MM-DD]`).
     - FIFO bounded caps for `memories.md` (`<=4 KB`, `CRITICAL` 20 no-evict; `Environment` 15, `Decisions` 20, `Patterns` 20, `Gotchas` 15).
     - Updates `Last Consolidated / Verified` headers in `00-INDEX.md`.

3. **Wiki Reviewer (`pro`, high effort, adversarial context-isolation)**:
   - Audits applied documentation diffs against live code artifacts and rule `04` standards.
   - Verifies zero factual hallucinations, correct section placement, and strict adherence to byte caps.
   - Emits `VERDICT: APPROVE` or `VERDICT: BLOCK` with structured `findings`.
   - On `BLOCK`, restarts `Wiki Editor` (promoted to `pro` + high effort) with exact `findings` for up to `max_rework_rounds` (default: 3).

---

## 3. Mandatory Safety & Anti-Loop Guardrails (`🔴`)

1. **Doc-Only Boundary (`🔴`)**:
   - The workflow and its subagents MUST ONLY modify markdown documentation (`.agents/knowledge/**`, `GEMINI.md`, `AGENTS.md`, `docs/**`).
   - **NEVER** edit application source code, unit/integration tests, or deployment configs.
   - **NEVER** run `git commit`, `git push`, `git checkout`, `git reset`, or `rm`.
2. **Anti-Loop Wakeup Guard (`🔴`)**:
   - When the workflow completes in the background, Antigravity sends a completion notification message to the parent conversation.
   - The parent agent MUST acknowledge completion in 1 natural-prose sentence.
   - **NEVER re-trigger `kit-wiki-sync` or `wiki_sync_workflow.py` upon receiving a wiki sync completion notification!**
