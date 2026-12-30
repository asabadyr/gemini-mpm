# Engine Playbooks: `teamwork`, Native `/swarm`, Mode 3 & Watchdogs

Operational details externalized from `rules/01-orchestration.md` to preserve rule-budget headroom (`<24,000 B` cap).

---

## 1. Engine Boundary & Deterministic 1–3 File Routing (`🔴`)

- **Immutable Internal Graph in `TypeName="teamwork"`**: Antigravity's built-in `invoke_subagent(TypeName="teamwork")` runs a fixed runtime pipeline (`Sentinel -> teamwork_interviewer -> teamwork_orchestrator -> explorer / worker / reviewer / challenger / victory_auditor`). Only `[skip-interview]` is a recognized launch parameter; kit rules cannot strip `Sentinel`, `Orchestrator`, `Challenger`, or `Victory Auditor` from `teamwork`.
- **Mandatory Routing Rule (`🔴`)**:
  - **1–3 file deterministic fixes / narrow bugfixes / single-module tasks**: Route **AWAY from `TypeName="teamwork"`** — use **Mode 3 `invoke_subagent`** (`Maker -> code-critic`) or **`/swarm`** to avoid paying multi-hop 3-stage verification overhead on simple changes.
  - **Multi-file / cross-module campaigns (`>=3` files)**: Use **`/swarm`** (when user invoked `/swarm`, or recommend native `/swarm` + `open_board` over `teamwork` whenever real-time UI board visibility across multiple parallel workers matters, obeying `disable-model-invocation: true`) or **`teamwork`** (prefix `Prompt` with **`[skip-interview]`** whenever specs, acceptance criteria, and files are `>=90%` concrete; omit `[skip-interview]` only on genuinely ambiguous tasks).

### Vendor-Agnostic Capability Slots & Dynamic Model Registry (`scripts/mpm-models.py`)

Zero hardcoded vendor model names live in rules or skills so workflows stay future-proof across model releases. Concrete model IDs resolve dynamically via **`scripts/mpm-models.py`** backed by **`~/.gemini/config/mpm-models.json`** (**TTL `7` days**; subcommands: `init`, `resolve` [e.g. `mpm-models.py resolve --flow coding`], `ingest`, `approve`, `override`, `status`, `diff`):

| Capability Slot | Placeholder Token | Default Roles & Flow-Initial Effort | Registry Resolution & Override Policy |
|---|---|---|---|
| **`FAST`** | **`<fast-model>`** | **`Medium`**: Data/log collection & bounded inventory (`Data Collector`, `incident-collector`, `code-researcher` / `teamwork_explorer` collection slices, `market-researcher` raw collection)<br>**`Low`**: Simple 1–2 source lookups<br>**`High`**: Complex multi-service/encrypted incident collection, Track 6 `Index Surveyor` | Everyday tasks, collection, bounded inventory, and lookups. **Auto-selects** newer/stronger available `FAST` models inside the slot (respecting `user_overrides`). |
| **`WORKHORSE`** | **`<workhorse-model>`** | **`High`**: Orchestrator (`Sentinel`, `teamwork_orchestrator`, coordinator), Coding/Tests (`teamwork_worker`, Dev/Tester, `qa-user-tester`), `Deploy Runner`, `public-surface-sync` | Default coding, tests, orchestration, and complex worker tasks. **Auto-selects** the strongest available `WORKHORSE` model resolved from registry (e.g., `mpm-models.py resolve --flow coding`, respecting `user_overrides`). |
| **`FRONTIER`** | **`<frontier-model>`** | **`High` (Locked)**: Reviewers/Verifiers (`code-critic`, `security-auditor`, `incident-verifier`, `business-critic`, `challenger`, `victory_auditor`), ALL `S1`/`S2` sensitive tasks (`02` §4), Track 5 DDL/backfills, `Promote-on-Review` retries<br>**`Medium`**: Deep synthesis, root-cause validation, architecture/spec design (`Data Validator & Root-Cause Analyst`, `spec-architect`, `teamwork_interviewer`, `gtm-growth-strategist`, `client-success-lead`, deep static/cross-source analysis; `High` on `S1`) | Heavyweight models reserved strictly for adversarial review, `S1`/`S2`, Track 5, promoted retries, and deep synthesis/validation. **Requires explicit confirmation (`approve`)** before swapping `FRONTIER` or handling deprecations. |

