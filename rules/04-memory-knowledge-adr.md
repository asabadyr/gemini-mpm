---
trigger: model_decision
description: "Activate when user states persistent rules ('remember', 'always', 'never', 'going forward'), after postmortems, when writing architecture docs or ADRs, updating .agents/knowledge/, or after completing any code-reviewed / teamwork / swarm task to trigger post-task hierarchical wiki sync."
---

# Memory, Knowledge Authority & ADR Discipline (`04`)

## 1. Implicit Memory Triggers & `/learn` Bridge (`🟡`)
- **Auto-Capture Triggers**: When the user states a persistent preference/constraint (`"remember"`, `"from now on"`, `"going forward"`, `"always"`, `"never"`), corrects an agent mistake, or resolves a non-obvious operational trap:
  1. Immediately record a 1-line dated fact in `.agents/knowledge/memories.md` (if `.agents/knowledge/` exists in the workspace).
  2. When the lesson should persist as a reusable cross-session rule or workflow skill, recommend Antigravity's native `/learn` slash command.

## 2. Typed 5-Section `memories.md` Schema (`FIFO` Bounded `<=4 KB`)
Format every entry as a single line: `- [YYYY-MM-DD] <concise, actionable fact>` (no multi-paragraph prose).

| Section | Max Entries | Eviction Policy When Full | What Belongs Here |
|---|---|---|---|
| `## CRITICAL` | `20` | **NEVER auto-evict** (alert user at 20; move—never duplicate—when promoting from below) | Red-line safety invariants, destructive-op traps, hard constraints |
| `## Environment` | `15` | **FIFO (oldest-first)**: delete top-most oldest entry, append newest at bottom | Runtime quirks, non-git umbrella topology, toolchain/cluster paths |
| `## Decisions` | `20` | **FIFO (oldest-first)** | Architectural choices recording *why* option X beat Y |
| `## Patterns` | `20` | **FIFO (oldest-first)** | Canonical repo idioms, naming/testing conventions |
| `## Gotchas` | `15` | **FIFO (oldest-first)** | Non-obvious API/DB/deploy traps & past bug root causes |

- **Size Cap**: Keep `memories.md` **`<=4 KB` (`4,096` bytes)**. Multi-paragraph incident timelines belong in `.agents/knowledge/postmortems.md` (or `.agents/knowledge/active-state/*postmortems*.md`), cross-referenced in `00-INDEX.md`.

## 3. Chronological Authority Matrix (`00-INDEX.md`)
- Maintain `> **Last Consolidated / Verified:** YYYY-MM-DD` headers on `.agents/knowledge/` documents.
- **Conflict Resolution**: When older architecture prose conflicts with newer dated postmortems, `00-INDEX.md` authority rows, or live code/commits, **the newer verified timestamp + live code win**. Update stale entries rather than leaving contradictory notes.

## 4. 3-Gate Nygard ADRs & `WHAT`/`WHY` Docstrings
- **3-Gate ADR Filter (`docs/adr/NNNN-kebab-title.md`)**: Create an ADR (`Status: Proposed | Accepted | Superseded by NNNN`, Context, Decision, Consequences) **only** when **all 3 gates** hold:
  1. Architecturally significant (cross-module, data model, protocol, or security boundary),
  2. Costly to reverse once deployed,
  3. Rationale & rejected alternatives are non-obvious from reading code alone.
- **`WHAT` / `WHY` Docstrings (Never `HOW`)**: Public module/function docstrings state **WHAT** (observable contract, units, error conditions) and **WHY** (business/operational constraint), leaving **HOW** to clean code and inline comments on tricky invariants.
- **Spec-Link Precision Warning**: Zero-shot LLM `SPEC-*` trace links average `~0.52` precision—verify every linked requirement ID semantically before committing.

