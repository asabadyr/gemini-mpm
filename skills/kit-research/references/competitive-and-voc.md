# Competitive, Pricing, TAM & VoC Reference Templates

Companion guide for [`SKILL.md`](../SKILL.md). Keep all external quotes redacted of personal PII and honor `.agents/rules/11-*` when present.

---

## 1. Competitor Matrix Template

Include direct rivals, indirect substitutes, and the **status quo** (spreadsheets, manual agencies, in-house scripts):

| Dimension | Competitor A | Competitor B | Substitute / Status Quo | Our Offer |
|---|---|---|---|---|
| **Positioning & ICP** | ... | ... | ... | ... |
| **Core Job-to-be-Done** | ... | ... | ... | ... |
| **Key Differentiators** | ... | ... | ... | ... |
| **Known Gaps / Weaknesses** | ... | ... | ... | ... |
| **Primary Distribution / GTM** | PLG / Sales-led / Partner | ... | Internal / Manual | ... |
| **Entry Price & Billing Unit** | `$X / seat / mo` `[VERIFIED]` | ... | Labor hrs `[ESTIMATED]` | ... |
| **Target Segment Fit** | SMB / Mid / Enterprise | ... | ... | ... |
| **Win / Loss Trigger** | Why buyers pick / leave | ... | ... | ... |
| **Source URL & Date** | `<primary URL> (YYYY-MM-DD)` | ... | ... | Internal spec |

*Rules*: Flag secondary summaries (G2/review roundups) as secondary; verify pricing and technical limits on official docs/pricing pages and run a changelog/product-evolution check (releases, API v1→v2 migrations, rebrands, shutdowns). Mark stale sources by 3-tier freshness (`>3m` live pricing/features/APIs, `>12m` benchmarks/SaaS stats, `>24m` macro).

---

## 2. Pricing Teardown Dimensions

Audit **every** structural lever — headline list price hides effective realized ACV:

| Lever | What to Capture | Red Flag / Bias Trap |
|---|---|---|
| **Value Metric** | Per seat, active user, API call, volume tier, flat workspace, % of GMV | Comparing seat-based list price directly against usage-based effective spend |
| **Tier Ladder** | Free, Starter, Pro, Business, Enterprise feature gates | Missing mandatory security/compliance gate (SSO/SOC2/audit logs) in mid tier |
| **Trial / Entry Friction** | Free-forever vs 14-day trial vs credit-card gate vs "Book Demo" | Assuming list price applies when enterprise quotes carry `20–40%` discounting |
| **Billing Cadence** | Monthly vs annual prepay discount (`%`), multi-year lock-in | Comparing competitor annual-billed monthly equivalent to our monthly list price |
| **Overage & Add-Ons** | Onboarding fees, implementation, extra seats, storage, premium support, API quotas | Omitting compulsory setup fees or platform base fees from total cost of ownership |
| **Switching Costs** | Data export lock-in, contract auto-renewal notice, integration migration effort | Underestimating migration cost when pitching a replacement wedge |

---

## 3. Bottom-Up vs Top-Down TAM/SAM/SOM Checklist

Run deterministic math via:
```bash
<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py tam-sam-som --input -
```

### Checklist
- [ ] **Account Universe (`target_accounts`)**: Derived from verifiable registry, census, NAICS/SIC, marketplace listing, or firmographic filter — NOT "all global SMBs" without ICP filtering.
- [ ] **Realized ACV (`annual_contract_value`)**: Anchored to verified willingness-to-pay, competitive median, or live closed-won billing exports (net of typical discounts, NOT aspirational enterprise list price).
- [ ] **SAM Share (`sam_share`, `0..1`)**: Filters out unsupported geographies, languages, compliance blockers, and mismatched tech stacks. State every exclusion formula explicitly (`[ESTIMATED]`).
- [ ] **SOM Share (`som_share`, `0..1`)**: Realistic 3–5 year capturable share given current GTM capacity, sales cycle, and incumbent lock-in — justify explicitly (never default blindly to "1% of China/US").
- [ ] **Top-Down Reconciliation (`top_down_tam`)**: Pass a credible external market report figure when available. If `top_down_alignment == "diverges_gt_25pct"`:
  1. Check scope boundaries (software only vs services + hardware; global vs regional; consumer vs B2B).
  2. Check year/currency normalization (2024 vs 2026 forecast; EUR vs USD).
  3. Record both figures + exact scope delta in the **Contradiction Log** — never split the difference silently.
- [ ] **Unit Check**: Confirm `target_accounts × annual_contract_value` matches annual (not monthly) currency units across TAM, SAM, SOM, and `top_down_tam`.

---

## 4. VoC (Voice-of-Customer) Theme Clustering

Turn qualitative reviews, interviews, and tickets into falsifiable product/positioning evidence:

| Step | Execution Standard |
|---|---|
| **1. Balanced Sampling** | Record source counts, platform mix (reviews, forums, support, lost deals), and recency window (prefer last `12m`). Weight verified paying users separately from anonymous complaints |
| **2. PII Redaction** | Strip personal names, handles, emails, phone numbers, and identifiable account names before quoting or storing summaries |
| **3. Verbatim Tagging** | Map each redacted quote to one **JTBD Stage** (`Trigger -> Search -> Eval -> Onboarding -> Daily Use -> Renewal/Churn`) + **Sentiment** (`Pos | Neg | Neutral`) + **Tag** (`Pricing | Reliability | UX | Missing Feature | Support | Migration`) |
| **4. Frequency & Severity** | Count unique sources per cluster (`n / N` — denominator explicit per `03` Check #3!). Distinguish *annoying minor nit* (`high freq, low churn`) from *deal-breaker* (`low freq, high churn/lost deal`) |
| **5. Gap Classification** | Label each top cluster as **Product Gap** (capability absent), **Reliability/Service Gap**, or **Messaging/Packaging Gap** (capability exists but buyers miss or distrust it) |
| **6. Counter-Evidence Check** | Actively sample `5-star` reviews of competitors and churned customers of our own product to avoid confirmation bias |

### VoC Cluster Summary Table
| Cluster Theme | Unique Mentions (`n/N`) | JTBD Stage | Gap Type | Redacted Representative Signal | Source Mix & Recency |
|---|---|---|---|---|---|
| ... | `X / Y` | ... | Product / Messaging / Pricing / Reliability | `"..."` | e.g., `8 reviews, 4 lost deals (2026)` |
