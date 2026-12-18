---
name: kit-clients
description: "4-phase client retention & QBR workflow: Discovery & 30/60/90 Onboarding (TTFV), Account Health Score (Green/Yellow/Red) & Churn Save Play, Value-Realized QBR, Renewal & Scope-Guard, and confidentiality/business-critic Gate. Auto-Trigger: PROACTIVELY load for client discovery, onboarding, QBR, churn/renewal playbooks, account health, SLA/scope negotiation, or upsell/NRR/NDR; also manual /kit-clients. Anti-Trigger: Skip for pure coding, debugging, or infra."
---

# `/kit-clients` — Client Discovery, Onboarding, QBR & Retention Playbooks

Protect net dollar retention (`NDR`/`NRR`), accelerate Time-to-First-Value (`TTFV`), and govern renewals, SLA discussions, and scope boundaries with rigorous evidence and strict confidentiality.

## Mandatory Operating Guardrails (`🔴`)
- **Rigor & Analytical Self-Check**: Honor `rules/30-domain-business-rigor.md` and `rules/03-analytical-forensics.md` (`### Visible Self-Check` + Hypothesis Ledger §6).
- **Strict Tenant Confidentiality & PII Guard (`🔴`)**: Always honor `.agents/rules/11-*` whenever present. Never leak tenant/client names, internal collection/infra paths, or employee/end-user PII across accounts, decks, or reusable templates.
- **Role Preset & S1 Escalation**: Inject `role_preset: "skills/kit-roles/references/client-success-lead.md"` (`<frontier-model> (Medium)` default; escalate to `<frontier-model> (High)` on **`S1` SLA/renewal terms** such as SLA credits, liability caps, multi-year pricing locks, or NDR/churn financial modeling).
- **Deterministic Retention Math (`business_calc.py`)**: Execute `<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py runway-pnl` (for `net_dollar_retention_pct` / `NDR`) and `unit-economics` (for churn sensitivity and LTV impact) — zero mental arithmetic. Report **gross logo churn** separately from **expansion** so expansion never masks logo attrition.
- **Legal, SLA & Commercial Disclaimer**: Mark all draft SLA credits, renewal pricing schedules, custom deliverables, and roadmap dates **`NON-BINDING PROPOSAL — requires owner/legal approval`**.

## Auto-Activation vs Manual Trigger
- **Auto-Trigger**: Load proactively for client discovery, 30/60/90 onboarding plans, QBR prep, churn/save playbooks, account health scoring, SLA/scope negotiation, or upsell/NRR/NDR analysis.
- **Manual Invoke**: User invokes `/kit-clients`.
- **Anti-Trigger (Skip)**: Do **NOT** activate for pure coding, debugging, refactoring, or infrastructure rollouts.

---

## 4-Phase Client Lifecycle Workflow

### Phase 1: Discovery & 30/60/90 Onboarding Plan (`TTFV`)
Establish measurable adoption milestones before kickoff (load [`references/retention-and-qbr.md`](./references/retention-and-qbr.md) for copy-ready templates):
1. **Local Knowledge Boot (`Step 0`)**: Read `knowledge_refs` (`GEMINI.md` / `AGENTS.md`, `.agents/knowledge/00-INDEX.md`, `.agents/knowledge/memories.md`, `.agents/rules/11-*`) plus scoped discovery notes, SOW/contract summary (PII-scrubbed), and support history.
2. **Client Discovery Brief**: Capture business objectives, primary KPIs, stakeholder map (Sponsor, Day-to-Day Admin, Technical/Security Lead), integration dependencies, and explicit **Definition of Done** for onboarding.
3. **30/60/90-Day Plan (`TTFV`)**:
   - **Days 1–30 (Activation & TTFV)**: Technical setup, permissions/SSO, first live workflow verified (`TTFV` milestone achieved).
   - **Days 31–60 (Adoption & Habit)**: Team enablement, workflow coverage target, initial value baseline measured.
   - **Days 61–90 (Value Proof & Cadence)**: First ROI readout, executive check-in, transition to steady-state QBR cadence.