## 5. Post-Task Hierarchical Wiki Sync (3-Agent Background Flow) (`🔴`)
- **Mandatory Non-Blocking Trigger**: After any code-reviewed task reaches `APPROVE` / `PASS` in workspaces containing `.agents/knowledge/`, launch post-task wiki sync via non-blocking `run_workflow(ScriptPath="<mpm-scripts>/wiki_sync_workflow.py", WaitMsBeforeAsync=0, Args={...})` (where `<mpm-scripts> = ${AGY_PLUGINS_DIR:-$HOME/.gemini/config/plugins}/agy-mpm-core/scripts`, passing resolved absolute path).
- **3-Agent Isolated Pipeline**:
  1. **Wiki Analyst (`pro`, high effort)**: Inspects task summary, git diff, and authority index (`00-INDEX.md`) to produce a concrete `edit_plan` (or `{needs_update: false}` for cosmetic/no-op code refactors).
  2. **Wiki Editor (`flash`, medium effort; promotes to `pro` on retry)**: Applies the `edit_plan` to `.agents/knowledge/`, `GEMINI.md`, `00-INDEX.md`, and `memories.md` adhering strictly to Section 2 FIFO caps and Section 3 timestamps.
  3. **Wiki Reviewer (`pro`, high effort, adversarial context-isolation)**: Audits edits against codebase truth and rule `04` standards. On `BLOCK`, returns structured `findings` to the Wiki Editor for up to 3 rework rounds.
- **Doc-Only Boundary (`🔴`)**: Wiki sync agents MUST NEVER modify application source code, tests, or deployment configs, and MUST NEVER execute `git commit`, `push`, `checkout`, `reset`, or `rm`.
- **Anti-Loop Wakeup Guard (`🔴`)**: When `run_workflow` finishes and wakes the conversation, acknowledge in 1 natural-prose sentence. **NEVER re-trigger `kit-wiki-sync` or `wiki_sync_workflow.py` upon receiving its own completion notification.**

## 6. Deep KB Onboarding, Owner Gate & Deliverables (`--deep-kb` / `--init`)
- For large existing repos lacking prior AI docs/memory, run `/kit-bootstrap --deep-kb` (alias `/kit-wiki-sync --init`) via `skills/kit-bootstrap/references/deep-kb-onboarding.md` (scaffold `--full`/`--migrate` first if `.agents/knowledge/` or `GEMINI.md` is missing):
  1. **Survey, Wave 1 & Adaptive Owner Gate (`Phase 2.5`)**: `Index Surveyor` partitions into `3–8` disjoint slices (`kb_map.json`); parallel `Code Researchers` (`Read-Once`, `<=60%` CPU/RAM, `S1` `pro High` lock) cite `file:line-range` facts and log unresolvable items under `## UNRESOLVED_AMBIGUITIES` (`DEAD_VS_LIVE`, `UNDOCUMENTED_WHY`, `EXTERNAL_CONTRACT`, `OWNERSHIP_BOUNDARY`) without mid-scan interruption. Before `KB Editor` runs, **Phase 2.5** skips silently (`0` questions) at `>=90%` confidence, or runs **1 batched confirmation (`2–5` items)** when `<90%`, tagging confirmed truths `[Verified by Owner YYYY-MM-DD]`. `KB Editor` then synthesizes `<24,000 B` docs + `<=4,096 B` FIFO `memories.md` + `00-INDEX.md`.
  2. **Two-Round Gate (`🔴`, `Zero-Fix-On-Audit`)**: **Round 1 (`Fact Critic` / `code-critic` `pro High`)** verifies citations vs live code + caps, respecting `[Verified by Owner YYYY-MM-DD]` for non-code/business context unless contradicting executable code (`APPROVE` before Round 2). **Round 2** pairs **blindfolded `Cold-Start Reader`** (`flash Medium`, forbidden from source/tests/infra/`scratch/`, 5 prompts + `COMPREHENSION_GAPS`) with **`Comprehension Assessor`** (`code-critic` `pro High`). Any `UNDERSTANDING_GAP` (`BLOCK`) -> reap Reader, optionally run **<=1 concise owner follow-up** for missing external/business context, `KB Editor` (`pro High`) clarifies -> Round 1 delta -> **brand-new uncached `Cold-Start Reader`** until both rounds `APPROVE`.
  3. **Post-APPROVE Deliverables (`Phase 5`)**: Only after Round 1 + Round 2 `APPROVE`, `KB Editor` generates **`BRIEF.md`** and **`DEEP-DIVE.md`** inside `.agents/knowledge/` (`> **Generated from verified KB:** YYYY-MM-DD`, `<24,000 B`, `0` secrets, indexed in `00-INDEX.md`), leading final handoff with `BRIEF.md` + `DEEP-DIVE.md` + `00-INDEX.md`.
