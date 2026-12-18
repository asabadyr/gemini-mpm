---
name: kit-gtm
description: "4-phase Go-To-Market, pipeline & revenue growth workflow: ICP Tiering & Positioning, Channel Mix + CAC/LTV Guardrails + ICE/RICE Experiments, Outbound/Inbound Pipeline (MEDDPICC/BANT, Lead->MQL->SQL->Closed-Won), and adversarial business-critic Gate. Auto-Trigger: PROACTIVELY load for GTM, ICP/positioning, outbound/inbound pipeline, sales/leads, channel strategy, or launch campaigns; also manual /kit-gtm. Anti-Trigger: Skip for pure coding, debugging, or infra."
---

# `/kit-gtm` — Go-To-Market, Channel Strategy & Revenue Pipeline

Turn ICP hypotheses, channel bets, and sales motions into unit-economics-grounded GTM execution, structured pipeline qualification, and `business-critic`-verified commercial plans.

## Mandatory Operating Guardrails (`🔴`)
- **Rigor & Analytical Self-Check**: Honor `rules/30-domain-business-rigor.md` and `rules/03-analytical-forensics.md` (`### Visible Self-Check` + Hypothesis Ledger §6) on every deliverable.
- **Role Preset & S1 Escalation**: Inject `role_preset: "skills/kit-roles/references/gtm-growth-strategist.md"` (`<frontier-model> (Medium)` default; escalate to `<frontier-model> (High)` on **`S1` pricing/commercial risk** such as non-standard discounts, tier repricing, or binding commercial offers).
- **Deterministic GTM Math (`business_calc.py`)**: Execute `<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py unit-economics` and `tam-sam-som` for all CAC payback, LTV:CAC, channel conversion, and segment sizing calculations — zero mental arithmetic.
- **Provenance Tags**: Tag every conversion rate, CPC/CPM, ACV, and pipeline target as **`[VERIFIED]`** (CRM/ad export + date), **`[ESTIMATED]`** (formula + proxy), or **`[ASSUMED]`** (rationale + Bear/Base/Bull spread).
- **PII, Confidentiality & Commercial Guard**: Honor `.agents/rules/11-*` if present; redact prospect/customer PII (names, emails, phones, deal notes) from reusable templates and shared reports. Mark all draft pricing, commercial offers, promo discounts, and partner terms **`NON-BINDING PROPOSAL — requires owner/legal approval`**.

## Auto-Activation vs Manual Trigger
- **Auto-Trigger**: Load proactively for GTM planning, ICP/positioning, outbound/inbound pipeline design, lead qualification, sales playbooks, channel strategy, or product launch campaigns.
- **Manual Invoke**: User invokes `/kit-gtm`.
- **Anti-Trigger (Skip)**: Do **NOT** activate for pure coding, debugging, refactoring, CI/CD, or infrastructure tasks.

---

## 4-Phase GTM & Sales Workflow

### Phase 1: ICP Tiering & Positioning Frame
Anchor target buyers and messaging before spending channel budget (load [`references/launch-and-channels.md`](./references/launch-and-channels.md) for templates and checklists):
1. **Local Knowledge Boot (`Step 0`)**: Read `knowledge_refs` (`GEMINI.md` / `AGENTS.md`, `.agents/knowledge/00-INDEX.md`, `.agents/knowledge/memories.md`, `.agents/rules/11-*`), prior `/kit-research` / `/kit-strategy` ledgers, and any anonymized CRM win/loss exports.
2. **ICP Tiering (`Tier 1 | Tier 2 | Non-ICP`)**: Define firmographics/technographics, buying committee (Champion, Economic Buyer, Technical/Security Gatekeeper), trigger events, realized ACV, and explicit **Disqualification Criteria**.
3. **Positioning & Messaging Pyramid**: Anchor `For [ICP] who [urgent pain], [Product] is a [category] that [measurable outcome], unlike [status quo / rival]` plus top 3 proof points and objection-handling pairs.