### Phase 2: Account Health Score (`Green/Yellow/Red`) & Churn Save Play
Detect silent churn early using behavioral telemetry rather than gut feel:
1. **Multi-Signal Health Scorecard (`Green | Yellow | Red`)**: Score Product Usage/Adoption, Outcome Realization, Support/Incident Friction, Stakeholder Engagement, and Commercial/Renewal Runway with explicit `Numerator / Denominator` definitions.
2. **Retention & NDR Modeling (`business_calc.py`)**: Run `runway-pnl` (`net_dollar_retention_pct`) and `unit-economics` (`churn ±20%` sensitivity) on cohort baselines; tag inputs `[VERIFIED]`, `[ESTIMATED]`, or `[ASSUMED]`.
3. **Churn Save Play (`Yellow/Red` Triggered)**: Root-cause diagnose (`Product | Reliability | Adoption | Champion Departure | Budget`), assign 14-day recovery actions with owner + verifiable exit criteria, and track hypotheses in the **Hypothesis Ledger (`03` §6)**.

### Phase 3: Value-Realized QBR, Renewal & Scope-Guard
Turn QBRs into renewal and expansion engines while protecting delivery margins:
1. **Value-Realized QBR Deck Outline**: Lead with realized ROI/outcomes (`[VERIFIED]` usage/ticket/time metrics), SLA/incident transparency (pre-scrubbed), roadmap priorities (non-binding), and joint next-quarter targets.
2. **Renewal & Expansion Playbook**: Start renewal readiness `90` days prior (`T-90` risk check, `T-60` commercial alignment, `T-30` paper/procurement); anchor upsell pitches to verified usage thresholds or adjacent team pain.
3. **Scope-Guard (`IN-SCOPE vs Paid Change Order`)**: Triage every client ask against contracted deliverables; route out-of-scope custom requests through a structured **Change Order / Upsell Brief** stamped `NON-BINDING PROPOSAL — requires owner/legal approval`.
4. **Analytical Self-Check**: Append **`### Visible Self-Check` (`1–6`)** confirming cohort denominators (never dropping churned logos), gross-vs-net retention separation, and observed vs inferred claims.

### Phase 4: Confidentiality, SLA & `business-critic` Gate (`🔴`)
Before sending high-stakes QBRs, save plays, SLA concessions, or renewal proposals:
1. Audit against `.agents/rules/11-*` (zero cross-tenant leaks, zero unredacted PII, zero undisclosed internal stack names) and verify `NON-BINDING PROPOSAL` markers on all commercial/SLA terms.
2. Dispatch context-isolated **`TypeName="business-critic"`** (`Model="pro"`, `Effort: High`, read-only, Zero-Fix-On-Audit) with raw `business_calc.py` outputs, Provenance/Hypothesis Ledgers, and the client artifact.
3. Rework every `BLOCK` finding via the Maker until **`VERDICT: APPROVE`**; reap finished subagents and drain `manage_task` before returning.

---

## Optional Ecosystem Bridges (`0` Cost When Absent)
If connected, pull account telemetry or sync action items directly; when absent, degrade cleanly to CSV/Markdown exports with **zero errors or forced installs**:

| Bridge | Capability Added | Fallback When Absent |
|---|---|---|
| **Zoho CRM** | Account tiers, renewal dates, contract ACV, expansion pipeline | Local account table / CSV export |
| **Bigin** | Renewal pipeline tracking, stakeholder touchpoints, follow-ups | Markdown renewal tracker |
| **Atlassian Teamwork Graph CLI** | Linked Jira escalations, SLA incident history, Confluence onboarding docs | Local support/incident export (`[VERIFIED]`) |
| **Any.do** | Follow-up task lists for 30/60/90 onboarding & save-play owners | Markdown action-item checklist |
| **Google Docs** | Shared QBR memos, 30/60/90 mutual action plans, executive summaries | Markdown deliverable |
| **Google Sheets** | Cohort NDR/NRR trackers, health scorecards, renewal forecasts | Markdown tables + CSV / `business_calc.py` JSON |