- **Flow-Initial Effort + Orchestrator Override (`🔴`)**: Initial `effort` (`Low | Medium | High`, and `Extra High` / `xhigh` where exposed by the host picker) is selected by flow type at dispatch (coding/orchestration -> `High`; collection/exploration -> `Medium`; 1–2 source lookup -> `Low`; deep synthesis/validation -> `Medium`). The **Orchestrator may always override both model and `effort` upward or downward** based on perceived task complexity — **except locked `<frontier-model> (High)` floors (Reviewers, `S1`/`S2` sensitive tasks, Track 5 DDL/backfills, and `Promote-on-Review` retries), which CANNOT be downgraded** (`02` §4), and **deep synthesis/validation roles (`Data Validator & Root-Cause Analyst`, `spec-architect`, `teamwork_interviewer`), which stay on `<frontier-model> (Medium)` (`High` on `S1`) and CANNOT be downgraded to `<fast-model>` or `<workhorse-model>`** (`effort` may still rise to `High`/`xhigh`).

### Built-In Lazy Model Refresh (No External Automation Required)

1. **Zero-Cost Pre-Dispatch Check**: Before Wave 1 / multi-agent dispatch, run `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py resolve --flow <flow> --json` (`~20 ms`, `0` tokens).
2. **Fresh Cache (`stale: false`)**: Use the returned `{model, effort}` immediately (`0` web calls).
3. **Stale or Missing (`stale: true`, `>7` days old)**: Do **NOT** block the user's task — run one lightweight `search_web` pass against official docs (`antigravity.google` / `ai.google.dev`), build a validated JSON array, and pipe it into `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py ingest --stdin`:
   ```json
   [
     {
       "id": "model-id-1",
       "label": "Official Model Label",
       "slot": "workhorse",
       "strength_rank": 20,
       "released_at": "2026-12-01",
       "replaces": null,
       "efforts": ["Low", "Medium", "High"],
       "available": true,
       "deprecated": false,
       "source": "https://antigravity.google/docs/models",
       "verified_at": "2026-12-30"
     }
   ]
   ```
4. **Non-Blocking `FRONTIER` / Deprecation Notice**: Surface any `pending` `FRONTIER` upgrades or deprecations as a single non-blocking line at the end of the turn so the user can approve via `mpm-models.py approve --slot frontier --id <id>`. Optional external weekly cron automations are completely unneeded for most users.

---

## 2. Built-in `teamwork` Playbook (`/teamwork` & `TypeName="teamwork"`)

1. **Prompt-Top Matrix & Knowledge-First Boot (`🔴`)**:
   - Subagents start blank-slate and cannot read parent history. Prepend the workspace's **Role -> Exact Model + Effort Matrix + `Promote-on-Review` Ladder** + `knowledge_refs:` (`GEMINI.md`/`AGENTS.md`, `00-INDEX.md`, `memories.md`, 1–3 topic docs) verbatim at the top of `Prompt`, `DISPATCH.md`, and worker briefs.
   - Cold workers MUST read `knowledge_refs` in their first tool batch before running broad searches; skip blind survey waves when architecture docs already map the target.
2. **Contract-First `DISPATCH.md` & Frozen Checks**:
   - `Explorer` / `Task Setter` compiles `read_anchors:`, `file_contracts:` (`touchpoints`, `boundary_specs`, `schema_keys`), and immutable `acceptance_checks:` in `DISPATCH.md` (`02` §2).
   - Shared multi-agent scratch deliverables MUST live under `<appDataDir>/scratch/<slug>/` (never parent `brain/<uuid>/scratch/`).
