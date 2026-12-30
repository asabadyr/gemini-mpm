# Трек 7: Бизнес-кампании, рынок, финансы, GTM и работа с клиентами (`kit-orchestration`)

Сквозной оркестрационный плейбук для неинженерных и гибридных бизнес-кампаний, объединяющий `/kit-research`, `/kit-strategy`, `/kit-gtm` и `/kit-clients` под едиными правилами доказательности (`rules/30-domain-business-rigor.md`, `rules/03-analytical-forensics.md`) и обязательным адверсарным шлюзом `business-critic`.

Все промежуточные артефакты (выгрузки, JSON-входы `business_calc.py`, реестры провенанса, черновики GTM/QBR) сохраняются строго в общий каталог `<appDataDir>/scratch/<slug>/`.

---

## 1. Когда применять Трек 7 и сквозной конвейер

| Стадия конвейера | Скилл | Вход / Точка входа | Выходной артефакт |
|---|---|---|---|
| **Этап A: Рынок и VoC** | [`/kit-research`](../../kit-research/SKILL.md) | Вопрос под решение, конкуренты, цены, отзывы | Таблицы конкурентов/цен/VoC, `tam-sam-som`, реестры провенанса и противоречий |
| **Этап B: Стратегия и финмодель** | [`/kit-strategy`](../../kit-strategy/SKILL.md) | Выводы Этапа A или данные биллинга | Lean/BMC, JTBD, OKR/AARRR, Pre-Mortem, 3-сценарная модель `Bear/Base/Bull` (`unit-economics`, `runway-pnl`) + CSV |
| **Этап C: Выход на рынок (GTM)** | [`/kit-gtm`](../../kit-gtm/SKILL.md) | Позиционирование и пороги CAC из Этапов A–B | ICP/Anti-ICP, сообщения, `ICE/RICE`, воронка `MEDDPICC`/`BANT`, 4-недельный план запуска |
| **Этап D: Клиентский успех** | [`/kit-clients`](../../kit-clients/SKILL.md) | Закрытые сделки или портфель текущих аккаунтов | План 30/60/90 с `TTFV`, `Account Health Score`, `Save-Play`, QBR, расчёт `NDR`, `Scope-Guard` / `Change Order` |

*(Этапы можно проходить как полную сквозную кампанию `A -> B -> C -> D`, так и запускать с нужной точки входа при наличии уже верифицированных входов предыдущего этапа.)*

---

## 2. `Wave 0`: Заморозка контрактов и границ конфиденциальности (`🔴`)

До запуска параллельных воркеров зафиксируй:
1. **Рамка решения и единицы**: точный целевой вопрос, география, горизонт (`12–36 мес.`), валюта и цикл биллинга.
2. **Загрузка знаний (`knowledge_refs`)**: передай в каждый `brief`/`DISPATCH.md` пути `GEMINI.md` / `AGENTS.md`, `.agents/knowledge/00-INDEX.md`, `.agents/knowledge/memories.md` и **`.agents/rules/11-*`** (при наличии).
3. **Непересекающийся `scope_allowlist`**: каждый воркер пишет только свой файл в `<appDataDir>/scratch/<slug>/` (либо согласованный бизнес-документ) и **никогда** не мутирует исходный код, тесты или конфиги инфраструктуры.
4. **ПДн и юридический барьер**: обязательная редакция имён клиентов/тенантов, email и телефонов до записи; пометка `NON-BINDING PROPOSAL — requires owner/legal approval` для любых черновиков цен, скидок, SLA и условий контракта.

---

## 3. Ролевая матрица Трека 7 и блокировка `S1` (`🔴`)

