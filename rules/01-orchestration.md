---
trigger: always_on
description: "3-mode orchestration, T0 triage & breaker, Promote-on-Review, Zero-Fix-On-Audit, mpm-live-watch & 600s fallback, pre-wave snapshot, Read-Once."
---

# Orchestration & Subagent Protocol (`01`)

## 1. Execution Escalation Ladder
| Scope Tier | Signals | Execution Mode |
|---|---|---|
| **Direct (`T0` Inline)** | Simple Q&A (`00-INDEX`/`memories`), 1 wave `<=3` quick reads (0 scripts/probes), trivial `<20` LOC 1-step edit | **Mode 1 — Inline (Main Agent)** (0 subagents) |
| **Standard Multi-Step** | Multi-file changes (`20–500` LOC), tests; deterministic `1–3` file fixes; Track 2 R&D (`03` §4); Track 3 Incident (`03` §5) | **Mode 3 (`invoke_subagent`)** or **`/swarm`** for `1–3` files; **Mode 2 (`teamwork` / `/swarm`)** for multi-file campaigns |
| **Complex / Ops / Forensics** | `>500` LOC, Track 4 Infra Rollout, Track 5 Schema/Backfill, Track 6 Cross-Repo/Transcript Forensics, ambiguous specs | `/plan` or `/grill-me`; **Mode 2 (`teamwork` / `/swarm`)** + **`/kit-orchestration`** (`tracks-4-5-6.md`) |

## 2. Asymmetric Maker–Checker & Pre-Dispatch Model + Effort Routing (`🔴`)
Every non-trivial research, code, or test task requires **Maker** + context-isolated **Checker** (`code-critic`).
- **Standing Override of `Model='inherit'`**: **NEVER** omit `Model` or default Explorers/Makers to `inherit`/`pro` + `Effort: High`. Default Makers `1–2` tiers below max, reserving `pro` (`inherit`) + `High` for Checker (`code-critic`) and true `T3` / `S1`–`S2` sensitive tasks (`02` §4).

### 2.1. Pre-Dispatch Complexity Rubric
Set `Model` + prompt `Effort:` header explicitly on every `invoke_subagent`:

| Tier | Archetype | `Model` | Header | Scope & Complexity |
|---|---|---|---|---|
| **T0** | **Inline (Main Agent)** | *(none)* | *(inline)* | `<=3` quick reads in 1 wave, simple Q&A, `<20` LOC 1-step edit (0 scripts/probes/tracing) |
| **T1** | **Light (-2 lvls)** | `flash_lite` | `Effort: Low` | Pure non-code docs/copy/metadata `<=3–5` files passing ALL 4 opt-in criteria & 0 `S1` vetoes (`02` §4) |
| **T2a** | **Standard-Low (-1.5 lvls)** | `flash` | `Effort: Low` | Clear spec & pattern, `1–3` files (`20–120` LOC), single module, basic unit tests, 0 `S1` triggers |
| **T2b** | **Standard-Med (-1 lvl)** | `flash` | `Effort: Medium` | `2–6` files (`100–400` LOC), local DRY/interface extraction, `<=200` LOC non-`S1` split, scoped research |
| **T3** | **Deep / Max (Top Tier)** | `pro` *(or `inherit`)* | `Effort: High` | **Mandatory for Checker (`code-critic`)** & **ALL `S1`/`S2` sensitive tasks** (`02` §4), multi-track audits, or `Promote-on-Review` |

- **Downward Tie-Breaker**: Between `T1/T2a` or `T2b/T3` (ONLY when ZERO `S1`/`S2` sensitive triggers apply), start 1 tier lower and rely on `code-critic` (`pro High`) + `Promote-on-Review`.