3. **Single-Iteration Workers & `Promote-on-Review`**:
   - Workers in `teamwork` write `handoff.md` and are never reused. On 2 consecutive Stage 3.5 stalls or `BLOCK`/`PROMOTE_MAKER`, Orchestrator spawns fresh `iterN+1` promoted to `<frontier-model> (High)` with unanchored `DISPATCH.md` (stripped failed narrative).
   - Reviewers (`reviewer`, `challenger`, `victory_auditor`, `code-critic`) run unconditionally on `<frontier-model> (High)` except under strict 4-of-4 `T1` Trivial Opt-In (`02` §4). Any `S1`/`S2` sensitive domain forces `<frontier-model> (High)` upfront (`02` §4).
4. **Git Hygiene & Mandatory Local-Branch Commit Lifecycle (Zero Push)**:
   - Ensure `.agents/teamwork/` (and `.agents/handoffs/`) are in `.gitignore`.
   - Snapshot pre-wave tracked + untracked WIP via `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py snapshot --repo . --out <scratch>` (or archive `scope_allowlist` in non-git umbrella dirs).
   - Isolate edits in local branch `teamwork/<slug>` (or dedicated `git worktree` when dirty WIP exists); track worker-created repo files explicitly in `created_paths.txt` (ban blanket cleanup).
   - After `Victory Audit PASS` + `code-critic PASS`, run `mpm-git-guard.py secret-scan` and commit explicit task paths **strictly to the local branch with zero `git push`** unless user explicitly requested push.
5. **Nested Leaf Visibility & `waiting_for_dependents` Status Inspection (`🔴`)**:
   - In `teamwork` `Prompt`s and milestone/status updates, require `Sentinel` / `teamwork_orchestrator` to surface direct clickable `[Role](conversation://<child-id>)` links to currently executing leaf workers / `code-critic` (not only the top-level `Sentinel`).
   - When `Sentinel` sits silently in `waiting_for_dependents` during an active run and the user requests a status or phase check, the parent agent MUST inspect active descendant `invoke_subagent` transcripts (`Sentinel` -> `teamwork_orchestrator` -> active leaf workers/critics) and report direct `[Leaf Role](conversation://<id>)` links + latest step timestamp rather than treating `Sentinel`'s silence as a hang — and **NEVER** kill an active `Sentinel` while its grandchildren are still executing.

---

## 3. Native `/swarm` Playbook & Mandatory `open_board` Echo (`🔴`)

1. **`disable-model-invocation: true` Discipline (`🔴`)**:
   - Native `swarm` (and any user-invoked swarm launcher skill) enforces `disable-model-invocation: true`. **NEVER** invoke `swarm` tools unprompted unless the user explicitly ran `/swarm`, the conversation already has an active swarm, or a read skill explicitly instructs it.
2. **Startup Sequence (`swarm{models}`, `title`, `add`, `swarm_pane`)**:
   - Inspect live model availability and quota via `swarm{action:"models"}`.
   - Name the swarm immediately: `swarm{action:"title", title:"..."}`.
   - Pin exact role models/effort via `swarm{action:"add", name:"<role>", model:"<exact-model-id>", workspace:"inherit"|"share"|"branch", brief:"..."}` using the Velocity-Optimized 5-Role Matrix (`01` §2.3) + `S1`/`S2` locks (`02` §4). Workspace/kit Role Matrix overrides `swarm`'s default same-model rule.
   - **Workspace Isolation**: Verify `<workspace>/.git` exists before passing `"share"` or `"branch"` for parallel editors; keep readers and verifiers on `"inherit"`. Aim for 1 verifier per 2–4 workers.
   - **`swarm_pane` (`plan.json`)**: Load `swarm_pane` before briefing/adding workers when available and write `<appData>/brain/<conversation-id>/.system_generated/swarm/plan.json` (`goal.title` 4–8 words, `goal.line` `<=12` words, `tasks`, `threads` 1–6 outcome groups). Rewrite only on worker/goal changes; instruct UI screenshot flagging (`Screenshot: <path> | ...`) only for visual UI tasks.
