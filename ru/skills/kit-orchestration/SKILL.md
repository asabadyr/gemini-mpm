---
name: kit-orchestration
description: "Расширенные плейбуки оркестрации для 7 дискретных треков (Деплой/Инфра, Миграции БД/Схем/Паритет, Глубокая кросс-репо/лог форензика, Бизнес-кампании: рынок/финансы/GTM/клиенты), неизменяемости built-in teamwork, маршрутизации 1–3 файлов и нативного /swarm (обязательный Echo open_board и swarm_pane)."
---

# `/kit-orchestration` — Дискретные треки и плейбуки оркестрации (`v3.4.0`)

Скилл выносит развёрнутые операционные, миграционные, форензик-, бизнес- и роевые плейбуки из всегда загруженного правила `01-orchestration.md` в режим прогрессивного раскрытия, удерживая `rules/` далеко ниже жёсткого лимита Antigravity в `24,000` байт.

---

## 1. Карта всех 7 дискретных треков (+ фоновый `kit-wiki-sync`)

Перед запуском инструментов классифицируй задачу и выбери ровно тот трек, который соответствует риску и типу работы:

| Трек | Триггер входа | Порядок стадий и профили моделей | Обязательные шлюзы и справочник |
|---|---|---|---|
| **Трек 1: Код, рефакторинг и багфикс** | Фичи, фиксы, тесты, безопасная декомпозиция God-файлов (`<=200` LOC за шаг) | `Explorer` (`<frontier-model> (Medium)`) -> `Maker` (`<fast-workhorse-model> (High)` или `<frontier-model> (High)` при `S1`/`S2`) -> `code-critic` (`<frontier-model> (High)`) | `01` + `02` (`Stage 3.5`, `Zero-Fix-On-Audit`, `Promote-on-Review`, `S1`/`S2`) |
| **Трек 2: Многотрековое R&D и стат. форензика** | `>=2` независимых исследовательских трека, расчёты (`scipy`/`numpy`), сравнительные бенчмарки | Декомпозиция -> Параллельные `Analysts` (`<frontier-model> (Medium)`) -> Адверсарный `Verifier` (`<frontier-model> (High)`) | `03` §1–§4 (`Visible Self-Check`, сырые артефакты) |
| **Трек 3: Траблшутинг прод-инцидентов** | Падение подов, деградация очередей, сбой вебхуков/интеграций, аномалия данных | `Collector` (`<fast-workhorse-model> (Low/Med/High)`, только факты -> `evidence.md`, вотчдог с `--deliverable`) -> `Validator/Analyst` (`<frontier-model> (Medium)`, макс. 2 добора) -> `Strong Reviewer` (`<frontier-model> (High)`) | `03` §5 (`LIMIT`, временное окно, редакция секретов/ПДн, `--deliverable` вместо `--read-tilt 999`) |
| **Трек 4: Деплой и инфра-роллаут** | Docker/Cloud Build, GKE/K8s rollout, Helm, Terraform, VPS/CI-CD, секреты/env, верификация `>30–60с` | `Pre-Flight Checker` (`<frontier-model> (High)`) -> Подтверждение Prod -> `Deploy Runner` (`<fast-workhorse-model> (High)`, стоп и эскалация при сбое) -> `Post-Deploy Verifier` (`<frontier-model> (High)`) | [`./references/tracks-4-5-6.md`](./references/tracks-4-5-6.md) (`rollout_plan.md`, снимок реплик, `rollback_cmd`) |
| **Трек 5: Данные, схемы и стейтфул-миграции** | SQL/Mongo/ClickHouse DDL, TTL/индексы, **неэфемерные бэкфиллы**, переписывание паритета `Batch == Streaming` | `Impact & Invariant Analyst` (`<frontier-model> (High)`) -> `Migration Maker + Dry-Run` (`<frontier-model> (High)`, 0 даунгрейда на `workhorse`!) -> `DBA / Parity Critic` (`<frontier-model> (High)`) | [`./references/tracks-4-5-6.md`](./references/tracks-4-5-6.md) (`migration_plan.md`, бэкап/базовый снимок, подтверждение Prod) |
| **Трек 6: Глубокая кросс-репо / транскрипт-форензика** | Поиск по истории чатов (`transcript.jsonl` на десятки МБ), кросс-аудит `>5` репо | `Index Surveyor` (`<fast-workhorse-model> (High)`, только `rg`/`grep`/`find` + редакция секретов -> `search_targets.json`) -> `Partitioned Analysts` (`<frontier-model> (Medium)`) -> `Synthesizer & Verifier` (`<frontier-model> (High)`) | [`./references/tracks-4-5-6.md`](./references/tracks-4-5-6.md) (`search_targets.json` с капами строк/байт) |
| **Трек 7: Бизнес-кампании (рынок, финансы, GTM, клиенты)** | Исследования рынка, 3-сценарные финмодели, GTM/каналы/воронка, клиентский успех/QBR/NDR/скоуп | `market-researcher` / `gtm-growth-strategist` / `client-success-lead` (`<frontier-model> (Medium)`) · `finance-modeler` (**`<frontier-model> (High)`**, `S1`) -> `business-critic` (**`<frontier-model> (High)`**, Hard Veto) | [`./references/track-7-business.md`](./references/track-7-business.md) (`30-domain-business-rigor.md`, `business_calc.py`, `Zero-Fix-On-Audit`, ПДн/`NON-BINDING PROPOSAL`) |
| **Фоновый: `kit-wiki-sync`** | После `APPROVE`/`PASS` любой задачи в репо с `.agents/knowledge/` | `run_workflow(WaitMsBeforeAsync=0)`: `Wiki Analyst (pro)` -> `Wiki Editor (flash -> pro)` <-> `Wiki Reviewer (pro)` | `04` §5 и `kit-wiki-sync` (0 блокировки Main Agent) |

