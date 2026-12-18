# Юнит-экономика, формулы P&L, ловушки и схемы `business_calc.py`

Сопутствующий справочник к [`SKILL.md`](../SKILL.md). Каждая ставка и доля на входе в `scripts/business_calc.py` передаётся нормализованной десятичной дробью `0..1` (например, `0.78` = `78%`; рост допускает диапазон `-0.99..5.0`). Неконечные константы (`NaN`, `Infinity`), булевы значения, строки, запрещённые отрицательные числа и нулевые знаменатели завершаются с кодом `1` и JSON-ошибкой в `stderr`.

---

## 1. Канонические формулы

| Метрика | Точная формула | Единицы / конвенция знаков |
|---|---|---|
| **Месячная валовая прибыль / клиент** | `arpu × gross_margin` | Валюта / клиент / месяц |
| **LTV (устойчивый отток > 0)** | `(arpu × gross_margin) ÷ monthly_churn_rate` | Валюта / клиент |
| **LTV (churn = 0, явный горизонт)** | `(arpu × gross_margin) × ltv_horizon_months` | Валюта / клиент (`ltv_horizon_months` обязателен) |
| **Отношение LTV : CAC** | `ltv ÷ cac` | Безразмерный коэффициент (`> 3x` типовая эвристика — зависит от контекста) |
| **Окупаемость CAC (мес.)** | `cac ÷ (arpu × gross_margin)` | Месяцы (**НИКОГДА** не дели на сырой `arpu`!) |
| **Подразумеваемый годовой отток** | `1 - (1 - monthly_churn_rate)^12` | Десятичная доля (`0..1`) |
| **Годовой NDR (`%`)** | `((1 - monthly_churn_rate + monthly_expansion_rate)^12) × 100` | Проценты (`100` = без изменений, `>100` = чистое расширение) |
| **Месячный Net Burn** | `fixed_opex + variable_opex - gross_profit` | Плюс = отток кэша; минус = профицит |
| **Остаток кэша (`m`)** | `cash_balance(m-1) - net_burn(m)` | Валюта (`m = 1..horizon_months`) |
| **Месяц безубыточности** | Первый индекс `m` (с 1), где `net_burn(m) <= 0` | Целое или `null` |
| **Runway (мес.)** | Первый индекс `m` (с 1), где `cash_balance(m) <= 0` | Целое или `null` (кэш остался `> 0` на всём горизонте) |
| **Пиковая потребность в капитале** | `max(0, -min(cash_balance(1..H)))` | Дополнительный кэш сверх `starting_cash` |
| **Bottom-Up TAM / SAM / SOM** | `TAM = accounts × ACV`; `SAM = TAM × sam_share`; `SOM = SAM × som_share` | Годовая валюта |
| **Дельта Top-Down (`%`)** | `((bottom_up_tam - top_down_tam) ÷ top_down_tam) × 100` | `> ±25%` включает флаг `diverges_gt_25pct` |

---

## 2. Типовые ловушки финансового моделирования

