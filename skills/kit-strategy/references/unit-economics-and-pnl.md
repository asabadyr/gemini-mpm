# Unit Economics, P&L Formulas, Pitfalls & `business_calc.py` Schemas

Companion reference for [`SKILL.md`](../SKILL.md). Every rate/share input to `scripts/business_calc.py` is a normalized `0..1` decimal float (e.g., `0.78` = `78%`; growth may range `-0.99..5.0`). Non-finite constants (`NaN`, `Infinity`), booleans, strings, negatives where forbidden, and zero denominators exit `1` with JSON error on `stderr`.

---

## 1. Canonical Formulas

| Metric | Exact Formula | Unit / Sign Convention |
|---|---|---|
| **Monthly Gross Profit / Customer** | `arpu × gross_margin` | Currency / customer / month |
| **LTV (steady-state churn > 0)** | `(arpu × gross_margin) ÷ monthly_churn_rate` | Currency / customer |
| **LTV (churn = 0, explicit horizon)** | `(arpu × gross_margin) × ltv_horizon_months` | Currency / customer (`ltv_horizon_months` required) |
| **LTV : CAC Ratio** | `ltv ÷ cac` | Unitless multiple (`> 3x` typical heuristic — context-dependent) |
| **CAC Payback (Months)** | `cac ÷ (arpu × gross_margin)` | Months (**NEVER** divide by raw `arpu`!) |
| **Implied Annual Churn** | `1 - (1 - monthly_churn_rate)^12` | Decimal ratio (`0..1`) |
| **Annualized NDR (`%`)** | `((1 - monthly_churn_rate + monthly_expansion_rate)^12) × 100` | Percentage (`100` = flat, `>100` = net expansion) |
| **Monthly Net Burn** | `fixed_opex + variable_opex - gross_profit` | Positive = cash outflow; Negative = cash surplus |
| **Cash Balance (`m`)** | `cash_balance(m-1) - net_burn(m)` | Currency (`m = 1..horizon_months`) |
| **Break-Even Month** | First 1-indexed `m` where `net_burn(m) <= 0` | Integer or `null` |
| **Runway Months** | First 1-indexed `m` where `cash_balance(m) <= 0` | Integer or `null` (cash stayed `> 0` across horizon) |
| **Peak Funding Need** | `max(0, -min(cash_balance(1..H)))` | Additional cash required above `starting_cash` |
| **Bottom-Up TAM / SAM / SOM** | `TAM = accounts × ACV`; `SAM = TAM × sam_share`; `SOM = SAM × som_share` | Annual currency |
| **Top-Down Delta (`%`)** | `((bottom_up_tam - top_down_tam) ÷ top_down_tam) × 100` | `> ±25%` triggers `diverges_gt_25pct` flag |

---

## 2. Canonical Financial Modeling Pitfalls