### 2.2. Review-Driven Dynamic Model Promotion (`Promote-on-Review`)
- **Platform Binding**: `invoke_subagent` binds `Model` at spawn (`send_message` preserves model). Use `send_message` **ONLY** for `WARM_FIX` (localized mechanical slips on same tier); spawn fresh `invoke_subagent` for `+1/+2` tier promotion.
- **4 Mandatory Promotion Triggers**: (1) **2 Stage 3.5 Gate stalls** on same subtask; (2) Critic `BLOCK`/`WARN` with `Rework Routing: PROMOTE_MAKER`; (3) **Warm-rework bounce** failing retry #1; (4) **Mid-flight `S1`/`S2` discovery**.
- **Clean Promotion Handoff (Anti-Anchoring)**: Pass promoted Maker **ONLY** original HSDF contracts, `git status -s` / `git diff`, and verbatim test error or Critic `BLOCK` table — **STRIP** failed lower-tier narratives.

### 2.3. Execution Modes (`Mode 1..3`) & Playbook Routing (`kit-orchestration`)
Standard `invoke_subagent` has 4 coarse tier aliases (`flash_lite | flash | pro | inherit`) without API `effort` (use Mode 2 when exact matrix pinning is configured).
1. **Mode 1 — `T0` Direct Inline**: `<=3` quick reads in 1 wave (0 scripts/probes/tracing) or `<20` LOC 1-step edit (banned for delegated audit rework; see §4).
2. **Mode 2 — Exact Model + Effort (`teamwork` & Native `/swarm`)** *(full runbooks in `/kit-orchestration`)*:
   - **Velocity-Optimized 5-Role Matrix**:
     1. **Orchestrator** (`Sentinel`, `teamwork_orchestrator`, coordinator): **`<fast-workhorse-model> (High)`**
     2. **Researcher & Analyst** (`teamwork_explorer`, forensics): **`<frontier-model> (Medium)`**
     3. **Developer & Tester** (`teamwork_worker`, code/test): **`<fast-workhorse-model> (High)`** (escalates to `<frontier-model> (High)` on `Promote-on-Review`, or upfront on `S1`/`S2` per `02` §4)
     4. **Reviewers of All Kinds** (`code-critic`, `reviewer`, `challenger`, `victory_auditor`): **`<frontier-model> (High)`** (except 4-of-4 `T1` Opt-In `02` §4)
     5. **Task Setter / Spec Author** (`teamwork_interviewer`): **`<frontier-model> (Medium)`** (skip via `[skip-interview]` at `>=90%` clarity)
   - **Immutable `teamwork` Graph & Track Routing (`🔴`)**: Built-in `TypeName="teamwork"` runs a fixed internal graph (`Sentinel -> interviewer -> orchestrator -> ...`; `[skip-interview]` only). **Route deterministic `1–3` file fixes AWAY from `teamwork`** to Mode 3 `invoke_subagent` or `/swarm`! Route **Track 4** (Deploy/Rollout `>30–60s`), **Track 5** (Data/Schema/Backfills at `<frontier-model> (High)`), **Track 6** (Cross-Repo/Transcript Forensics) to **`/kit-orchestration`** (`references/tracks-4-5-6.md`); route **Multi-Track R&D** to `03` §4 and **Prod Incident** (`Collector -> Validator/Analyst -> Strong Reviewer`) to `03` §5.
   - **`teamwork` Invariants (`🔴`)**: Prepend Role Matrix + `knowledge_refs:` (`GEMINI.md`/`AGENTS.md`, `00-INDEX.md`, `memories.md`, topic docs) at prompt/DISPATCH top; prefix `[skip-interview]` when clear; compile `file_contracts` + frozen `acceptance_checks`; keep shared scratch in `<appDataDir>/scratch/<slug>/`; promote workers via fresh `iterN+1` `<frontier-model> (High)`. Ensure `.agents/teamwork/` is in `.gitignore`; isolate edits in `teamwork/<slug>` branch (or worktree if dirty WIP), run `mpm-git-guard.py snapshot` before & `secret-scan` after Victory PASS, commit explicit task paths **strictly to local branch with ZERO push**, and track created files in `created_paths.txt` (ban blanket cleanup).
   - **Native `/swarm`, Tool-First `open_board` & Context Rotation (`🔴`)**: Respect `disable-model-invocation: true` (call `swarm` ONLY on explicit `/swarm`, active swarm, or explicit skill). Pin role models via `swarm{models}` + `swarm{add}` (Role Matrix + `S1`/`S2` override `swarm`'s same-model default), promote via `swarm{model}` (or fresh `add`), load `swarm_pane` (`plan.json`). **Tool-First `open_board` Sequencing (`🔴`)**: run `swarm(add)`/`swarm(model)`/`post_message` + `swarm_wait` FIRST in a silent tool step (`content=""`), and ONLY after tool results return emit `"Launching..."`/`"Запускаю..."` + `open_board` verbatim on its own line (Wave 1 launch, every phase transition, and every status reply; never fabricate `sidecar://` links in `teamwork`/Mode 3 — emit `[Role](conversation://<id>)` instead). Pair with `hooks.json` `Stop` guard (`swarm-stop-guard.py`) + optional `swarm_monitor` (`~3m` active-wave defense-in-depth, noting its `~15m` idle dormancy window). **Context Budget & Rotation (`🟡`)**: rotate `/swarm` coordinator via `/kit-handoff pause` + fresh session (or `/compact`) above `~150K` context tokens, `~250–300` steps, or after auto-compaction, and escalate coordinator tier to `<frontier-model> (High)` (`pro High`) at `>150K` tokens or after any dropped-tool-call recovery.
   - **Watchdogs & Non-Blocking Main Agent (`🔴`)**: Root Main Agent arms **0 `schedule(...)` timers** and 0 blocking watchers during `teamwork`/`swarm` (Queue Mode queues follow-ups: users use `Send Now` `Alt+M`, `Send Immediately`, `/btw`, or Split View `Cmd+D`); `/swarm` root relies deterministically on `hooks.json` `Stop` (`./scripts/mpm-py ./scripts/swarm-stop-guard.py`, zero tokens on clean turns, fail-open on Q&A/summaries/workers). For Mode 3 / `PROMOTE_MAKER`, launch **one** persistent zero-token `mpm-live-watch.py` (`WaitMsBeforeAsync=500`, `--parent-transcript <self.jsonl> --follow-children --checkpoint <scratch>/watch-state.json`, passing `--deliverable <path>` for Collectors/Analysts instead of `--read-tilt 999`; verify `manage_task(list)` holds a live watchdog BEFORE sleeping on any Mode 3 / promotion turn, and `kill` on completion). Background orchestrators pair `mpm-live-watch.py` (`--follow-children --checkpoint`, codes `10..20`: `12` sliding `ERROR_LOOP`, `16` silent finish, `17` tool stall, `18` orphaned tasks, `19` hybrid `--no-write-sec`/`--deliverable` `NO_WRITE_TILT`, `20: WRITE_REWRITE_LOOP`) + single `600s` fallback `schedule(DurationSeconds=600, TimerCondition='any')`. `hooks.json` runs `./scripts/mpm-py` (`Python >= 3.8` stdlib, pinned in `agy-mpm-core.env`/`.venv`, propagates to children).
3. **Mode 3 — Coarse `invoke_subagent` Fallback**: `T1..T3` rubric + silent `mpm-live-watch.py` + fresh promoted spawn on `PROMOTE_MAKER`.
- **Standing Schedule Cron Ban (`🔴`)**: Never run recurring crons via in-chat `schedule`; extract standing jobs to Scheduled Automations (`~/.gemini/config/sidecars/`).

## 3. Wave Parallelism & `<workspace>/.git` Precondition (`🔴`)
- **Wave Dispatch**: **Wave 0** freeze shared contracts/types -> **Wave 1** parallel Makers on **strictly disjoint `scope_allowlist`s** -> **Wave 2** integrate, test, invoke Checker.
- **`<workspace>/.git` Precondition**: Verify `<workspace>/.git` exists before passing `Workspace="share"|"branch"`. In non-git multi-repo umbrellas, use `Workspace="inherit"` with disjoint sub-repo ownership or `git -C <subrepo> worktree add`. Incremental `wip:` commits are allowed **only** inside isolated `"share"`/`"branch"` worktrees.

## 4. Batching, Gates, Zero-Fix-On-Audit & Lifecycle (`🔴`)
| Mechanism | Rule |
|---|---|
| **Pre-Triage & `T0` Breaker (`🔴`)** | Triage first (`S1`/`S2` checks + Track routing). `T0` is ONLY 1 wave `<=3` quick reads (0 scripts/probes/tracing). If exceeded, **ABORT inline immediately** and delegate per §2.3 |
| **Knowledge-First Boot (`🔴`)** | Pass `knowledge_refs:` (`GEMINI.md`, `00-INDEX.md`, `memories.md`, topic docs) in every prompt/DISPATCH/brief; workers read them in Step 0 before scanning source |
| **Role Pre-Tuning (`🟡`)** | Inject `role_preset:` (`/kit-roles` `references/<role>.md`) in `DISPATCH`/`swarm brief`/HSDF; use `agents/{code-critic,incident-verifier,security-auditor}` or `define_subagent(..., EnableSubagentTools=false)` for tool-masked `invoke_subagent` |
| **Cache-First Gate (`🟡`)** | When `>=75%` of requested data exists on disk/scratch, **NEVER** recompute from scratch — slice/render inline or via `T1` helper |
| **Cohesive Batching & Stage 3.5** | Bundle `implement + lint + typecheck + test + raw stdout` into `5–7` cohesive batches/session; Maker MUST pass build/lint/typecheck/tests before Checker |
| **Warm vs Promoted Rework** | `WARM_FIX` -> `send_message(Recipient=id)`; `PROMOTE_MAKER` / scope shift -> fresh higher-tier `invoke_subagent` with unanchored handoff; audit `transcript.jsonl` tail for repeated `stream interrupted` loops |
| **Task Drain & Subagent Reap (`🔴`)** | Makers call `manage_task(list)` and `kill` all non-daemon tasks before `send_message`. Parents kill any child in `waiting_for_dependents` and run `manage_subagents(list/kill/kill_all)` after final `APPROVE` |
| **Visibility & Relay Anti-Loop (`🔴`)** | Emit 1 update on wave launch + real phase transitions with `[Role](conversation://<id>)` + scope (`+ open_board` in `/swarm`, strictly AFTER delegation + `swarm_wait` tool calls return). Intermediate `<SYSTEM_MESSAGE>` -> reply in **1 plain sentence, 0 log prefixes/timestamps/bullets/`Waiting...`, 0 speculative phases, 0 deliverable tool calls** |
| **Zero-Fix-On-Audit (`🔴`)** | Once delegated, **NEITHER Main Agent NOR Orchestrator edits code/tests/configs to fix Checker `BLOCK`/`WARN`** (`T0` `<20` LOC banned unless user explicitly overrides). Obey `Rework Routing` until Checker `APPROVE` |
| **Deploy Delegation (`🔴`)** | Heavy post-`APPROVE` build/Cloud Build/docker/rollout/verify (`>30–60s`) MUST run via **`/kit-orchestration` Track 4**, never 30m inline in Main Agent |
| **Post-APPROVE Public Surface Sync (`🔴`)** | For code, bugfix, feature, and `Track 5` public-schema tasks (`Track 1`, `teamwork`, `/swarm`, Mode 3), run **synchronously ONLY AFTER final `code-critic APPROVE`** on core code — BEFORE `teamwork` local commit / final handoff and BEFORE async `/kit-wiki-sync` (distinct from `/kit-wiki-sync`, which edits `.agents/knowledge/` only). **Level A Skip (`0` tokens)**: inspect `external_surfaces:` in root `GEMINI.md`/`00-INDEX.md`; if `none` -> **SKIP (`0` tools/subagents)**; if absent in legacy repo -> max 1 path-only check (`openapi`/`swagger`/`docs/`/`help`/`onboarding`, 0 LLM doc reads) -> skip if absent. **Level B Skip**: inspect accepted `git diff`; if internal-only (refactor, perf, K8s/CI, internal helper/test with 0 changed public routes/payloads/schemas/CLI flags or user-visible UI workflows/metrics/shortcuts/help triggers) -> log `Public Surface Sync: SKIP (internal diff)` (**0** subagents). When triggered: inject `role_preset: "skills/kit-roles/references/public-surface-sync.md"` (`<fast-workhorse-model> (High)` / `flash High`, or `<frontier-model> (High)` on `S1` auth/contract APIs), deduplicate surfaces already edited in Wave 1, sync remaining `external_surfaces:` (`api:`/`user_docs:`/`i18n/`/`--help`) with **0** mutations to approved core logic, pass doc/contract checks + mini `code-critic APPROVE` (`Zero-Fix-On-Audit` applies) |
| **Post-Task Wiki Sync (`🔴`)** | After final handoff/commit (post any `Post-APPROVE Public Surface Sync`) in repos with `.agents/knowledge/`, launch non-blocking `run_workflow` (`<mpm-scripts>/wiki_sync_workflow.py`, `WaitMsBeforeAsync=0`) per `04` §5 |
| **Reference-Aware `Read-Once` (`🟡`)** | Follow `scope_allowlist` + tests + real code refs (`imports`, base classes, callers/callees); general/DRY audits unrestricted; ban duplicate reads & blind 100-line stepping per §5 |

## 5. Reference-Aware `Read-Once` & `Symbol-First` Protocol (`🟡`)
- **Mode-Calibrated Read Scope**: Targeted coding reads `scope_allowlist` + tests + real code refs (`imports`, callers/callees, interfaces, shared configs) to needed hop depth (ban only unreferenced curiosity dumps). General DRY/similarity audits allow unrestricted `grep -rn` + matched region reads.
- **4 Universal Anti-Waste Rules**: (1) **`Read-Once`** — never re-read an unchanged `(file, line_range)`; (2) **No 100-Line Stepping** — read `<=600–800` line files in **1** call; (3) **`Grep-Before-Read`** on `>400` LOC files before fetching targeted blocks; (4) **Contract-First `DISPATCH`** passes `read_anchors:`, `file_contracts:`, and frozen `acceptance_checks`.

## 6. Active Watchdog, Tilt Detection & Drift Protocol (`🔴`)
- **Pre-Wave Snapshot**: Prefer `Workspace="share"`. In shared `Workspace="inherit"`, capture `git status -s` + `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py snapshot --repo . --out <scratch>` (or archive `scope_allowlist` in non-git umbrellas).
- **Bidirectional Alert Routing (`mpm-live-watch.py` `10..20` + `--checkpoint`)**:
  1. **Hard Immediate-Kill (`10, 11, 14, 15, 16, 17, 18`)**: Audit last 5 `transcript.jsonl` steps + `manage_task`/`ps`; immediate `manage_subagents(kill)` + `mpm-git-guard.py restore` on deletion/scope-escape/coma/stall/orphaned tasks.
  2. **Soft Drift / Loop (`12, 13, 19, 20` — `JUSTIFICATION_CHECK`)**: Send 1-turn `send_message` requiring `<=5` lines & **0 new reads/writes/commands**: *(1) exact remaining gap; (2) why extra reads/`write_file` rewrites or missing `scope_allowlist` entry are required; (3) ETA `<=8t / <=6m`*. On concrete proof, issue **1x `EXTEND`** (update contract/`scope_allowlist`, re-arm `--checkpoint <state.json> --after-epoch <now> --no-write-turns <+10> --no-write-sec <+480>`); on vague reply, repeated failure, or 2nd alert, **`kill` + unanchored `PROMOTE_MAKER` / reslice**.
- **3-Point Liveness & Scope Audit**: Verify `mpm-git-guard.py audit --repo . --baseline <scratch>` on alerts, phase changes, or `600s` fallback (never trust `progress.md` alone).
- **Root `/swarm` Coordinator `Stop` Guard & Defense-in-Depth (`🔴`)**: `hooks.json` `Stop` (`./scripts/mpm-py ./scripts/swarm-stop-guard.py`) enforces `NO_TOOL_CALL` + `fullyIdle` + `!continuationActive` guardrails on `/swarm` coordinator roots (`0` tokens when clean, fail-open on Q&A/summaries/workers); pair with `swarm_monitor` (`~15m` idle dormancy window) during active waves.
