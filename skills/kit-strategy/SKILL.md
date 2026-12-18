---
name: kit-strategy
description: "Unified business planning & financial modeling workflow: Lean/BMC Canvas, JTBD, GTM, OKR + North Star + AARRR funnel, Pre-Mortem Risk Register, deterministic unit economics / 3-scenario P&L runway via scripts/business_calc.py, and adversarial business-critic Gate. Auto-Trigger: PROACTIVELY load for business plans, unit economics, CAC/LTV/payback, P&L/runway projections, pricing tiers, OKRs/AARRR metrics, or pre-mortems; also manual /kit-strategy. Anti-Trigger: Skip for pure coding, debugging, or infrastructure changes."
---

# `/kit-strategy` — Business Planning, Unit Economics & 3-Scenario Financial Modeling

Bridge qualitative strategy (Lean Canvas, JTBD, GTM, OKRs, pre-mortem risks) with deterministic, `business-critic`-verified financial modeling so strategic bets survive arithmetic and red-team scrutiny.

## Mandatory Operating Guardrails (`🔴`)
- **Rigor & S1 Escalation**: Honor `rules/30-domain-business-rigor.md` and `rules/03-analytical-forensics.md`. Financial models, pricing changes, and runway/funding decisions are **`S1` Financial/Risk Math** (`02` §4): pin **`finance-modeler`** and **`business-critic`** at **`<frontier-model> (High)`** (`pro High`).
- **Zero Mental Math (`business_calc.py` Mandatory)**: Execute `<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py` (`unit-economics`, `runway-pnl`, `tam-sam-som`) for all unit-economics, runway, and sizing numbers; quote stdout verbatim. Load [`references/unit-economics-and-pnl.md`](./references/unit-economics-and-pnl.md) for exact schemas and formulas.
- **Provenance & Legal Guard**: Tag every input `[VERIFIED]`, `[ESTIMATED]`, or `[ASSUMED]` (with Bear/Base/Bull spread). Mark draft pricing/SLA/contract terms `NON-BINDING PROPOSAL — requires owner/legal approval`.
- **OSS Sterility**: Zero client names, PII, secrets, or personal file paths in reusable artifacts; honor `.agents/rules/11-*` if present.

## Auto-Activation vs Manual Trigger
- **Auto-Trigger**: Load proactively for business plans, Lean/Business Model Canvas, pricing tiers, unit economics (`ARPU`, `GM`, `CAC`, `LTV`, payback), P&L / cash runway, OKR / North Star / AARRR design, or pre-mortem risk registers.
- **Manual Invoke**: User invokes `/kit-strategy`.
- **Anti-Trigger (Skip)**: Do **NOT** activate for pure coding, bugfixes, refactors, or infra rollouts.

---

## Integrated 2-Track Strategy & Modeling Workflow

### Step 0: Context Boot & Decision Frame
Read `knowledge_refs` (`GEMINI.md` / `AGENTS.md`, `memories.md`, `.agents/rules/11-*`, any prior `/kit-research` ledgers or billing exports). Pin the **decision horizon** (`12–36m`), **currency**, **billing cadence**, and **success/kill thresholds**.

### Track A: Business Planning Architecture
Build only the blocks relevant to the decision (no filler essays):

| Block | Required Elements |
|---|---|
| **Lean / BMC Canvas** | Problem (top 3), ICP Segments, Unique Value Prop, Solution, Channels, Revenue Model, Cost Structure, Key Metrics, Unfair Advantage |
| **JTBD & Positioning** | *"When [situation], I want [motivation], so I can [measurable outcome]"* + explicit **Non-Goals** and status-quo alternative |
| **GTM & Pricing Tiers** | Value metric, Free/Entry/Core/Enterprise gates, acquisition channel economics, sales motion (PLG / inside / enterprise), non-binding disclaimer |
| **OKRs, North Star & AARRR** | 1 **North Star Metric** tied to realized customer value; `2–3` measurable OKRs (baseline -> target -> date); **AARRR** funnel (`Acquisition -> Activation -> Retention -> Referral -> Revenue`) with `Numerator / Denominator` definitions |
| **Pre-Mortem Risk Register** | Assume the plan failed 12 months later — list top `5` failure modes: `\| Risk \| Category \| Likelihood (L/M/H) \| Blast Radius \| Early-Warning Trigger \| Mitigation & Owner \|` |

### Track B: Deterministic Financial Modeling (`S1` — `finance-modeler`)
1. **Assemble Input Assumptions Table**: List every input (`arpu`, `gross_margin`, `monthly_churn_rate`, `cac`, `fixed_opex`, `variable_opex_pct`, growth rates) with its provenance tag (`[VERIFIED]` / `[ESTIMATED]` / `[ASSUMED]`), unit, and Bear/Base/Bull spread (meaningful downside — never cosmetic `±2%` bands).
2. **Execute `business_calc.py` Subcommands**:
   - **`unit-economics`** -> `monthly_gross_profit_per_customer`, `ltv`, `ltv_to_cac_ratio`, **GM-adjusted** `cac_payback_months`, `implied_annual_churn_rate`, and 5-row sensitivity matrix (`churn ±20%`, `cac ±20%`).
   - **`runway-pnl`** -> `1..36` month `bear`, `base`, and `bull` projections reporting `break_even_month`, `runway_months`, `ending_cash`, `min_cash`, `peak_funding_need`, and optional `net_dollar_retention_pct`.
   - **`tam-sam-som`** *(if sizing included)* -> bottom-up market funnel + optional `top_down_delta_pct`.
3. **Structured Outputs (Markdown + CSV-Ready)**:
   - Emit concise **Executive Summary** (`Go / Conditional Go / Pivot / Stop` + exact conditions).
   - Emit **Markdown Comparison Table** (`Bear | Base | Bull` side by side) plus a **CSV block or `<scratch>/financial_model.csv`** for spreadsheet import (exact unrounded or 2-dp columns, explicit currency/unit header).
   - Append `rules/03-analytical-forensics.md` **`### Visible Self-Check` (`1–6`)**.

### Convergence Gate: `business-critic` Audit (`🔴`)
1. Dispatch context-isolated **`TypeName="business-critic"`** (`Model="pro"`, `Effort: High`, read-only, Zero-Fix-On-Audit) with **only**: user goal, raw `business_calc.py` JSON inputs/stdout, Provenance Ledger, Track A canvas/pre-mortem, and Track B outputs.
2. Rework every `BLOCK` finding via the Maker until **`VERDICT: APPROVE`**; note explicitly if pricing/SLA terms await owner/legal sign-off.
3. Reap finished subagents and drain `manage_task` before returning.

---

## Optional Ecosystem Bridges (`0` Cost When Absent)
If connected, read live data directly; otherwise operate seamlessly on local CSV/JSON exports or user-provided figures with **zero errors or forced installs**:

| Bridge | Capability Added | Fallback When Absent |
|---|---|---|
| **Stripe** | Verified MRR, ARPU, churn, refunds, payment fees (`[VERIFIED]`) | User CSV export / manual assumptions (`[ASSUMED]`) |
| **Google Sheets** | Push/pull model tabs, Bear/Base/Bull assumptions, cap tables | Markdown tables + CSV block / file |
| **Looker** | Cohort retention curves, funnel conversion baselines, CAC by channel | Local SQL/CSV export or `[ESTIMATED]` proxy |
| **Databricks** | Large-scale billing/usage telemetry aggregations | Pre-aggregated CSV/JSON inputs |