3. **Tool-First `open_board` Sequencing & Mandatory `Echo open_board` (`🔴`)**:
   - **Tool-First Execution (`🔴`)**: Always execute `swarm{action:"add"}` / `swarm{action:"model"}` / `post_message` + `swarm_wait` FIRST in a silent tool step (`content=""`), wait for `conversation_id` / `seq` tool results, and ONLY THEN emit `"Launching..."` / `"Запускаю..."` + `open_board` in the follow-up reply (returning to the reliable 2-step pattern; never co-emit launch/handoff prose + `open_board` before delegation tools execute).
   - Whenever `/swarm` is active and `swarm{action:"add"}` or `swarm{action:"status"}` returns a non-empty `open_board` string, the coordinator **MUST echo `open_board` verbatim on its own line** in:
     1. **Initial Wave 1 launch reply**,
     2. **Every phase transition update**, and
     3. **Every status reply** to the user (call `swarm{action:"status"}` if `open_board` is not currently in context).
   - **Strict Non-Fabrication Guard (`🔴`)**: If `open_board` is empty, OR when running `teamwork` / Mode 3 `invoke_subagent` (which have NO `swarm_board` backend), **NEVER fabricate a `sidecar://swarm/...` board link** — output clickable `[Role](conversation://<id>)` child links instead.