| Трек / Пресет (`/kit-roles`) | Область работы | Модель и Effort | Причина уровня и блокировка `S1` | Выходной артефакт (`<scratch>/`) |
|---|---|---|---|---|
| **T1 — `market-researcher`** | Параллельные треки `T1–T4` в `/kit-research` | `<fast-model> (Medium)` (`Low` для 1–2 источников) для первичного сбора данных, сканирования цен/changelog и VoC; `<frontier-model> (Medium)` (`High` на `S1`) для кросс-источникового синтеза и оценки рынка | Первоисточники, `[VERIFIED]/[ESTIMATED]/[ASSUMED]`, `tam-sam-som` | `research_t1.md` |
| **T2 — `finance-modeler`** | Трек B в `/kit-strategy` (юнит-экономика, P&L, тарифы) | **`<frontier-model> (High)`** *(строго без понижения!)* | **`S1` Financial/Risk Math (`02` §4)**: запрещено понижать до `flash`/`<fast-model>`/`<workhorse-model>` | `strategy_t2.md` + `financial_model.csv` |
| **T3 — `gtm-growth-strategist`** | ICP, каналы `ICE/RICE`, воронка и запуск в `/kit-gtm` | `<frontier-model> (Medium)` *(`High` при `S1` прайсинге)* | `unit-economics`, `MEDDPICC`/`BANT`, `Hypothesis Ledger` | `gtm_t3.md` |
| **T4 — `client-success-lead`** | Онбординг 30/60/90, Health, `Save-Play`, QBR, `Scope-Guard` | `<frontier-model> (Medium)` *(`High` при `S1` SLA/`NDR`/скидках)* | `runway-pnl` (`NDR`), `.agents/rules/11-*`, `NON-BINDING PROPOSAL` | `clients_t4.md` |
| **Шлюз — `business-critic`** | Контекстно-изолированный аудит всех бизнес-артефактов | **`<frontier-model> (High)`** *(Hard Veto, `TypeName="business-critic"`)* | **`S1` Hard Veto (`30` §5)**: read-only маска инструментов, фильтр уверенности `>=80%` | `VERDICT: APPROVE \| BLOCK` |

- **Порядок межтрековых передач**: если расчёт CAC/payback (`T3`) или `NDR`/оттока (`T4`) зависит от ARPU/маржи из `/kit-strategy` (`T2`) или ACV из `/kit-research` (`T1`), сначала завершите `T1 -> T2` (либо зафиксируйте допущения в `Wave 0` и сведите дельты на Волне 2).

---

## 4. Детерминированная математика, шлюз `business-critic` и гигиена

1. **Ноль расчётов в уме (`business_calc.py`)**: все расчёты объёма рынка (`tam-sam-som`), экономики привлечения и удержания (`unit-economics`) и 3-сценарного P&L / `NDR` (`runway-pnl`) выполняются исключительно через `<mpm-scripts>/mpm-py <mpm-scripts>/business_calc.py` с нормализацией ставок `0..1` и дословным цитированием `stdout`.
2. **Обязательные таблицы строгости (`03` и `30`)**: каждый финальный артефакт включает теги провенанса, Журнал противоречий (при дельте `>25%` или конфликте цифр), **`Hypothesis Ledger`** (без воскрешения `FALSIFIED`) и **`### Visible Self-Check` (`1–6`)**.
3. **`Zero-Fix-On-Audit` (`🔴`)**:
   - Перед передачей в `TypeName="business-critic"` (`Model="pro"`, `Effort: High`) убери убеждающую прозу Maker — передай только вопрос решения, сырые JSON-входы и stdout `business_calc.py`, реестры и черновик результата.
   - **Ни Main Agent, ни Оркестратор не имеют права вручную подправлять цифры, цены, условия SLA или тексты отчёта после `BLOCK`/`WARN` критика.** Вся доработка идёт через Maker (при `BLOCK` в моделировании или повторном сбое — `PROMOTE_MAKER -> <frontier-model> (High)`) и повторный аудит до **`VERDICT: APPROVE`**.
4. **Вотчдог и уборка (`🔴`)**:
   - В Режиме 3 и фоновых оркестраторах используй единый `mpm-live-watch.py` (`--checkpoint <scratch>/watch-state.json`, для аналитиков и стратегов — `--deliverable <path>` вместо `--read-tilt 999`).
   - Проактивно убирай завершившихся не-rework субагентов через `manage_subagents(Action="kill", ConversationIds=[...])` после каждой волны/шлюза и очищай задачи `manage_task(list)` до ответа пользователю.

---

## 5. Пост-`APPROVE` синхронизация (опционально)
- **Синхронизация публичных поверхностей (`01` §4)**: запускай только если принятая кампания затрагивает отслеживаемые в репо `external_surfaces:` (например, публичные цены/документацию или тексты онбординга) — пропускай с `0` токенов для планов только в `<scratch>/` и внутренних документов.
- **Фоновый `/kit-wiki-sync` (`04` §5)**: если в проекте ведётся `.agents/knowledge/` и приняты долгосрочные бизнес-/GTM-/клиентские решения, запусти неблокирующий `run_workflow` (`<mpm-scripts>/wiki_sync_workflow.py`, `WaitMsBeforeAsync=0`) после финального хэндоффа/коммита.