---

## 2. Маршрутизация режимов: 1–3 файла vs `teamwork` vs `/swarm` (`🔴`)

- **Неизменяемость графа `teamwork`**: `invoke_subagent(TypeName="teamwork")` запускает встроенный в платформу контур (`Sentinel -> teamwork_interviewer -> teamwork_orchestrator -> explorer / worker / reviewer / challenger / victory_auditor`). Единственный распознаваемый параметр запуска — префикс `[skip-interview]` при ясности ТЗ `>=90%`.
- **Отвод детерминированных задач в 1–3 файлах от `teamwork`**: не прогоняй мелкие фиксы (1–3 файла с понятным ТЗ/воспроизведением) через `TypeName="teamwork"`, чтобы не платить за многохоповый оверхед и 3-этапную приёмку. Направляй их сразу в **Режим 3 (`invoke_subagent`: `Maker -> code-critic`)** или в **`/swarm`** (если сессия уже работает в режиме роя).
- **Многофайловые кампании (`>=3` файлов / кросс-модуль)**: используй **`/swarm`**, когда пользователь вызвал `/swarm` или когда важна живая UI-видимость доски по нескольким параллельным воркерам (соблюдая `disable-model-invocation: true`, живая доска Swarm UI + эхо `open_board` + `swarm_pane`), либо **`teamwork`** с `[skip-interview]` при ясности требований `>=90%`. См. [`./references/swarm-and-teamwork.md`](./references/swarm-and-teamwork.md).
- **Единый эскалатор чувствительных доменов `S1`/`S2` (`02` §4)**: перед выбором модели проверь 6 доменов `S1` (конкурентность/локи, auth/крипто/тенанты, финансовая/торговая риск-математика, DDL/неэфемерные бэкфиллы/K8s, внешние необратимые эффекты, мета-гарды) и односторонний эскалатор `S2` — при любом совпадении стартуй сразу с `<frontier-model> (High)` без понижения в `T1`/`T2`.
- **Tool-First `open_board` и эхо Swarm UI (`🔴`)**: в активном `/swarm` координатор обязан загрузить `swarm_pane` (`plan.json`), выполнять `swarm(add)`/`swarm_wait` **до** текста запуска + `open_board` и печатать точный `open_board` отдельной строкой при запуске Wave 1, на каждом переходе фазы и в статус-ответах.
- **Универсальная гигиена старта, видимости и мониторинга (`🔴`)**:
  - Передавай `knowledge_refs:`, `role_preset:` (`/kit-roles`), непротиворечивый `scope_allowlist` и общий `<appDataDir>/scratch/<slug>/` в каждом `brief`/`DISPATCH.md`. Требуй от `Sentinel`/`teamwork_orchestrator` прямых кликабельных ссылок `[Role](conversation://<child-id>)` на активных листовых воркеров/`code-critic` (не только на `Sentinel`); при проверке статуса/фазы, если `Sentinel` молчит в `waiting_for_dependents`, проинспектируй транскрипты потомков (`Sentinel -> teamwork_orchestrator -> листья/критик`) и верни `[Leaf Role](conversation://<id>)` + таймстамп последнего шага вместо трактовки тишины `Sentinel` как зависания.
  - Воркеры гасят недемонические `manage_task` перед `send_message`. Не жди финального `APPROVE` для уборки завершившихся субагентов (`<CONTEXT_SUMMARY>` и панель Subagents в UI обрезаются около `~20` записей, пряча живых воркеров за старыми `idle`/`unspecified`): убивай отработавших не-rework субагентов через `manage_subagents(Action="kill", ConversationIds=[...])` сразу после каждой завершённой волны/шлюза (и перед запуском `PROMOTE_MAKER`), оставляя в живых ТОЛЬКО активных `running` воркеров или паузу для `WARM_FIX`, а при достижении `manage_subagents(Action="list") >= 10–15` записей сразу зачищай старые `idle`/`unspecified`. Убивай `waiting_for_dependents` ТОЛЬКО если это застрявший/отчитавшийся воркер или умерла фоновая задача — **НИКОГДА** не убивай активный `Sentinel` в `teamwork`, пока работают его внуки! **Откладывай уборку оркестраторов** до чистого закрытия `### Visible Self-Check` или закрытия оператором эскалации `3/3`.
  - **Замкнутый цикл `Visible Self-Check` (`03` §2.1)**: обязателен после завершения **ЛЮБОГО** мультиагентного флоу (`teamwork`, `/swarm`, `Mode 3` — код, инфра, аналитика, бизнес). При чистом итоге (`PASS` / валидный `N/A`) выходи сразу (`0` лишних ходов). Открытые пункты `ACTION_REQUIRED`/`BLOCKED` + глобальный `Cycle k/3` отправляй параллельным веером **КАЖДОМУ** участвующему оркестратору (`send_message` для `teamwork`/`Mode 3` с фоллбэком на спавн свежего продолжателя при остановке/убийстве; `post_message` `@<lead/orchestrator>` + `swarm_wait` для `/swarm`). Каждый оркестратор сам организует внутренний реворк с соблюдением `Zero-Fix-On-Audit` и локов `S1`/`S2`; на глобальном пороге `3/3` останови цикл и эскалируй через `ask_question`.
  - Ноль `schedule(...)` на корневом чате; корень `/swarm` детерминированно защищён хуком `hooks.json` `Stop` (`./scripts/mpm-py ./scripts/swarm-stop-guard.py`, ловит пропущенный `swarm(add)`/`swarm_wait` при `0` токенов на чистых ходах, в паре с опциональным `swarm_monitor` — помни об окне засыпания `~15m`), а координатор `/swarm` ротируется и повышается при `>150K` токенов / `~250–300` шагах / после компактации (`swarm-and-teamwork.md`). Для Mode 3 / `PROMOTE_MAKER` / фоновых оркестраторов запускай единый сессионный `mpm-live-watch.py` (`--parent-transcript --follow-children --checkpoint <scratch>/watch-state.json`, `--deliverable` для Collector/Analyst вместо `--read-tilt 999`, коды `10..20`), проверяй `manage_task(list)` до сна в Mode 3 и маршрутизируй алерты через двунаправленный протокол `JUSTIFICATION_CHECK` (`12/13/19/20` -> `1x EXTEND` с `--after-epoch` или `HALT`).

