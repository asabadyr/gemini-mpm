---
name: kit-research
description: "5-phase evidence-backed market research workflow: Decision-Anchored Question, Local Knowledge Boot, Parallel Discovery Tracks (TAM/SAM/SOM, Competitors, Pricing, VoC), Cross-Source Synthesis + Hypothesis Ledger + [VERIFIED]/[ASSUMED] Ledger, and adversarial business-critic Gate. Auto-Trigger: PROACTIVELY load for market research, TAM/SAM/SOM sizing, competitor teardowns, pricing scans, or VoC/customer review synthesis; also manual /kit-research. Anti-Trigger: Skip for pure coding, bugfixing, or infrastructure tasks."
---

# `/kit-research` — Decision-Anchored Market, Competitive & VoC Research

Turn open-ended market, pricing, competitor, and Voice-of-Customer (VoC) questions into decision-ready, provenance-tagged intelligence verified by an adversarial `business-critic` before strategy or budget commitments.

## Mandatory Operating Guardrails (`🔴`)
- **Rigor Rules Boot**: Honor `rules/30-domain-business-rigor.md` and `rules/03-analytical-forensics.md` (`### Visible Self-Check` + Hypothesis Ledger §6) on every deliverable.
- **Provenance Tags**: Tag every material fact as **`[VERIFIED]`** (URL + date / raw export; live check `[Verified Live YYYY-MM-DD]`), **`[ESTIMATED]`** (formula + proxy), or **`[ASSUMED]`** (rationale + Bear/Base/Bull range). Zero invented market statistics or unverified snippet citations — open and read source bodies (offline `TypeName="research"` emits `LIVE_CHECK_REQUIRED`). Search-result snippets without opening/reading the primary page body MUST be tagged **`[ESTIMATED]`** or **`UNKNOWN — requires primary source verification`**, NEVER **`[VERIFIED]`**.
- **3-Tier Freshness & Changelog Check (`30` §1)**: Live/product/API/pricing state `<=3m` (check recent changelogs, API v1→v2 migrations, acquisitions, shutdowns); stats/benchmarks/regs `<=6–12m` (`>12m` stale); macro reports `<=24m` (`>24m` stale).
- **Deterministic Sizing**: Run `<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py tam-sam-som` for all market-sizing math — never do mental arithmetic.
- **Confidentiality & OSS Sterility**: Honor `.agents/rules/11-*` if present; redact customer PII from VoC quotes; keep reusable templates free of secrets, personal paths, or client names.

## Auto-Activation vs Manual Trigger
- **Auto-Trigger**: Load proactively for market sizing (`TAM/SAM/SOM`), competitor teardowns, pricing scans, category landscapes, or VoC/review clustering.
- **Manual Invoke**: User invokes `/kit-research`.
- **Anti-Trigger (Skip)**: Do **NOT** activate for pure coding, debugging, refactoring, CI/CD, or infrastructure tasks.

---

## 5-Phase Research Workflow

### Phase 1: Decision-Anchored Question
Anchor scope before searching so research drives an actual decision rather than sprawling dumps:
1. State the **exact decision** unlocked (e.g., *enter segment X?*, *reprice tier Y?*, *build vs buy Z?*).
2. Pin **geography, buyer/ICP, price tier, time horizon, and kill criteria** (what evidence falsifies the opportunity).
3. Load [`references/competitive-and-voc.md`](./references/competitive-and-voc.md) for templates and teardown checklists.

### Phase 2: Local Knowledge Boot (`Step 0`)
Check existing ground truth first (`Read-Once`, `Grep-Before-Read`):
- Read `knowledge_refs` (`GEMINI.md` / `AGENTS.md`, `.agents/knowledge/00-INDEX.md`, `.agents/knowledge/memories.md`, `.agents/rules/11-*`).
- Inspect any user-provided CRM/billing/support exports, prior research docs, or internal win/loss notes before external queries.

