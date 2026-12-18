# Client Onboarding, Health Score, QBR, Save Play & Scope-Guard Templates

Companion reference for [`SKILL.md`](../SKILL.md). Enforce `.agents/rules/11-*` (strict tenant confidentiality & PII redaction) and mark all pricing, SLA credit, or renewal drafts **`NON-BINDING PROPOSAL — requires owner/legal approval`**.

---

## 1. 30 / 60 / 90-Day Onboarding & `TTFV` Plan

| Phase | Target Window | Key Milestones | Joint Owner (Vendor / Client) | Exit Verification (`Artifact Over Abstraction`) |
|---|---|---|---|---|
| **Kickoff & Setup** | Days `1–14` | Access, security/SSO, integration config, baseline KPI capture | CSM + Solutions / Client Admin | Live staging/prod connection verified |
| **First Value (`TTFV`)** | Days `15–30` | Primary workflow live for pilot cohort; initial training completed | CSM / Champion | First production outcome logged (`[VERIFIED]`) |
| **Team Adoption** | Days `31–60` | Rollout to target users; workflow coverage `>= X%`; friction triage | CSM / Ops Lead | Weekly active usage meets adoption baseline |
| **Value Proof & Handoff** | Days `61–90` | 90-day ROI readout vs kickoff baseline; transition to QBR cadence | CSM + AE / Exec Sponsor | Signed onboarding sign-off + QBR #1 scheduled |

---

## 2. Account Health Scorecard (`Green | Yellow | Red`)

Score each dimension `1–3` (`3 = Green`, `2 = Yellow`, `1 = Red`). Any single `1` in **Outcome Realization** or **Exec Sponsor Risk** caps overall status at `Yellow` or `Red` regardless of weighted average:

| Dimension | Weight | `Green (3)` Criteria | `Yellow (2)` Criteria | `Red (1)` Criteria | Metric Formula (`Num / Denom`) |
|---|---|---|---|---|---|
| **Adoption & Usage** | `30%` | `>= 75%` licensed seats active weekly | `40–74%` active or declining `>15%` MoM | `< 40%` active or `>14d` dark | `Active Users / Provisioned Seats` |
| **Outcome Realization** | `25%` | Primary KPI ahead of kickoff target | Partial value; key workflow unused | Zero measurable KPI lift | `Realized Outcome / Baseline Target` |
| **Support & Reliability** | `20%` | `0` Sev-1/2 open; CSAT `>= 4.5/5` | Recurring Sev-3 friction; delayed fix | Unresolved Sev-1/2 or SLA breach | `Resolved Tickets / Total + SLA%` |
| **Stakeholder Alignment** | `15%` | Active Champion + quarterly Exec contact | Champion only; Exec unresponsive | Champion departed / sponsor hostile | `Exec Touches / Quarter` |
| **Renewal Runway** | `10%` | `> 90d` or verbal intent + budget confirmed | `60–90d` with unstarted procurement | `< 60d` with unresolved blocker | `Days to Renewal` |

---

## 3. Churn Save Playbook (`Yellow / Red` Escalation)

| Trigger Signal | Primary Hypothesis (`H_k`) | 14-Day Intervention Play | Verification Gate (`Exit to Green/Yellow`) |
|---|---|---|---|
| **Usage drop `>25%` MoM** | Workflow friction or team turnover | Audit inactive cohorts; 30-min re-enablement + workflow simplification | Active usage rebounds `>= X%` for 2 consecutive weeks |
| **Champion departed** | Loss of internal advocacy | Multi-thread to adjacent ops lead + Exec Sponsor value summary (`[VERIFIED]` ROI) | New Champion named + biweekly sync active |
| **Repeated reliability/SLA friction** | Trust deficit blocking renewal | Root-cause incident summary (redacted internals) + owner-approved remediation plan | `0` repeat P1/P2 defects over `30d` window |
| **Budget / procurement pushback** | Perceived ROI < realized cost | Present Value-Realized QBR math + non-binding tier/cadence options | Renewal scope confirmed (`NON-BINDING PROPOSAL` until signed) |

---

## 4. Value-Realized QBR Outline (`45–60 min`)

1. **Executive Summary (`5m`)**: 3 headline outcomes (`[VERIFIED]` numbers) + relationship status.
2. **Goals vs Realized Value (`15m`)**: Scorecard comparing agreed kickoff KPIs against actual `[VERIFIED]` telemetry (`Numerator / Denominator` explicit).
3. **Operational & SLA Review (`10m`)**: Uptime/delivery metrics, resolved friction points, and open support themes (strictly sanitized of internal infra/tenant details).
4. **Adoption & Best-Practice Benchmarks (`10m`)**: Underused features mapped directly to unmet client goals (anonymized industry benchmarks only).
5. **Next-Quarter Mutual Action Plan & Commercial Horizon (`10m`)**: 3 committed actions with owners/dates + optional expansion or renewal timeline (`NON-BINDING PROPOSAL` for unapproved commercial/roadmap items).

---

## 5. Scope-Guard (`IN-SCOPE vs Paid Change Order`)

| Request Type | Classification | Required Action |
|---|---|---|
| Bugfix / regression in contracted feature | **`IN-SCOPE`** | Fix within standard support SLA; track to resolution |
| Standard config / admin Q&A within contracted tier | **`IN-SCOPE`** | Resolve via onboarding/CSM enablement |
| Custom integration, bespoke report, extra seats/volume, or accelerated SLA | **`OUT-OF-SCOPE (Change Order)`** | Acknowledge business goal, scope effort/impact, draft **Change Order / Upsell Option** stamped `NON-BINDING PROPOSAL — requires owner/legal approval` |
| Unverified compliance/legal indemnity or custom SLA credit waiver | **`ESCALATE TO OWNER / LEGAL`** | Never promise on call; capture exact ask and route to legal/owner |