Подробные инструкции:
- Для **Треков 4, 5 и 6**: читай [`./references/tracks-4-5-6.md`](./references/tracks-4-5-6.md).
- Для **Трека 7 (Бизнес-кампании: рынок, финансы, GTM и работа с клиентами)**: читай [`./references/track-7-business.md`](./references/track-7-business.md).
- Для **built-in `teamwork`, нативного `/swarm`, `DISPATCH.md` и `mpm-live-watch`**: читай [`./references/swarm-and-teamwork.md`](./references/swarm-and-teamwork.md).

---

## 3. Пре-тюнинг ролей и агенты с маской инструментов (`/kit-roles`)

Используй двухуровневую библиотеку [`/kit-roles`](../kit-roles/SKILL.md), чтобы исключить холодный дрейф во всех 3 движках:

1. **Переносимый стартовый контракт `role_preset:` (Все 3 движка: `teamwork`, `/swarm`, `invoke_subagent`)**:
   - Вставляй `role_preset: "skills/kit-roles/references/<role>.md"` вместе с `knowledge_refs:` в `DISPATCH.md`, `swarm{add}` `brief` и промпты HSDF.
   - Доступные 15 пресетов: `spec-architect`, `code-researcher`, `incident-collector`, `incident-verifier`, `infra-deployer`, `deploy-verifier`, `dba-parity-critic`, `security-auditor`, `qa-user-tester`, `public-surface-sync`, `market-researcher`, `finance-modeler`, `gtm-growth-strategist`, `client-success-lead`, `business-critic`.
2. **Встроенные агенты с маской и `define_subagent` (Только `invoke_subagent`)**:
   - Встроенные read-only верификаторы (`agents/code-critic.md`, `agents/incident-verifier.md`, `agents/security-auditor.md`, `agents/business-critic.md`) ограничивают `tools` до `[read_file, run_command, manage_task, send_message]` (ноль `edit_file`/`write_file`, запрет записи в репо).
   - Для ролей с ограниченным выполнением (`incident-collector`, `index-surveyor`, `deploy-runner`, `spec-architect`) сочетай `role_preset:` с `define_subagent(..., EnableSubagentTools=false)` по `/kit-roles` §4.
