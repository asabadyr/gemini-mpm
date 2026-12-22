---
name: kit-brainstorm
description: "4-stage structured ideation & architecture workflow: Diverge (Elephant >=3 options + trade-off matrix), Fresh-Eyes Challenge (Goldfish critic + generative_ui prototype), Adaptive Owner Gate, and Converge (3-Gate Nygard ADR, mockup, or HSDF/DISPATCH brief). Auto-Trigger: PROACTIVELY load and execute BEFORE /plan or coding when requirements are ambiguous (<90% clarity), open-ended feature/architecture/UX forks need competing options, or user asks 'what do you think' / 'how should we design'; also supports manual /kit-brainstorm. Anti-Trigger: Skip for clear bugfixes, deterministic 1-3 file edits, or pre-approved specs."
---

# `/kit-brainstorm` — Divergent Architecture, Fresh-Eyes Challenge & Convergence

Turn ambiguous feature ideas, architecture forks, or UX redesigns into verified, high-conviction specs **before** committing implementation effort in `/plan`, `/swarm`, or `teamwork`.

## Mandatory Operating Guardrails (`🔴`)
- **Zero Premature Implementation**: Do **NOT** edit production source code, tests, or deployment configs during brainstorming; produce design options, interactive prototypes, ADRs, or Contract-First briefs only.
- **Knowledge-First Boot (`Step 0`)**: Read declared `knowledge_refs` (`GEMINI.md` or `AGENTS.md`, `.agents/knowledge/00-INDEX.md`, `.agents/knowledge/memories.md`, relevant architecture/domain rules) and hard system constraints (budget, stack, SLA, reversibility, `S1`/`S2` sensitive domains per `rules/02-code-debug-and-critic.md` §4) before proposing options. Adhere to `Read-Once` and `Grep-Before-Read` when inspecting existing interfaces.
- **OSS Sterility**: Keep examples, mockups, and deliverables free of secret patterns, personal file paths, or proprietary internal data.

## Auto-Activation vs Manual Trigger
- **Auto-Trigger (Proactive — BEFORE `/plan` or coding)**: Load and execute `/kit-brainstorm` automatically whenever incoming requirements have `<90%` clarity, an open-ended feature, architecture, or UX fork needs `>=2` competing options compared, or the user asks *"what do you think / how should we design"*.
- **Manual Invoke**: User explicitly invokes `/kit-brainstorm` to run the full 4-stage divergence, fresh-eyes Goldfish critique, owner checkpoint, and convergence flow.
- **Anti-Trigger (Skip)**: Do **NOT** auto-trigger for clear bugfixes, deterministic `1–3` file edits, or pre-approved specs — route directly to execution or `/plan`.

---

## 4-Stage Ideation & Convergence Workflow

### Phase 1: Diverge ("Elephant" — Breadth & Trade-off Matrix)
Explore the full solution space broadly before anchoring on the first plausible design:
1. **Restate Problem & Hard Constraints**: Summarize the user goal, non-goals, invariants, and `S1` sensitive boundaries (`Concurrency`, `Auth/Crypto/Tenant`, `Financial/Risk Math`, `DDL/Backfills`, `Outbound Side-Effects`, `Meta-Safety`); verify live external API/SDK/platform constraints & recent breaking changes (`<=3m` / official changelog, via `TypeName="self"` when searching web; offline `TypeName="research"` emits `LIVE_CHECK_REQUIRED`, unverified tagged `UNKNOWN`) before proposing architecture options.
2. **Generate `>=3` Genuinely Distinct Options**:
   - **Option A — Conservative / Incremental**: Minimal change reusing existing paths; lowest blast radius and fastest reversibility.
   - **Option B — Balanced / Hybrid**: Targeted modular extension balancing flexibility, maintainability, and scope.
   - **Option C — Bold / Clean-Slate**: Architectural step-change optimizing long-term ergonomics or performance at higher upfront cost.
   *(Ensure options differ meaningfully in architecture, data flow, or UX model—never minor variations of a single design.)*
3. **Evaluate via Structured Trade-off Matrix**:

