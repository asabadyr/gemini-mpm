# {{PROJECT_NAME}} — Workspace Guide & Project Adapter

{{ONE_SENTENCE_PROJECT_PURPOSE}}

> **Rule Profile (`Lite` Adapter + `agy-mpm-core v2.12.2`)**: Universal MPM guardrails (`00..04`, `20..28`), `/kit-bootstrap`, `/kit-architecture`, `/kit-handoff`, `/kit-wiki-sync`, `/kit-orchestration`, `/kit-roles`, and read-only verifiers (`code-critic`, `incident-verifier`, `security-auditor`) load automatically from global plugin `agy-mpm-core`. Persistent project facts live in [`.agents/knowledge/memories.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/memories.md).
> **External Public Surfaces (`Post-APPROVE Sync`)**: `external_surfaces: {{EXTERNAL_SURFACES}}` <!-- e.g. `api: openapi.yaml | user_docs: docs/cli-help.md` OR `none` -->

---

## 1. Project-Critical Red Lines (`🔴`)
- **Git & Subagent Topology**: {{GIT_AND_ORCHESTRATION_NOTE}} — stage explicit task paths only (`git status -s` before/after commits), ignore `.agents/handoffs/` and `.agents/teamwork/`, and follow Velocity-Optimized 5-Role Matrix (`Orchestrator`, `Researcher/Analyst`, `Developer/Tester`, `Reviewers of all kinds`, `Task Setter/Interviewer`) with `S1`/`S2` sensitive-domain frontier High lock (`02` §4), `/kit-orchestration` Track 4–6 playbooks, deterministic 1–3 file routing away from `teamwork` (`Mode 3` / `/swarm`), `/swarm` + `open_board` preference when live UI worker visibility matters, Tool-First `/swarm` `open_board` sequencing (`swarm add/model/post_message` + `swarm_wait` BEFORE launch prose + `open_board`) + `swarm_pane` + `hooks.json` `Stop` guard (`swarm-stop-guard.py`) + `swarm_monitor` (`~15m` dormancy defense-in-depth) + `/swarm` rotation (`>150K` tokens / `~250–300` steps / post-compaction -> `/kit-handoff pause` or `/compact` + `pro High` coordinator), Pre-Execution Complexity Triage (`T0 Simple Q&A` vs `teamwork`/`swarm` Research/Audit & `T0` Circuit-Breaker), Lightweight Production Incident Troubleshooting Flow (`03` §5: bounded `Collector -> Validator/Analyst -> Strong Reviewer`), Zero-Fix-On-Audit (never self-edit after Checker BLOCK/WARN; obey Rework Routing), Milestone Child Visibility & nested `teamwork` leaf `conversation://<id>` links (inspect descendant transcripts on status checks instead of treating `waiting_for_dependents` `Sentinel` silence as a hang), single persistent mpm-live-watch (--checkpoint --follow-children, codes 10..20 incl. sliding ERROR_LOOP 12, hybrid NO_WRITE_TILT 19 --no-write-sec/--deliverable, WRITE_REWRITE_LOOP 20) + pre-sleep manage_task(list) check + JUSTIFICATION_CHECK drift protocol + 600s emergency fallback strictly in background orchestrators (0 timers on root Main Agent; note Antigravity default Queue Mode queues follow-ups while child runs—use Send Now Alt+M, Send Immediately in Settings, /btw, or Split View Cmd+D), subagent background task drain, proactive per-wave & `>=10–15` threshold subagent reaping (keeping active `running` / `WARM_FIX` makers & never killing active `teamwork` `Sentinel` while grandchildren run), strict zero-repo-write boundary for code-critic, safe <=60% CPU/RAM bounded parallelism (ban `pytest -n auto`, `1/K` swarm split, `OMP`/`OPENBLAS`/`MKL`/`NUMEXPR_NUM_THREADS=1` in `v2.10.1`), and pre-wave safety snapshot.
- **Target Test Environment**: Always execute tests via `{{CANONICAL_TEST_CMD}}` (never treat `0 collected` or skipped target suites as green).
- **{{PROJECT_RED_LINE_3_TITLE}}**: {{PROJECT_RED_LINE_3_BODY}}

---

## 2. Canonical Single-Path Commands

| Operation | Command |
|---|---|
| **Install / Sync** | `{{INSTALL_CMD}}` |
| **Lint & Format Check** | `{{LINT_CMD}}` |
| **Typecheck** | `{{TYPECHECK_CMD}}` |
| **Test Suite** | `{{CANONICAL_TEST_CMD}}` |
| **Build / Package** | `{{BUILD_CMD}}` |

---

## 3. Repository Layout

| Path | Role |
|---|---|
| `{{DIR_1}}` | {{DIR_1_ROLE}} |
| `{{DIR_2}}` | {{DIR_2_ROLE}} |
| [`.agents/knowledge/memories.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/memories.md) | Typed FIFO-bounded project memory (`<=4 KB`) |

> **Subagent & `teamwork` Boot (`🔴`)**: Pass `knowledge_refs:` (`GEMINI.md`, `memories.md`, relevant doc paths) and `role_preset:` (`/kit-roles` preset path) in every `Prompt` / `DISPATCH.md` / `brief`; workers MUST read them first before broad code scans. Practice `Read-Once` and pass exact `read_anchors` across delegations; following real code references (`imports`, callers/callees, interfaces) and codebase similarity/DRY audits is unrestricted. After core `code-critic APPROVE`, run conditional `Post-APPROVE Public Surface Sync` (`01` §4 `Level A/B` gate -> `public-surface-sync`) before local commit; when `.agents/knowledge/` exists, launch async wiki sync (`run_workflow` `/kit-wiki-sync`, `WaitMsBeforeAsync=0` per `04` §5).
