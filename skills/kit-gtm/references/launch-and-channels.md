# GTM Launch, Channels, MEDDPICC & Experiment Checklists

Companion reference for [`SKILL.md`](../SKILL.md). Redact all personal PII, customer account identifiers, and internal confidential details (`.agents/rules/11-*` when present). Stamp commercial offers and discount schedules **`NON-BINDING PROPOSAL — requires owner/legal approval`**.

---

## 1. ICP Tiering Matrix Template

| Attribute | Tier 1 (Primary Bullseye) | Tier 2 (Secondary Expansion) | Non-ICP (Explicit Disqualify) |
|---|---|---|---|
| **Company Profile & Scale** | Headcount, revenue, industry/vertical | Adjacent vertical or mid-fit scale | Outside compliance/tech/budget floor |
| **Trigger Event** | Regulatory deadline, audit, tool sunset, hiring spike | Moderate pain / seasonal review | Curiosity only, zero urgency |
| **Buying Committee** | Champion + Economic Buyer + Legal/Security | Single buyer / founder | No budget authority |
| **Realized ACV & GM (`[TAG]`)** | `$X/yr`, `GM >= Y%` | `$Z/yr` | Below CAC payback floor |
| **Expected Sales Cycle** | `N` weeks/months | `M` weeks/months | Undefined / >12m for low ACV |

---

## 2. Messaging Pyramid & Battlecard Template

```markdown
- **Category & Anchor**: [Product] for [Tier 1 ICP]
- **Core Positioning**: For [ICP] struggling with [pain], [Product] delivers [quantified outcome] via [unique mechanism], unlike [status quo / competitor].
- **Pillar 1 (Speed / Cost)**: [Claim] — Proof: `[VERIFIED]` benchmark / redacted case metric
- **Pillar 2 (Risk / Compliance)**: [Claim] — Proof: `[VERIFIED]` control / architecture fact
- **Pillar 3 (Integration / Ops)**: [Claim] — Proof: `[VERIFIED]` workflow / time saved
- **Top 3 Objections -> Evidence-Backed Responses**:
  1. *"We already use [Status Quo]"* -> Quantify hidden manual/risk cost without disparaging unverified claims.
  2. *"Security / Compliance concern"* -> Cite verified controls (mark SLA/legal terms `NON-BINDING PROPOSAL`).
  3. *"Budget / Timing"* -> Anchor against GM-adjusted ROI or pilot milestone (subject to owner approval).
```

---

## 3. Channel Experiment & ICE/RICE Scorecard

| Exp ID | Channel & Motion | Hypothesis (`H_k`) | ICE / RICE | Max Spend & Timebox | Success Metric (`Num / Denom`) | Kill Trigger | Status |
|---|---|---|---|---|---|---|---|
| `EXP-1` | Outbound / Warm Intro | ... | `I*C*E` | `$X` / `14d` | `SQLs / Accounts Contacted` | `< Y%` reply after `N` accounts | `PLANNED` |
| `EXP-2` | Search / High-Intent Content | ... | `...` | `$X` / `30d` | `Paid CAC / GM-GP` | `Payback > M mos` | `PLANNED` |

*Checklist*:
- [ ] Paid CAC calculated fully-loaded (media + tooling + allocated SDR/AE time), never ad-spend-only.
- [ ] Conversion assumptions tagged `[VERIFIED]`, `[ESTIMATED]`, or `[ASSUMED]` (Bear/Base/Bull).
- [ ] Every experiment maps to a `Hypothesis Ledger` row (`CONFIRMED | FALSIFIED | INCONCLUSIVE`).

---

## 4. Pipeline Stage Gates & `MEDDPICC` Checklist

### Stage Progression (`Lead -> MQL -> SQL -> Closed-Won`)
| Stage | Mandatory Verifiable Exit Gate | Disqualification / Stall Rule |
|---|---|---|
| **Lead** | Matches Tier 1/2 firmographic filters; valid contact route | Non-ICP domain or unverified bounce |
| **MQL** | Explicit high-intent action (demo request, pricing eval, qualified reply) | Newsletter download alone does NOT qualify |
| **SQL** | Discovery call completed; confirmed pain, timeline, and Economic Buyer path | Unconfirmed problem or >90d dark |
| **Closed-Won** | Signed agreement + approved commercial terms + onboarding handoff | Verbal "yes" without legal/paper sign-off stays in `Commit` |

### `MEDDPICC` Deal Inspection Checklist
- [ ] **M — Metrics**: Buyer-validated quantified baseline and target outcome.
- [ ] **E — Economic Buyer**: Direct access or verified sign-off path to budget owner.
- [ ] **D — Decision Criteria**: Technical, commercial, and compliance scorecard confirmed.
- [ ] **D — Decision Process**: Exact approval sequence and target dates mapped.
- [ ] **P — Paper Process**: Security review, DPA/MSA redlines, and procurement lead time priced into close date.
- [ ] **I — Identify Pain**: Explicit cost of inaction vs status quo.
- [ ] **C — Champion**: Internal advocate with influence who actively sells internally.
- [ ] **C — Competition**: Direct rivals + "do nothing" threat assessed.

---

## 5. Outbound Sequence & 4-Week Launch Checklist

### Compliant Outreach Cadence (5-Touch Example)
1. **Day 1 (Relevance Hook)**: Trigger-based observation + 1-sentence outcome question (zero generic hype).
2. **Day 4 (Proof Point)**: Redacted peer outcome or diagnostic benchmark (`[VERIFIED]`).
3. **Day 8 (Risk / Cost Reframe)**: Short contrast vs status-quo manual cost.
4. **Day 12 (Multi-Thread / Asset)**: Useful checklist or teardown relevant to secondary stakeholder.
5. **Day 17 (Clean Breakup)**: Permission-based close loop (`"Pause outreach if not a priority this quarter"`).

### 4-Week Launch Readiness Checklist
- [ ] **Week 1 — Foundation**: ICP/messaging locked, tracking UTM/CRM stages configured, privacy/opt-out compliance verified.
- [ ] **Week 2 — Enablement**: One-pager, objection battlecard, demo script, and `NON-BINDING PROPOSAL` pricing sheet ready.
- [ ] **Week 3 — Soft Launch (`EXP-1/2`)**: Controlled cohort launch (`20–50` Tier 1 accounts or bounded ad cap); daily funnel hygiene check.
- [ ] **Week 4 — Telemetry & Critic Review**: Reconcile actual `Lead -> MQL -> SQL` rates via `business_calc.py`, update `Hypothesis Ledger`, cut losing channels, scale winners.