### Phase 3: Parallel Discovery Tracks
Split independent research tracks cleanly (via parallel `market-researcher` subagents at `<frontier-model> (Medium)` in Mode 2 / `/swarm`, or `Model="flash"` for quick discovery / `Model="pro"` for deep synthesis in Mode 3 `invoke_subagent`, which only accepts `flash_lite|flash|pro|inherit`; note `role_preset: "skills/kit-roles/references/market-researcher.md"`):
- **Mode 3 Subagent Type (`🔴`)**: For web, market, competitor, or VoC research via Mode 3 `invoke_subagent`, use **`TypeName="self"`** (inherits `search_web`!) — **NEVER `TypeName="research"`**, which runs in a read-only sandbox with **no network access**. Do **NOT** fall back to running 8–12 inline `search_web` calls in the Main Agent just because `research` is offline.

| Track | Scope & Required Artifacts | Primary Tooling |
|---|---|---|
| **T1 — Market & Sizing** | Define account universe + ACV; run `business_calc.py tam-sam-som`; pull `1–2` credible top-down benchmarks to cross-check delta | `search_web` + `business_calc.py` |
| **T2 — Competitors & Pricing** | Direct/indirect/status-quo alternatives; Product Evolution & Changelog check (`<=3m`: releases, API v1→v2 migrations, rebrands, shutdowns); Pricing Teardown table (value metric, tiers, gates, annual discount, hidden fees) | `search_web` + primary pricing pages |
| **T3 — VoC & Win/Loss** | Recency-tagged reviews, forums, support tickets, sales notes; PII-redacted quotes clustered by JTBD & switching trigger | `search_web` + local exports |
| **T4 — Macro / Regulatory** | Category tailwinds, compliance barriers (`<=6–12m`), platform/API lock-in & breaking-change risk (`<=3m`), buyer budget cycles (`<=24m`; `>24m` data flagged stale) | Primary filings / official docs |

*(Cap web sweeps per track; read primary bodies rather than SEO listicle headlines.)*

### Phase 4: Cross-Source Synthesis & Evidence Ledgers
Synthesize findings into four mandatory tables (never silently average conflicting numbers):
1. **Claim & Provenance Ledger**: `| ID | Claim / Metric | Tag ([VERIFIED]/[ESTIMATED]/[ASSUMED]) | Source URL / Date / Formula | Freshness |`
2. **Contradiction Log**: `| Topic | Source A (Date/Method) | Source B (Date/Method) | Delta | Resolution / Confidence |` (required whenever top-down vs bottom-up TAM diverges `>25%` or pricing conflicts).
3. **Hypothesis Ledger (`03` §6)**: `| ID | Hypothesis | Test / Prediction | Observed Evidence | Status: CONFIRMED | FALSIFIED | INCONCLUSIVE |` — **never resurrect `FALSIFIED` hypotheses** without new disconfirming evidence.
4. **Actionable Recommendation + `### Visible Self-Check` (`03` §1)**: Separate observed facts from inferences, answer the Phase 1 decision explicitly, and flag `UNKNOWN` gaps.

### Phase 5: Adversarial `business-critic` Gate (`🔴`)
For high-stakes decisions, market reports, or pricing moves:
1. Dispatch context-isolated **`TypeName="business-critic"`** (`Model="pro"`, `Effort: High`, read-only, Zero-Fix-On-Audit).
2. Strip persuasive prose — pass only the Phase 1 question, raw `business_calc.py` outputs, Provenance/Contradiction/Hypothesis Ledgers, and draft report.
3. Rework any `BLOCK` findings via the Maker (never patch directly inside the Orchestrator) until **`VERDICT: APPROVE`**; reap finished subagents and drain `manage_task` before returning.

---

## Optional Ecosystem Bridges (`0` Cost When Absent)
If the user already has these MCP servers or plugins connected, leverage them for richer primary data; if absent, degrade gracefully to `search_web` and local CSV/JSON/Markdown exports with **zero errors or forced installs**:

| Bridge | Capability Added | Fallback When Absent |
|---|---|---|
| **Tavily** | Deep body-text web search & structured citation extraction | Built-in `search_web` + primary URL inspection |
| **Firecrawl** | Full pricing/docs page scraping into clean Markdown | `search_web` / user-supplied snapshots |
| **Semrush** | Search volume, keyword intent, domain traffic share proxies | Proxy trends flagged `[ESTIMATED]` / `[ASSUMED]` |
| **Notion** | Existing internal PRDs, win/loss memos, customer interview logs | Local repository Markdown / user uploads |