### Phase 2: Channel Mix, CAC/LTV Guardrails & ICE/RICE Experiments
Tie acquisition channels directly to gross-margin-adjusted payback:
1. **Deterministic Guardrails (`business_calc.py`)**: Run `unit-economics` (with GM-adjusted `cac_payback_months = cac / (arpu * gross_margin)`) and `tam-sam-som` per ICP tier; separate **blended CAC** from **fully-loaded paid CAC** (ad spend + SDR/AE + tooling + agency fees).
2. **Channel Mix & Funnel Budgets**: Allocate primary (`1–2` core) and experimental (`1` test) channels across Inbound/Content, Outbound, Partner/Referral, and PLG/Self-Serve with explicit **Kill Thresholds** (max CAC, max payback months, min SQL rate).
3. **ICE / RICE Experiment Backlog**: Rank launch and growth bets by `Impact`, `Confidence`, `Ease` (or `Reach × Impact × Confidence ÷ Effort`), defining sample size, duration, success threshold, and falsification criteria per hypothesis.

### Phase 3: Outbound/Inbound Pipeline & Qualification (`MEDDPICC` / `BANT`)
Operationalize repeatable revenue conversion without unverified pipeline inflation:
1. **Stage Definitions & Exit Criteria (`Lead -> MQL -> SQL -> Closed-Won`)**: Define verifiable buyer actions required to advance each stage (never count unengaged leads or vanity MQLs as pipeline).
2. **Qualification Framework (`MEDDPICC` / `BANT`)**:
   - **Enterprise / Mid-Market (`MEDDPICC`)**: Metrics, Economic Buyer, Decision Criteria, Decision Process, Paper Process (InfoSec/Legal), Identify Pain, Champion, Competition.
   - **SMB / High-Velocity (`BANT`)**: Budget, Authority, Need, Timeline.
3. **Launch Cadence & Commercial Hygiene**: Map the 4-week launch timeline, outreach sequence touchpoints, and discovery call script; stamp any discount tiers or commercial packages `NON-BINDING PROPOSAL — requires owner/legal approval`.
4. **Evidence Ledgers**: Emit **Hypothesis Ledger (`03` §6)** (`H1..Hn`: `CONFIRMED | FALSIFIED | INCONCLUSIVE`) and **`### Visible Self-Check` (`1–6`)** separating observed baseline rates from assumed conversion lifts.

### Phase 4: Adversarial `business-critic` Gate (`🔴`)
Before committing launch spend, repricing promos, or executive GTM targets:
1. Dispatch context-isolated **`TypeName="business-critic"`** (`Model="pro"`, `Effort: High`, strict read-only, Zero-Fix-On-Audit).
2. Pass **only** the GTM objective, raw `business_calc.py` inputs/stdout, Provenance/Hypothesis Ledgers, and draft GTM plan (strip persuasive sales narrative).
3. Rework every `BLOCK` finding via the Maker until **`VERDICT: APPROVE`**; reap finished subagents and drain `manage_task` before returning.

---

## Optional Ecosystem Bridges (`0` Cost When Absent)
If connected, read/sync live funnel context directly; when absent, operate cleanly on CSV/Markdown exports with **zero errors or forced installs**:

| Bridge | Capability Added | Fallback When Absent |
|---|---|---|
| **Zoho CRM** | Live lead/deal stages, win/loss reasons, cycle time (`[VERIFIED]`) | Anonymized CSV export or `[ASSUMED]` Bear/Base/Bull funnel |
| **Bigin** | SMB pipeline stages, contact tags, follow-up cadence | Markdown pipeline table + local CSV export |
| **HubSpot** | MQL/SQL conversion cohorts, campaign attribution, email sequences | Local funnel export + `business_calc.py` modeling |
| **Canva** | Sales one-pagers, launch decks, ad creative briefs | Structured Markdown messaging brief & slide outline |
| **Google Docs** | Collaborative launch briefs, battlecards, call scripts | Markdown deliverable + copy-ready sections |
| **Google Sheets** | Channel budget trackers, ICE/RICE backlog, funnel calculators | Markdown tables + CSV block / `<scratch>/gtm_funnel.csv` |