| Pitfall | Failure Mode | Required Guard |
|---|---|---|
| **Raw ARPU Payback** | Computing `CAC / ARPU` ignores COGS (hosting, payment fees, support, LLM/API inference), understating payback by `2×–5×` at `20–50%` GM | Always compute `CAC / (ARPU × gross_margin)` (`business_calc.py` enforces this) |
| **Linear Annual Churn** | Approximating `12 × 5% = 60%` instead of compounding `1 - (1 - 0.05)^12 = 46.0%` | Use exact compounding; inspect `implied_annual_churn_rate` |
| **Expansion Masking Logo Churn** | `115%` NDR looks healthy while SMB logo churn eats the acquisition pool | Report gross logo churn and expansion separately alongside NDR |
| **Gross Burn vs Net Burn** | Dividing cash by total opex ignores revenue; or inverting sign hides cash depletion | Use explicit `net_burn = fixed_opex + variable_opex - gross_profit` |
| **Blended vs Paid CAC** | Hiding organic/referral signups inside paid CAC conceals marginal channel unprofitability | Tag blended vs fully-loaded paid CAC (include sales/marketing salaries & commissions) |
| **Infinite LTV at Zero Churn** | Dividing by `churn = 0` in spreadsheets yields `#DIV/0!` or arbitrary magic multiples | Pass explicit conservative `ltv_horizon_months` (e.g., `24–36` months) |
| **Cosmetic Scenarios** | Bear/Base/Bull differing by `±2%` hides real operating risk | Stress churn, growth, GM, and variable opex materially across Bear/Base/Bull |
| **MRR vs ARR Mixing** | Passing annual ACV into `unit-economics` `arpu` with monthly churn inflates LTV by `12×` | Keep `arpu`, `churn`, `fixed_opex`, and `growth` strictly **monthly**; `tam-sam-som` strictly **annual** |
| **Cohort Survivorship Bias** | Excluding churned trials, refunded accounts, or unpaid pilots from denominators | Reconcile exact `Numerator / Denominator` filters (`03` Check #3) |

---

## 3. Exact `scripts/business_calc.py` CLI & JSON Schemas

Invocation (pass `--input <file>` or omit / pass `--input -` for stdin):
```bash
<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py <subcommand> --input -
```

### 3.1 `unit-economics`
- **Required**: `arpu` (`> 0`), `gross_margin` (`(0, 1]`; `0` errors), `monthly_churn_rate` (`[0, 1]`), `cac` (`> 0`).
- **Optional**: `ltv_horizon_months` (`(0, 600]`, **required if `monthly_churn_rate == 0`**).
- **Output keys**: `subcommand`, `inputs`, `ltv_method` (`steady_state_churn` | `explicit_horizon`), `monthly_gross_profit_per_customer`, `ltv`, `cac`, `ltv_to_cac_ratio`, `cac_payback_months`, `implied_annual_churn_rate`, `sensitivity_matrix` (5 rows: `base`, `churn_minus_20pct`, `churn_plus_20pct`, `cac_minus_20pct`, `cac_plus_20pct`).

```json
{
  "arpu": 120.0,
  "gross_margin": 0.75,
  "monthly_churn_rate": 0.03,
  "cac": 450.0
}
```

### 3.2 `runway-pnl`
- **Required top-level**: `starting_cash` (`>= 0`), `horizon_months` (integer `1..36`), `starting_monthly_revenue` (`>= 0`), `gross_margin` (`[0, 1]`), `fixed_opex` (`>= 0`), `scenarios` object containing **exact keys** `bear`, `base`, `bull`.
- **Optional top-level**: `variable_opex_pct` (`[0, 1]`, default `0.0`), `monthly_churn_rate` (`[0, 1]`, default `null`), `monthly_expansion_rate` (`[0, 1]`, default `0.0`).
- **Per-scenario keys**: required `monthly_growth_rate` (`[-0.99, 5.0]`); optional overrides for `gross_margin`, `fixed_opex`, `variable_opex_pct`, `monthly_churn_rate`, `monthly_expansion_rate`.
- **Projection rule**: Month 1 applies `monthly_growth_rate` to `starting_monthly_revenue`.
- **Output keys**: `subcommand`, `horizon_months`, `starting_cash`, `starting_monthly_revenue`, `net_burn_sign_convention`, `scenarios.{bear,base,bull}` each containing `assumptions`, `break_even_month`, `runway_months`, `ending_cash`, `min_cash`, `peak_funding_need`, `net_dollar_retention_pct` (`float` `%` or `null`), and `monthly_projection[]` (`month`, `revenue`, `gross_profit`, `fixed_opex`, `variable_opex`, `net_burn`, `cash_balance`).

```json
{
  "starting_cash": 250000,
  "horizon_months": 12,
  "starting_monthly_revenue": 25000,
  "gross_margin": 0.75,
  "fixed_opex": 40000,
  "variable_opex_pct": 0.10,
  "monthly_churn_rate": 0.03,
  "monthly_expansion_rate": 0.04,
  "scenarios": {
    "bear": { "monthly_growth_rate": 0.02, "monthly_churn_rate": 0.05, "monthly_expansion_rate": 0.01 },
    "base": { "monthly_growth_rate": 0.08 },
    "bull": { "monthly_growth_rate": 0.15, "variable_opex_pct": 0.08 }
  }
}
```

### 3.3 `tam-sam-som`
- **Required**: `target_accounts` (integer `>= 1`), `annual_contract_value` (`> 0`), `sam_share` (`(0, 1]`), `som_share` (`(0, 1]`).
- **Optional**: `top_down_tam` (`> 0`).
- **Output keys**: `subcommand`, `inputs`, `tam`, `sam`, `som`, `top_down_delta_pct` (`%` or `null`), `top_down_alignment` (`aligned` | `diverges_gt_25pct` | `null`).

```json
{
  "target_accounts": 12000,
  "annual_contract_value": 4800,
  "sam_share": 0.30,
  "som_share": 0.05,
  "top_down_tam": 60000000
}
```