4. **Board Loop & Live In-Place Promotion**:
   - Reference earlier board messages by sequence (`#4`) instead of re-summarizing; use `swarm_wait{since:N}` instead of polling `read_board`.
   - Promote a `waiting` worker in-place via `swarm{action:"model", name:"<worker>", model:"<promoted-model-id>"}` preserving its history, OR `add` a fresh unanchored worker for `PROMOTE_MAKER` anti-anchoring resets.
   - Land `share`/`branch` edits (review/merge/cherry-pick into working copy) before calling `swarm{action:"kill"}` (`kill` permanently deletes the worker's workspace).
5. **Coordinator `Stop` Hook & `swarm_monitor` Defense-in-Depth (`🔴`)**:
   - **Deterministic `Stop` Guard (`hooks.json` -> `swarm-stop-guard.py`)**: Fires on `/swarm` coordinator `NO_TOOL_CALL` exits when `fullyIdle == true` and `continuationActive == false` (zero tokens on clean turns; strictly scoped to coordinator via `swarm.json` + `members.json`; exempts Q&A after stripping code/links/URLs and clean summaries). Forces `"decision": "continue"` if launch/handoff prose runs with `0` delegation/wait tools (`0` active workers), or if `read_board` ran alongside ongoing-execution prose without `swarm_wait` (`>0` active workers).
   - **Native `swarm_monitor` (Defense-in-Depth Only)**: Optionally add a `monitor` worker (`swarm_monitor` skill, `*/3 * * * *` `IsDaemon: true`) during active multi-worker bursts to catch board deadlocks and unanswered `@mentions`. Because `swarm_monitor` goes dormant after `5` idle ticks (`~15m`), it complements rather than replaces `swarm-stop-guard.py`.
6. **Context Budget, Session Rotation & Coordinator Escalation (`🟡`)**:
   - Proactively rotate long `/swarm` coordinator threads via `/kit-handoff pause` + a fresh session (or `/compact` if continuing) whenever context exceeds **`~150K` tokens**, **`~250–300` steps**, or **after an automatic compaction**.
   - Escalate the `/swarm` coordinator model to **`<frontier-model> (High)` (`pro High`)** above `150K` context tokens or immediately after recovering from any dropped-tool-call turn.

---

## 4. Watchdogs, Visibility & Queue Guardrails (`🔴`)

- **Main Agent Non-Blocking Rule (`🔴`)**: Root Main Agent MUST **NEVER** arm `schedule(...)` timers and runs 0 blocking watchers during `teamwork`/`swarm` (avoids idle timer wakeups). While child subagents run, Antigravity's default Queue Mode queues user follow-ups — users can click **`Send Now`** (`Alt+M`), enable **`Send Immediately`** in Settings, ask side questions via **`/btw`**, or use Split View (`Cmd+D`).
- **Single Persistent Session Watchdog & Pre-Sleep Check (`🔴`)**: Launch **one** persistent zero-token `mpm-live-watch.py` (`WaitMsBeforeAsync=500`, `--parent-transcript <self.jsonl> --follow-children --checkpoint <appDataDir>/scratch/<slug>/watch-state.json`) alongside the very first `invoke_subagent` (works before `conversationId` returns; `--checkpoint` persists byte offsets, `last_extend_epoch`, `extension_count`, and retired `manage_subagents(kill)` child IDs so re-arming rediscovers active `>60s` children while skipping killed ones). For Stage 1 Collectors / Track 2 Analysts, pass `--deliverable <scratch>/<slug>/evidence.md` (`--no-write-sec 480`, `--min-no-write-turns 8`) instead of blinding tilt checks with `--read-tilt 999`. Before ending any Mode 3 / `PROMOTE_MAKER` turn, verify `manage_task(list)` contains a live `mpm-live-watch.py`, and `kill` via `manage_task` on wave completion.
- **Background Orchestrator Watchdog (`codes 10..20`)**: Inside `teamwork_orchestrator` / `Sentinel` / coordinators, pair `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-live-watch.py --parent-transcript <self.jsonl> --repo . --baseline <scratch> --follow-children --checkpoint <scratch>/watch-state.json` with **1** `600s` emergency switch `schedule(DurationSeconds=600, TimerCondition='any')`.
  - **Exit Codes `10..20`**: `10: DELETION_DETECTED`, `11: DANGEROUS_COMMAND` (safe intra-command `mktemp -d` cleanup allowed; JSON-decoded args), `12: ERROR_LOOP` (sliding `--error-window 10` across tool results incl. `Command exited with code != 0`, `SyntaxError`, `mypy:<file>`, `ruff:<code>`, `pytest:fail`, `cargo:err`), `13: READ_ONLY_TILT`, `14: IDLE_COMA`, `15: SCOPE_ESCAPE`, `16: CHILD_FINISHED_SILENT`, `17: TOOL_WAIT_STALL`, `18: ORPHANED_CHILD_TASKS` (own-UUID & line-start filtered), `19: NO_WRITE_TILT` (hybrid `--no-write-turns 35` OR `--no-write-sec 900` / `480` w/ `--deliverable` & `>=8` min turns), `20: WRITE_REWRITE_LOOP` (`>=3` full `write_file` overwrites on same path in 12 turns / 900s + `>=2` failed verifiers or oscillating/non-convergent size; never penalizes `edit_file` TDD).
- **Bidirectional Drift Verification Protocol (`JUSTIFICATION_CHECK`)**:
  - **Hard Immediate-Kill (`10, 11, 14, 15, 16, 17, 18`)**: Audit last 5 transcript steps -> immediate `manage_subagents(kill)` / `mpm-git-guard.py restore`.
  - **Soft Drift / Loop (`12, 13, 19, 20`)**: Orchestrator sends a 1-turn `JUSTIFICATION_CHECK` via `send_message` (`<=5` lines, **0 new reads/edits/commands**): `1) Exact remaining gap to deliverable/gates; 2) Why extra reads or write_file rewrites are strictly required (or missing from scope_allowlist); 3) Hard ETA (<=8 turns / <=6m)`.
    * **EXTEND (1x max)** if concrete blocker proved (e.g., adding missing helper file to `scope_allowlist`): update contract/allowlist and re-arm `--checkpoint <state.json> --after-epoch <now> --no-write-turns <+10> --no-write-sec <+480>` (zero replay of pre-extend history).
    * **HALT** if vague, repeating failed pattern, already found answer, or 2nd soft alert: `manage_subagents(kill)` -> unanchored `PROMOTE_MAKER` or tighter reslice.
- **Milestone Visibility & Async Status Relay Anti-Loop Guard (`🔴`)**: Emit 1 concise update on wave launch and each real phase transition (`Survey -> Impl -> Critic -> Rework -> Victory`) with clickable `[Role](conversation://<id>)` links + scope (plus `open_board` in `/swarm`, emitted strictly AFTER `swarm(add)`/`post_message` + `swarm_wait` tool steps complete; in `teamwork`, require `Sentinel` / `teamwork_orchestrator` to surface direct leaf `[Role](conversation://<child-id>)` links to executing workers / `code-critic`, and on status queries while `Sentinel` sits silently in `waiting_for_dependents`, inspect descendant `invoke_subagent` transcripts and report `[Leaf Role](conversation://<id>)` + latest step timestamp instead of treating it as a hang). On intermediate `<SYSTEM_MESSAGE>` updates, reply in **1 plain sentence with ZERO log prefixes** (no timestamps, headers, bullets, `Waiting...`), 0 speculative next phases, and 0 tool calls on deliverables until final sign-off.
- **Task Drain, Proactive Subagent Reap & Cron Ban (`🔴`)**: Makers drain non-daemon `manage_task` before `send_message`. Do NOT wait until final `APPROVE` to reap finished subagents (`<CONTEXT_SUMMARY>` and the UI Subagents list truncate around `~20` entries, pushing live workers out of sight behind stale `idle`/`unspecified` records):
  - Call `manage_subagents(Action="kill", ConversationIds=[...])` on finished non-rework subagents immediately after each completed wave/gate (and before spawning `PROMOTE_MAKER`), keeping alive ONLY active `running` workers or makers paused specifically for `WARM_FIX`.
  - Whenever `manage_subagents(Action="list")` reaches `>= 10–15` entries, sweep stale historical `idle`/`unspecified` entries right away.
  - Kill a child in `waiting_for_dependents` ONLY when it is a stuck/finished worker whose report already arrived (or background task died/orphaned) — **NEVER** kill an active `teamwork` `Sentinel` while its `teamwork_orchestrator` / workers / `code-critic` grandchildren are still executing.
  - Never run recurring crons via in-chat `schedule` — move standing jobs to Scheduled Automations (`~/.gemini/config/sidecars/`).

### Range-Based ETA Reporting (Event-Driven, Zero Timer Spam)
- **Event-Driven Triggers Only**: Emit an ETA line ONLY at natural events: (1) initial Wave 1 launch, (2) real phase transitions (`Survey -> Impl -> Critic -> Rework -> Victory`), (3) progress updates (e.g., mid-wave `Checked progress...` replies), (4) `BLOCK` / `PROMOTE_MAKER` / `Visible Self-Check` rework escalations, and (5) explicit user status queries.
- **Standalone Trailing Line & Honest Range Format**: ALWAYS place the ETA on its own standalone trailing line at the end of the reply (never buried mid-sentence inside parentheses or inline code spans), using a realistic range rather than fake single-minute precision (`ETA ~X–Y min | elapsed Xm | phase P/T | N active`):
  ```text
  ETA ~4–8 min | elapsed 3m | phase 2/4 | 2 active
  ```
- **Dynamic Widening & Stall Transparency**: Widen the upper bound whenever a `BLOCK`, rework loop, or `Visible Self-Check` cycle adds rounds; if descendant transcripts show no new steps beyond the expected cadence, state `ETA: stalled / paused` explicitly instead of repeating stale estimates.
- **Zero 5-Minute Chat Timer Spam**: **NEVER** arm recurring 5-minute chat `schedule(...)` timers on the root Main Agent just to push progress ticks (each tick re-sends the full conversation context and wastes tokens). Pair event-driven chat ETAs with the optional zero-token `agy-mpm-landscape` sidecar panel whenever continuous live ETA tracking is needed.