| Option | Core Approach | Value / UX | Complexity | Reversibility | Risk | Cost |
|---|---|---|---|---|---|---|
| **A (Conservative)** | ... | ... | Low | High (2-way door) | ... | ... |
| **B (Balanced)** | ... | ... | Medium | Medium | ... | ... |
| **C (Bold)** | ... | ... | High | Low (1-way door) | ... | ... |

---

### Phase 2: Fresh-Eyes Challenge ("Goldfish" — Unanchored Critique)
Counter confirmation bias and sunk-cost anchoring with a context-isolated review:
1. **Zero-History Isolation**: Dispatch an unanchored reviewer (`invoke_subagent` with `TypeName="research"` or `TypeName="code-critic"`, `Model="pro"`, `Effort: High` for `S1`/architectural choices) with **ZERO prior chat history, ZERO author persuasion, and ZERO implementation narrative**—supply **ONLY** the problem statement, hard constraints, and the Phase 1 options + trade-off matrix.
2. **Attack Three Failure Axes**:
   - **Blind Spots & Hidden Coupling**: Unaccounted callers, migration/backfill traps, tenancy/authz gaps, or operational failure modes.
   - **Missing Edge, Empty & Error States**: Boundary inputs, timeouts, partial writes, concurrency races, and UI `empty` / `loading` / `error` / `overflow` states (`rules/28-domain-frontend-ui.md`).
   - **Over-Engineering & YAGNI**: Speculative abstractions, unnecessary infrastructure, or reversible choices treated like rigid frameworks.
   *(When comparing competing technical approaches or root causes, record evidence in a Comparison Matrix / Hypothesis Ledger per `rules/03-analytical-forensics.md` §6 so falsified ideas are never recycled.)*
3. **Optional Visual / Flow Prototyping (`generative_ui`)**:
   - For non-trivial UI dashboards, multi-step flows, or architectural trade-offs, use Antigravity's built-in **`generative_ui`** skill to render a lightweight interactive comparison or clickable wireframe before committing heavy framework wiring.
4. **Reap & Reconcile**: Reap the finished Phase 2 subagent (`manage_subagents(kill)`) and address every `>=80%` confidence critique explicitly.

---

### Phase 3: Adaptive Owner Confirmation Gate
Calibrate user interruption strictly to ambiguity and irreversibility:
- **`>=90%` Clear AND Reversible Choices**: Skip questioning (`0` prompts) and advance directly to Phase 4, documenting the selected option and rejected alternatives.
- **`<90%` Clear OR Irreversible / High-Cost / UX-Preference Fork**: Issue **one batched `2–4` item checkpoint** via `ask_question` highlighting:
  1. Recommended option + key trade-off differentiating it from runners-up,
  2. Any unresolved UX, SLA, security, or data-migration policy decision,
  3. Confirmation of irreversible boundaries (`1-way doors`).
  Wait for the owner's response before generating final Phase 4 deliverables.

---

### Phase 4: Converge — Actionable Output Deliverable
Produce the right concrete handoff artifact for downstream execution (drain any `manage_task` items first):
1. **3-Gate Nygard ADR** (`docs/adr/NNNN-kebab-title.md` per `rules/04-memory-knowledge-adr.md` §4): Author **only** when all 3 gates hold—(1) architecturally significant, (2) costly to reverse once deployed, (3) rationale & rejected alternatives are non-obvious from code alone (`Status: Proposed | Accepted`, Context, Decision, Consequences).
2. **`generative_ui` Interactive Visual Mockup**: Finalized layout, hierarchy, and 4 UI states (`empty`, `loading`, `error`, `overflow`) ready for frontend implementation under `rules/28-domain-frontend-ui.md`.
3. **Contract-First HSDF / `DISPATCH` Brief**: Ready for `/plan`, `/swarm`, or `teamwork`, explicitly pinning:
   - `tier` & `role_profile` (applying `rules/02-code-debug-and-critic.md` §4 `S1`/`S2` escalation locks),
   - `scope_allowlist`, `knowledge_refs`, and `read_anchors`,
   - `file_contracts` (touchpoints, boundary specs, schema keys),
   - Frozen `acceptance_checks` and runtime `observable`.
