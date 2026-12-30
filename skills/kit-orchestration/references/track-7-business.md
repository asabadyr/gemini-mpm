# Track 7: Multi-Track Business, Strategy & Revenue Campaigns

On-demand orchestration playbook bridging **Market Research (`/kit-research`) -> Business Strategy & Unit Economics (`/kit-strategy`) -> Go-To-Market & Pipeline (`/kit-gtm`) -> Client Retention & QBRs (`/kit-clients`)**. Store all shared multi-agent plans, `business_calc.py` JSON/outputs, and intermediate briefs in `<appDataDir>/scratch/<slug>/`.

---

## Entry Triggers & Routing
- **Trigger Track 7** when a business objective spans `>= 2` domains (e.g., new market entry + pricing + launch campaign, GTM overhaul + retention/NDR modeling, or full quarterly revenue plan) or requires parallel specialist tracks verified by `business-critic`.
- **Single-Skill Shortcut**: For single-domain requests (`market research only`, `financial model only`, `GTM plan only`, `client QBR/save play only`), run `/kit-research`, `/kit-strategy`, `/kit-gtm`, or `/kit-clients` directly without full Wave 1 fan-out.

---

## Wave 0 — Decision, Currency & Confidentiality Anchor (`🔴`)
Freeze shared invariants BEFORE dispatching Wave 1 specialists:
1. **Decision Anchor**: Exact business question, target geography/ICP segment, planning horizon (`12–36m`), and falsifying kill criteria.
2. **Numeric & Schema Units**: Currency, billing cadence (`monthly` inputs for `unit-economics` and `runway-pnl`; `annual` inputs for `tam-sam-som`), normalized `0..1` shares, and `<appDataDir>/scratch/<slug>/` paths.
3. **Confidentiality & Legal Baseline**: Load `.agents/rules/11-*` (if present), enforce PII redaction (`<REDACTED:TYPE>`), and mandate **`NON-BINDING PROPOSAL — requires owner/legal approval`** on all draft pricing, discounts, SLAs, and renewal terms.
4. **Baseline Snapshot (`Workspace="inherit"`)**: If `<workspace>/.git` exists and repo files will be edited, capture `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py snapshot --repo . --out <scratch>`.

---

## Wave 1 — Parallel Specialist Role Matrix (`rules/01`, `02` §4, `30`)

Inject `knowledge_refs:` (`GEMINI.md`/`AGENTS.md`, `.agents/knowledge/00-INDEX.md`, `.agents/knowledge/memories.md`, `.agents/rules/11-*`) and `role_preset:` in every brief/DISPATCH:

| Track / Specialist | `role_preset:` | Default Model + Effort | `S1` Escalation Trigger (`<frontier-model> (High)`) | Owned Deliverables (`<scratch>/`) |
|---|---|---|---|---|
| **T1 — Market, Pricing & VoC** | `skills/kit-roles/references/market-researcher.md` | `<fast-workhorse-model> (Medium)` (`Low` for 1–2 sources) for raw data collection / pricing & changelog scans / VoC gathering; `<frontier-model> (Medium)` (`High` on `S1`) for cross-source synthesis / sizing analysis | Regulatory/macro risk or contested TAM reconciliation | `research_t1.md` (`[VERIFIED]` ledger, `tam-sam-som` stdout, Contradiction Log) |
| **T2 — Strategy & Financial Model** | `skills/kit-roles/references/finance-modeler.md` | **`<frontier-model> (High)`** *(mandatory `S1`)* | Always `S1` Financial/Risk Math (`02` §4) | `strategy_t2.md` + `financial_model.csv` (`unit-economics` + `runway-pnl` Bear/Base/Bull) |
| **T3 — GTM & Sales Pipeline** | `skills/kit-roles/references/gtm-growth-strategist.md` | `<frontier-model> (Medium)` | **`S1` pricing/commercial risk** (discounts, tier gates, partner rev-share) | `gtm_t3.md` (ICP, Messaging, ICE/RICE, `MEDDPICC`, 4-week launch) |
| **T4 — Client Lifecycle & NDR** | `skills/kit-roles/references/client-success-lead.md` | `<frontier-model> (Medium)` | **`S1` SLA/renewal terms** (SLA credits, liability caps, NDR modeling) | `clients_t4.md` (30/60/90 `TTFV`, Health Score, QBR/Save Play, Scope-Guard) |

### Execution Hygiene (`🔴`)
- **Cross-Track Handoff Order**: When GTM CAC/payback (`T3`) or NDR/churn (`T4`) depends on Strategy ARPU/GM (`T2`) or Research ACV (`T1`), run `T1 -> T2` first (or pass pinned Wave 0 assumptions and reconcile deltas in Wave 2).
- **Watchdog & Task Hygiene**: For Mode 3 / background orchestrators, launch **one** persistent `mpm-live-watch.py --parent-transcript <self.jsonl> --follow-children --checkpoint <scratch>/watch-state.json --deliverable <target>` (verify `manage_task(list)` before sleeping; 0 timers on root Main Agent). Specialists drain `manage_task` before `send_message`; reap finished Wave 1 workers immediately via `manage_subagents(kill)`.

---

## Wave 2 — `business-critic` Convergence Gate (`🔴`, `Zero-Fix-On-Audit`)

1. **Synthesize Decision Packet**: Assemble the integrated executive brief (`Go / Conditional Go / Pivot / Stop`), unified Provenance Ledger, Contradiction Log, Hypothesis Ledger (`03` §6), and `### Visible Self-Check` (`1–6`).
2. **Invoke Context-Isolated Checker**: Dispatch **`TypeName="business-critic"`** (`Model="pro"`, `Effort: High`, strict read-only, `Zero-Fix-On-Audit`).
   - Strip persuasive prose; supply ONLY the Wave 0 anchor, raw `business_calc.py` JSON inputs & verbatim stdout, Provenance/Contradiction/Hypothesis Ledgers, and final deliverable packet.
3. **`business_calc.py` Parity & Gate Checks**:
   - Re-verify `unit-economics`, `runway-pnl`, and `tam-sam-som` inputs/outputs match across Strategy, GTM CAC payback, and Client NDR sections (zero raw-ARPU payback, zero linear annual churn, zero `MRR`/`ARR` mixing).
   - Verify `.agents/rules/11-*` confidentiality, PII redaction, and **`NON-BINDING PROPOSAL — requires owner/legal approval`** on all commercial/SLA commitments.
4. **Rework & Reap**: On `BLOCK` or `WARN`, obey `Rework Routing` (`WARM_FIX` to existing Maker or `PROMOTE_MAKER` to fresh `<frontier-model> (High)`) — **never** patch deliverables inline inside Orchestrator or Main Agent. Re-audit until **`VERDICT: APPROVE`**, reap all subagents (`manage_subagents(kill)`), and drain `manage_task`.

---

## Post-`APPROVE` Sync (Optional)
- **Public Surface Sync (`01` §4)**: Run only if the accepted campaign modifies repo-tracked `external_surfaces:` (e.g., public pricing/help docs or onboarding copy) — skip at `0` tokens for scratch-only plans or internal strategy docs.
- **Post-Task Wiki Sync (`/kit-wiki-sync`, `04` §5)**: If the workspace maintains `.agents/knowledge/` and durable business/GTM/client decisions were finalized for the repo, launch non-blocking `run_workflow` (`<mpm-scripts>/wiki_sync_workflow.py`, `WaitMsBeforeAsync=0`) after final handoff/commit.
