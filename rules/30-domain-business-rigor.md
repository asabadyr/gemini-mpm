---
trigger: model_decision
description: "Activate when performing market research, competitive teardowns, financial modeling, unit economics, pricing, business planning, GTM, sales, or client success analysis."
---

# Business, Strategy & Financial Rigor Protocol (`30`)

## 1. Evidence Provenance Tags (`🔴`)
Zero invented market sizes, competitor prices, growth rates, or conversion benchmarks. Tag **every** non-trivial numeric claim and strategic premise:

| Tag | Required Proof | Allowed Usage |
|---|---|---|
| **`[VERIFIED]`** | Primary source URL + publication/access date, live billing/CRM export, or verbatim tool output | Baseline facts, pricing tables, historical metrics, regulatory constraints |
| **`[ESTIMATED]`** | Explicit formula, denominator, and proxy source (`proxy × factor = estimate`) | Bottom-up sizing, blended benchmarks, indirect competitor revenue/traffic |
| **`[ASSUMED]`** | Written rationale + **Bear / Base / Bull** sensitivity range | Forward projections, target conversion/churn, launch timelines, pricing elasticity |

- If a figure lacks a source, formula, or explicit Bear/Base/Bull assumption, label it `UNKNOWN — requires validation` and stop treating it as fact.
- Enforce volatility-based freshness windows (flag older data explicitly as stale):

| Data Volatility Tier | Window | Applies To & Required Check |
|---|---|---|
| **Live / `<=3m`** | `<=3m` | External APIs, SDKs, platform policies/DRM, pricing pages, current product feature sets & changelogs (always check live/latest release notes, shutdowns, rebrands, migrations; flag `>3m` unverified stale) |
| **`<=6–12m`** | `<=6–12m` | Statistical benchmarks, SaaS/conversion/churn metrics, regulatory updates (flag `>12m` stale) |
| **`<=24m`** | `<=24m` | Macro / multi-year industry reports (flag `>24m` stale; check for newer editions) |

## 2. Deterministic Math & Analytical Self-Check (`🔴`)
Never perform mental arithmetic for financial models, unit economics, pricing tiers, or market sizing.

| Requirement | Rule |
|---|---|
| **Calculator Execution** | Run `<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py` (`unit-economics`, `runway-pnl`, `tam-sam-som`) or stdlib Python scripts via `run_command` and cite stdout verbatim |
| **Normalized Rates** | Pass rates/shares as `0..1` floats (`0.75` = 75%); never mix `%` integers and decimal ratios |
| **Canonical Formulas** | **CAC Payback** = `CAC ÷ (ARPU × Gross Margin)` (NEVER divide by raw ARPU!). **Annual Churn** = `1 - (1 - monthly_churn)^12`. **Net Burn** = `fixed_opex + variable_opex - gross_profit` |
| **Zero-Denominator Guard** | Handle `churn = 0` via explicit `ltv_horizon_months`; reject `gross_margin = 0` or `CAC = 0` ratios instead of printing `∞` |
| **6-Point Visible Self-Check** | Append `rules/03-analytical-forensics.md` `### Visible Self-Check` (units/currency, time-series weighting, `Numerator/Denominator` survival filters, control baseline, artifact over abstraction, falsification) |

## 3. Cross-Source Synthesis & Contradiction Tracking (`🟡`)
- **Read Bodies, Not Headlines**: Never cite search snippets, SEO roundups, or press-release summaries without opening the primary source page, pricing doc, filing, or raw export.
- **Explicit Conflict Table**: When two credible sources disagree (e.g., top-down analyst TAM vs bottom-up calculation `>25%` delta, or conflicting competitor pricing), publish both figures with dates, methodology differences, and confidence — never average silently.
- **Product Evolution & Changelog Check**: When analyzing any product, competitor, or platform, check recent changelogs/releases, major version migrations (e.g., API v1→v2), deprecations, pricing shifts, acquisitions, or shutdowns — never describe a product as it existed in training weights (tag live checks `[Verified Live YYYY-MM-DD]`; offline `TypeName="research"` emits `LIVE_CHECK_REQUIRED`; unverified tagged `UNKNOWN`).
- **Hypothesis Ledger (`03` §6)**: Track multi-step market/GTM/pricing hypotheses (`H1..Hn`: Prediction, Evidence, Status `CONFIRMED | FALSIFIED | INCONCLUSIVE`). Obey the **Non-Resurrection Rule**: never revive a `FALSIFIED` hypothesis without citing new disconfirming evidence.

## 4. Confidentiality, PII & Legal/SLA Guard (`🔴`)
| Boundary | Enforcement |
|---|---|
| **Project Confidentiality (`11-*`)** | Honor `.agents/rules/11-*` whenever present: zero tenant/client names, internal collection paths, or non-public vendor identifiers in external deliverables |
| **Customer & Employee PII** | Redact personal names, emails, phone numbers, raw contracts, and account-level billing records from VoC quotes, decks, and shared reports |
| **Legal, SLA & Pricing Promises** | Never issue unapproved binding legal interpretations, custom SLA uptime guarantees, liability caps, roadmap delivery dates, or non-standard discounts — mark drafts as `NON-BINDING PROPOSAL — requires owner/legal approval` |

## 5. Asymmetric Verification (`business-critic`) (`🔴`)
- **S1 Financial/Risk Math Escalation (`02` §4)**: Financial models, pricing changes, runway/funding asks, and commercial risk analyses trigger **`S1` upfront escalation** (`<frontier-model> (High)` for both `finance-modeler` and reviewer).
- **Mandatory Gate**: Before finalizing high-stakes strategy plans, pricing matrices, financial projections, market-sizing reports, or client-facing proposals, invoke context-isolated **`TypeName="business-critic"`** (`Model="pro"`, `Effort: High`, strict read-only, Zero-Fix-On-Audit).
- Strip persuasive narrative drafts when handing off to `business-critic`; supply only the prompt, raw `business_calc.py` / source outputs, Provenance Ledger, and deliverable artifact. Resolve every `BLOCK` finding via Maker rework until `VERDICT: APPROVE`.