| Ловушка | Механизм искажения | Обязательная защита |
|---|---|---|
| **Окупаемость по сырому ARPU** | Расчёт `CAC / ARPU` игнорирует COGS (хостинг, комиссии платежей, поддержку, LLM/API-инференс), занижая срок окупаемости в `2×–5×` при марже `20–50%` | Всегда считай `CAC / (ARPU × gross_margin)` (`business_calc.py` гарантирует это) |
| **Линейный годовой отток** | Приближение `12 × 5% = 60%` вместо сложного процента `1 - (1 - 0.05)^12 = 46.0%` | Используй точное сложение; проверяй `implied_annual_churn_rate` |
| **Expansion скрывает отток логотипов** | NDR `115%` выглядит здоровым, пока отток SMB-аккаунтов съедает базу привлечения | Показывай валовой отток логотипов и expansion отдельно рядом с NDR |
| **Gross Burn вместо Net Burn** | Деление кэша на общий opex игнорирует выручку; инверсия знака прячет сжигание денег | Используй явную формулу `net_burn = fixed_opex + variable_opex - gross_profit` |
| **Смешанный CAC вместо платного** | Подмешивание органики/рефералов в платный CAC маскирует убыточность платных каналов | Помечай blended vs полностью нагруженный платный CAC (включая ФОТ маркетинга/продаж и комиссии) |
| **Бесконечный LTV при нулевом оттоке** | Деление на `churn = 0` в таблицах даёт `#DIV/0!` или произвольные множители | Передавай явный консервативный `ltv_horizon_months` (напр., `24–36` мес.) |
| **Косметические сценарии** | Bear/Base/Bull с разницей `±2%` скрывают реальный операционный риск | Существенно варьируй отток, рост, GM и переменный opex между Bear/Base/Bull |
| **Смешение MRR и ARR** | Передача годового ACV в `unit-economics` `arpu` при месячном оттоке раздувает LTV в `12×` | Держи `arpu`, `churn`, `fixed_opex` и `growth` строго **помесячно**; `tam-sam-som` строго **погодично** |
| **Ошибка выжившего в когортах** | Исключение отвалившихся триалов, возвратов или неоплаченных пилотов из знаменателей | Сверяй точные фильтры `Числитель / Знаменатель` (`03` Проверка #3) |

---

## 3. Точный CLI и JSON-схемы `scripts/business_calc.py`

Вызов (передай `--input <file>` либо опусти / передай `--input -` для stdin):
```bash
<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py <subcommand> --input -
```

### 3.1 `unit-economics`
- **Обязательные поля**: `arpu` (`> 0`), `gross_margin` (`(0, 1]`; `0` даёт ошибку), `monthly_churn_rate` (`[0, 1]`), `cac` (`> 0`).
- **Опциональное поле**: `ltv_horizon_months` (`(0, 600]`, **обязательно при `monthly_churn_rate == 0`**).
- **Ключи вывода**: `subcommand`, `inputs`, `ltv_method` (`steady_state_churn` | `explicit_horizon`), `monthly_gross_profit_per_customer`, `ltv`, `cac`, `ltv_to_cac_ratio`, `cac_payback_months`, `implied_annual_churn_rate`, `sensitivity_matrix` (5 строк: `base`, `churn_minus_20pct`, `churn_plus_20pct`, `cac_minus_20pct`, `cac_plus_20pct`).

```json
{
  "arpu": 120.0,
  "gross_margin": 0.75,
  "monthly_churn_rate": 0.03,
  "cac": 450.0
}
```

### 3.2 `runway-pnl`
- **Обязательные верхнего уровня**: `starting_cash` (`>= 0`), `horizon_months` (целое `1..36`), `starting_monthly_revenue` (`>= 0`), `gross_margin` (`[0, 1]`), `fixed_opex` (`>= 0`), объект `scenarios` со **строгими ключами** `bear`, `base`, `bull`.
- **Опциональные верхнего уровня**: `variable_opex_pct` (`[0, 1]`, по умолчанию `0.0`), `monthly_churn_rate` (`[0, 1]`, по умолчанию `null`), `monthly_expansion_rate` (`[0, 1]`, по умолчанию `0.0`).
- **Ключи сценария**: обязательный `monthly_growth_rate` (`[-0.99, 5.0]`); опциональные переопределения `gross_margin`, `fixed_opex`, `variable_opex_pct`, `monthly_churn_rate`, `monthly_expansion_rate`.
- **Правило прогноза**: месяц 1 применяет `monthly_growth_rate` к `starting_monthly_revenue`.
- **Ключи вывода**: `subcommand`, `horizon_months`, `starting_cash`, `starting_monthly_revenue`, `net_burn_sign_convention`, `scenarios.{bear,base,bull}` (в каждом: `assumptions`, `break_even_month`, `runway_months`, `ending_cash`, `min_cash`, `peak_funding_need`, `net_dollar_retention_pct` (`float` `%` или `null`) и `monthly_projection[]` (`month`, `revenue`, `gross_profit`, `fixed_opex`, `variable_opex`, `net_burn`, `cash_balance`)).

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
- **Обязательные поля**: `target_accounts` (целое `>= 1`), `annual_contract_value` (`> 0`), `sam_share` (`(0, 1]`), `som_share` (`(0, 1]`).
- **Опциональное поле**: `top_down_tam` (`> 0`).
- **Ключи вывода**: `subcommand`, `inputs`, `tam`, `sam`, `som`, `top_down_delta_pct` (`%` или `null`), `top_down_alignment` (`aligned` | `diverges_gt_25pct` | `null`).

```json
{
  "target_accounts": 12000,
  "annual_contract_value": 4800,
  "sam_share": 0.30,
  "som_share": 0.05,
  "top_down_tam": 60000000
}
```
