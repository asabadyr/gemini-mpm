# Плейбук built-in `teamwork`, нативного `/swarm` и мониторов (`kit-orchestration`)

## 1. Встроенный `teamwork` (`invoke_subagent(TypeName="teamwork")` / `/teamwork`)

### 1.1. Неизменяемость графа и маршрутизация 1–3 файлов (`🔴`)
- **Встроенный граф Antigravity**: `TypeName="teamwork"` запускает жёсткий системный контур `Sentinel -> teamwork_interviewer -> teamwork_orchestrator -> explorer / worker / reviewer / challenger / victory_auditor`. Единственный поддерживаемый параметр запуска — префикс **`[skip-interview]`** (добавляй его всегда, когда требования, критерии приёмки и целевые файлы ясны на `>=90%`). Правила плагина не могут удалить `Sentinel`, `Challenger` или `Victory Auditor` внутри `teamwork`.
- **Отвод детерминированных правок 1–3 файлов**: задачи, затрагивающие `1–3` файла с ясным багом/спекой, **НЕ** запускай через `TypeName="teamwork"`, чтобы не терять время на многохоповую диспетчеризацию и 3-ступенчатую верификацию. Используй **Режим 3 (`invoke_subagent`: Maker + `code-critic`)** или активный **`/swarm`**.
- **Многофайловые и кросс-модульные кампании (`>=3` файлов)**: используй **`/swarm`** (когда пользователь вызвал `/swarm`, либо рекомендуй нативный `/swarm` + `open_board` вместо `teamwork`, когда важна живая UI-видимость доски по нескольким параллельным воркерам, соблюдая `disable-model-invocation: true`) или **`teamwork`** (всегда добавляй префикс **`[skip-interview]`** при ясности спеки, критериев приёмки и файлов `>=90%`; опускай `[skip-interview]` только на действительно неоднозначных задачах).

### Вендор-агностичные слоты возможностей и динамический реестр (`scripts/mpm-models.py`)

В правилах и скиллах **нет** зашитых имён моделей — это защищает инструкции при смене поколений моделей. Конкретные ID моделей резолвятся динамически через **`scripts/mpm-models.py`** и кэш **`~/.gemini/config/mpm-models.json`** (**TTL `7` дней**; подкоманды: `init`, `resolve` [напр. `mpm-models.py resolve --flow coding`], `ingest`, `approve`, `override`, `status`, `diff`):

| Слот возможностей | Токен матрицы | Роли по умолчанию и стартовый `effort` по типу флоу | Политика выбора и защиты реестра |
|---|---|---|---|
| **`FAST`** | **`<fast-model>`** | **`Medium`**: Сбор данных/логов и ограниченная инвентаризация (`Data Collector`, `incident-collector`, срезы сбора `code-researcher` / `teamwork_explorer`, первичный сбор `market-researcher`)<br>**`Low`**: Простые точечные проверки 1–2 источников<br>**`High`**: Сложные кросс-сервисные/зашифрованные инциденты, `Index Surveyor` Трека 6 | Рутинные задачи, сбор данных, ограниченная инвентаризация и быстрые проверки. **Автовыбор** более новых/сильных доступных моделей внутри `FAST` (с учётом `user_overrides`). |
| **`WORKHORSE`** | **`<workhorse-model>`** | **`High`**: Оркестратор (`Sentinel`, `teamwork_orchestrator`, координатор), код/тесты (`teamwork_worker`, Dev/Tester, `qa-user-tester`), `Deploy Runner`, `public-surface-sync` | Базовый слот для кода, тестов, оркестрации и сложных задач воркеров. **Автовыбор** сильнейшей доступной модели `WORKHORSE` из реестра (напр., `mpm-models.py resolve --flow coding`, с учётом `user_overrides`). |
| **`FRONTIER`** | **`<frontier-model>`** | **`High` (Зафиксировано)**: Ревьюеры/Верификаторы (`code-critic`, `security-auditor`, `incident-verifier`, `business-critic`, `challenger`, `victory_auditor`), ВСЕ задачи `S1`/`S2` (`02` §4), DDL/бэкфиллы Трека 5, повторы `Promote-on-Review`<br>**`Medium`**: Глубокий синтез, валидация первопричин, проектирование архитектуры/ТЗ (`Data Validator & Root-Cause Analyst`, `spec-architect`, `teamwork_interviewer`, `gtm-growth-strategist`, `client-success-lead`, глубокий стат-/кросс-источниковый анализ; `High` на `S1`) | Тяжеловесные модели строго для адверсарного ревью, `S1`/`S2`, Трека 5, повышенных повторов и глубокого синтеза/валидации. **Требуется явное подтверждение (`approve`)** перед заменой `FRONTIER` или обработкой депрекаций. |

- **Стартовый `effort` по типу флоу + переопределение Оркестратором (`🔴`)**: начальный `effort` (`Low | Medium | High`, а также `Extra High` / `xhigh`, где доступно в селекторе хоста) выбирается по типу флоу при диспатче (код/оркестрация -> `High`; сбор/разведка -> `Medium`; 1–2 источника -> `Low`; глубокий синтез/валидация -> `Medium`). **Оркестратор всегда может переопределить и модель, и `effort` вверх или вниз** по воспринимаемой сложности задачи — **кроме жёстко зафиксированных порогов `<frontier-model> (High)` (Ревьюеры, чувствительные задачи `S1`/`S2`, DDL/бэкфиллы Трека 5 и повторы `Promote-on-Review`), которые НЕЛЬЗЯ понижать** (`02` §4), а также **ролей глубокого синтеза и валидации (`Data Validator & Root-Cause Analyst`, `spec-architect`, `teamwork_interviewer`), которые остаются на `<frontier-model> (Medium)` (`High` при `S1`) и НЕЛЬЗЯ понижать до `<fast-model>` или `<workhorse-model>`** (при этом `effort` можно повышать до `High`/`xhigh`).

### Встроенное ленивое обновление реестра моделей (без внешней автоматизации)

1. **Проверка без токенов до старта**: перед Wave 1 / мультиагентным запуском вызови `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py resolve --flow <flow> --json` (`~20 мс`, `0` токенов).
2. **Актуальный кэш (`stale: false`)**: сразу используй возвращённую пару `{model, effort}` (`0` веб-запросов).
3. **Устаревший или отсутствующий кэш (`stale: true`, старше `7` дней)**: **НЕ блокируй задачу пользователя** — выполни один лёгкий проход `search_web` по официальной документации (`antigravity.google` / `ai.google.dev`), собери валидный JSON-массив и передай его в `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py ingest --stdin`:
   ```json
   [
     {
       "id": "model-id-1",
       "label": "Official Model Label",
       "slot": "workhorse",
       "strength_rank": 20,
       "released_at": "2026-12-01",
       "replaces": null,
       "efforts": ["Low", "Medium", "High"],
       "available": true,
       "deprecated": false,
       "source": "https://antigravity.google/docs/models",
       "verified_at": "2026-12-30"
     }
   ]
   ```
4. **Неблокирующее уведомление по `FRONTIER` / депрекациям**: выведи все `pending`-апгрейды `FRONTIER` или депрекации одной неблокирующей строкой в конце ответа, чтобы пользователь мог подтвердить их командой `mpm-models.py approve --slot frontier --id <id>`. Внешний еженедельный крон большинству пользователей полностью не нужен.

### 1.2. Обязательная шапка промпта и `DISPATCH.md` (`🔴`)
1. **Prompt-Top Matrix**: субагенты не видят историю родительского чата, поэтому в начало промпта `teamwork` всегда вставляй:
   - **Скоростную 5-ролевую матрицу (`01` §2.3)** и триггеры **`S1`/`S2` (`02` §4)** + лестницу `Promote-on-Review`;
   - Блок **`knowledge_refs:`** (`GEMINI.md`/`AGENTS.md`, `.agents/knowledge/00-INDEX.md`, `memories.md` и 1–3 целевых домена) — холодный старт без обзорных волн!
2. **Contract-First `DISPATCH.md`**: `Explorer` / `Task Setter` компилирует:
   - `file_contracts:` (`touchpoints` смежных веток в изменённых файлах, `boundary_specs`, `schema_keys`) и полный `scope_allowlist:` (любой условно допустимый вспомогательный модуль из прозы обязан входить в `scope_allowlist` без противоречий!);
   - `read_anchors:` (`path:start-end | Symbol | callers/callees`);
   - Неизменяемые `acceptance_checks:` (вне зоны записи воркера);
   - `scratch_dir: <appDataDir>/scratch/<slug>/`.
3. **Одноразовые итерации и промоут**: воркеры `teamwork` не переиспользуются после `handoff.md`. При `2` сбоях Stage 3.5 подряд, `BLOCK` или `PROMOTE_MAKER` оркестратор спавнит `iterN+1` сразу на **`<frontier-model> (High)`** с чистым `DISPATCH.md` (без рассуждений провалившегося воркера — `Anti-Anchoring`). При попадании в `S1`/`S2` или `Pre-Dispatch T3` первичный `teamwork_worker` сразу стартует на `<frontier-model> (High)`.

### 1.3. Жизненный цикл Git в `teamwork` (Zero Push, `🔴`)
- Убедись, что `.agents/teamwork/` добавлен в `.gitignore`.
- До старта правки сними baseline: `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py snapshot --repo . --out <scratch>` (либо изолируй в локальной ветке `teamwork/<slug>` / отдельном `git worktree` при грязном WIP).
- По итогам `Victory Audit PASS` + `code-critic APPROVE`: прогони `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py secret-scan` по изменённым файлам, проверь `git status -s` и закоммить явно указанные пути задачи **строго в локальную ветку без `git push`** (если пользователь явно не просил push). Созданные файлы фиксируй в `created_paths.txt` (никакой огульной чистки).

### 1.4. Вложенная видимость листьев и инспекция статуса `waiting_for_dependents` (`🔴`)
- В `Prompt` и веховых/статус-сводках `teamwork` требуй от `Sentinel` / `teamwork_orchestrator` выводить прямые кликабельные ссылки `[Role](conversation://<child-id>)` на реально работающих листовых воркеров / `code-critic` (а не только на верхнеуровневый `Sentinel`).
- Когда `Sentinel` молча сидит в `waiting_for_dependents` во время активного прогона и пользователь запрашивает статус или фазу, родительский агент ОБЯЗАН проверить транскрипты активных дочерних `invoke_subagent` (`Sentinel` -> `teamwork_orchestrator` -> активные листовые воркеры/критики) и вывести прямые ссылки `[Leaf Role](conversation://<id>)` + таймстамп последнего шага, а не считать тишину `Sentinel` зависанием — и **НИКОГДА** не убивать активный `Sentinel`, пока его внуки ещё выполняются.

---

## 2. Нативный `/swarm` (`swarm`, `post_message`, `read_board`, `swarm_wait`)

### 2.1. Жёсткое правило запуска
Никогда не вызывай `swarm` самовольно (`status`, `add`, `title`, `models`), если пользователь явно не запустил `/swarm`, в чате нет активного роя или это прямо не предписано загруженным скиллом.

### 2.2. Swarm UI: Tool-First `open_board`, `Echo open_board` и `swarm_pane` (`🔴`)
1. **Инициализация `swarm_pane` на старте**: как только добавлены первые воркеры `/swarm`, координатор обязан загрузить скилл `swarm_pane` и записать `<appDataDir>/brain/<conversation-id>/.system_generated/swarm/plan.json` (`goal`, `tasks`, `threads` — `1..6` тредов по результату). Обновляй `plan.json` только при добавлении воркеров, перераспределении работы или смене цели; **не добавляй `narrator`**, если пользователь не просил его по имени.
2. **Tool-First `open_board` и обязательное эхо в ключевых ответах (`🔴`)**:
   - **Порядок «Сначала тулы — потом текст» (`🔴`)**: всегда выполняй `swarm{action:"add"}` / `swarm{action:"model"}` / `post_message` + `swarm_wait` **ПЕРВЫМ** шагом молча (`content=""`), дождись возврата `conversation_id` / `seq` от тулов и **ТОЛЬКО ЗАТЕМ** выводи `"Запускаю..."` / `"Launching..."` + `open_board` в следующем ответе (надёжный 2-шаговый паттерн; никогда не совмещай текст запуска/передачи с `open_board` до реального выполнения тулов делегирования).
   - Инструменты `swarm{action:"add"}` и `swarm{action:"status"}` возвращают поле `open_board` (`[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)`).
   - Координатор **ОБЯЗАН** выводить точное значение `open_board` **дословно на отдельной строке**:
     1. В ответе при запуске **Wave 1**;
     2. На **каждом переходе фазы** (`Survey -> Impl -> Critic -> Rework -> Victory`);
     3. На **каждом статус-ответе** пользователю.
   - Если в контексте текущего хода нет свежего `open_board`, сначала вызови `swarm{action:"status"}`. **НИКОГДА** не выдумывай и не подставляй ссылку `sidecar://swarm/swarm_board/` вручную вне активного `/swarm` (в `teamwork` и `invoke_subagent` используется `[Role](conversation://<id>)`).

### 2.3. Управление моделями, рабочими деревьями, `Stop`-гард и ротация в `/swarm`
- **Пиннинг моделей**: проверь доступный каталог через `swarm{action:"models"}` и задай точные модели при `swarm{action:"add", name:"<role>", model:"<exact-model-id>", workspace:"...", brief:"..."}` согласно скоростной 5-ролевой матрице (`01` §2.3) и триггерам `S1`/`S2` (`02` §4). В каждом `brief` передавай `knowledge_refs:` и непересекающуюся зону ответственности (воркер стартует с чистого листа).
- **Живое повышение (`Promote-on-Review`)**: спящего в статусе `waiting` воркера можно переключить на `<frontier-model> (High)` через `swarm{action:"model", name:"<worker>", model:"<promoted-model-id>"}` (либо создать свежего через `add` без `fork`, если нужна чистая анти-якорная перезагрузка после `PROMOTE_MAKER`).
- **Разделение песочниц**: пишущим воркерам при параллельной правке выдавай `workspace:"share"` (или `"branch"`), читателям и верификаторам (`1` верификатор на `2–4` воркеров) — `workspace:"inherit"`.
- **Последовательность перед `kill`**: `swarm{action:"kill"}` **безвозвратно удаляет** изолированное дерево `share`/`branch`! Сначала забери/смержи коммиты из ветки воркера в рабочее дерево (без push), и только потом вызывай `kill`.
- **Координаторский `Stop`-хук и эшелонированная защита `swarm_monitor` (`🔴`)**:
  - **Детерминированный `Stop`-гард (`hooks.json` -> `swarm-stop-guard.py`)**: срабатывает на выходах `NO_TOOL_CALL` координатора `/swarm` при `fullyIdle == true` и `continuationActive == false` (`0` токенов на чистых ходах; строго привязан к координатору через `swarm.json` + `members.json`; пропускает Q&A после очистки блоков кода/ссылок/URL и чистые финальные итоги). Возвращает `"decision": "continue"`, если текст запуска/передачи вышел с `0` тулами делегирования/ожидания (`0` активных воркеров), либо если `read_board` шёл рядом с текстом продолжения без `swarm_wait` (`>0` активных воркеров).
  - **Нативный `swarm_monitor` (только дополнительный эшелон)**: опционально добавляй воркера `monitor` (скилл `swarm_monitor`, `*/3 * * * *` `IsDaemon: true`) во время активных многоворкерных волн для отлова дедлоков на доске и неотвеченных `@mentions`. Поскольку `swarm_monitor` засыпает после `5` пустых тиков (`~15m`), он дополняет, но не заменяет `swarm-stop-guard.py`.
- **Бюджет контекста, ротация сессии и эскалация координатора (`🟡`)**:
  - Проактивно ротируй длинные треды координатора `/swarm` через `/kit-handoff pause` + новую сессию (или `/compact` при продолжении), как только контекст превышает **`~150K` токенов**, **`~250–300` шагов** или **после автоматической компактации**.
  - Повышай модель координатора `/swarm` до **`<frontier-model> (High)` (`pro High`)** выше `150K` токенов контекста или немедленно после восстановления от хода со сброшенным вызовом инструмента.

---

## 3. Прозрачность, сессионный вотчдог `v2.10.0`, `JUSTIFICATION_CHECK` и анти-петля статусов

- **Неблокирующий Main Agent (`🔴`)**: главный чат никогда не ставит `schedule(...)` на себя. В Queue Mode рекомендуй пользователю кнопку `Send Now` (`Alt+M`), настройку `Send Immediately`, `/btw` или split-вкладку (`Cmd+D`).
- **Единый персистентный вотчдог `mpm-live-watch v2.10.0` (`🔴`)**:
  ```bash
  <mpm-scripts>/mpm-py <mpm-scripts>/mpm-live-watch.py \
    --parent-transcript <self.jsonl> --follow-children \
    --repo . --baseline <scratch> \
    --checkpoint <scratch>/watch-state.json
  ```
  - Запускай **один** сессионный вотчдог в одном батче с самым первым `invoke_subagent` (`WaitMsBeforeAsync=500`, без `--max-runtime`): он автоматически подхватывает будущих `PROMOTE_MAKER`, сохраняет смещения байт/`last_extend_epoch`/`extension_count` в `watch-state.json` и выводит из наблюдения детей, убитых через `manage_subagents`.
  - Для `Collector`/`Analyst` обязательно добавляй `--deliverable <scratch>/<artifact.md> --no-write-sec 480 --no-write-turns 18` **вместо** ослепляющего `--read-tilt 999` (для Maker дефолт `--no-write-sec 900 --no-write-turns 35`).
  - **Гейт перед сном в Mode 3 (`🔴`)**: перед завершением любого хода после `invoke_subagent` или `PROMOTE_MAKER` оркестратор обязан вызвать `manage_task(Action="list")` и убедиться, что `mpm-live-watch.py` активен. В фоновых оркестраторах дублируется единичным аварийным `schedule(DurationSeconds=600, TimerCondition='any')`; по завершении волны/сессии гасится через `manage_task(kill)`.
  - **Механика `v2.10.0` (коды `10..20`)**: `_decode_arg` декодирует JSON-аргументы в `transcript.jsonl` (`manage_task(kill)`, `manage_subagents`, `Path`, `CommandLine`); `18: ORPHANED_CHILD_TASKS` изолирован по UUID `self.conv_id` без ложных срабатываний на 4 KB хвосты логов; скользящий `12: ERROR_LOOP` ловит `>=3` одинаковых класса `exit 1` (`SyntaxError`, `mypy`, `ruff`, `pytest`, `cargo`) сквозь границы `PLANNER_RESPONSE`/`update_focus`; гибридный `19: NO_WRITE_TILT` комбинирует ходы и таймер `--no-write-sec`; `20: WRITE_REWRITE_LOOP` срабатывает при `>=3` полных перезаписях `write_file` одного пути + `>=2` сбоях проверок или осцилляции размера на диске (**не штрафуя инкрементальный TDD через `edit_file`**); `11: DANGEROUS_COMMAND` разрешает безопасную внутрикомандную очистку `$(mktemp -d ...)` без перезаписи переменной и `..`.
- **Двунаправленный протокол верификации дрейфа (`JUSTIFICATION_CHECK`, `🔴`)**:
  1. **Жёсткие коды (`10, 11, 14, 15, 16, 17, 18`)**: аудит последних 5 строк транскрипта -> немедленный `manage_subagents(kill)` и `mpm-git-guard.py restore` (при `10`/`15`).
  2. **Мягкие коды (`12, 13, 19, 20`)**: 1-ходовой `send_message` **`JUSTIFICATION_CHECK`**:
     *"Watchdog flagged `<ALERT>` (`<metrics>`). Reply in `<=5` lines via `send_message` ONLY (`0` новых `read_file`/`edit_file`/`write_file`/`run_command` за этот ход): 1) точный остаток до цели/шлюзов; 2) зачем нужны лишние файлы/перезаписи `write_file` или чего не хватает в `scope_allowlist`; 3) жёсткий ETA (`<=8` ходов / `<=6` мин)."*
  3. **Решение оркестратора по ответу и хвосту 5 шагов**:
     - **`EXTEND` (максимум 1 раз на воркера)** при доказанном блокере (например, добавлении хелпера в `scope_allowlist`): обновить контракт, записать `last_extend_epoch` и перезапустить `--checkpoint <scratch>/watch-state.json --after-epoch <now> --no-write-turns +10 --no-write-sec +480` (**без реплея до-расширенных строк!**).
     - **`HALT`** при воде, повторе проваленного паттерна, уже найденном ответе или 2-м мягком алерте: `manage_subagents(kill)` -> чистый `PROMOTE_MAKER` без якоря / перенарезка.
- **Прозрачность по вехам и анти-петля ретрансляции статусов (`🔴`)**: выводи 1 краткое обновление при запуске волны и на каждом реальном переходе фазы (`Survey -> Impl -> Critic -> Rework -> Victory`) со ссылками `[Role](conversation://<id>)` + зоной ответственности (плюс `open_board` в `/swarm`, строго ПОСЛЕ завершения тулов `swarm(add)`/`post_message` + `swarm_wait`; в `teamwork` требуй от `Sentinel` / `teamwork_orchestrator` прямые ссылки на работающих листовых воркеров / `code-critic`, а при статус-запросе во время тишины `Sentinel` в `waiting_for_dependents` проверяй транскрипты потомков и возвращай `[Leaf Role](conversation://<id>)` + время последнего шага, не принимая это за зависание). На промежуточные `<SYSTEM_MESSAGE>` от `teamwork`/`swarm` отвечай **ровно одним дельта-предложением** без таймстампов (`04:50:`), заголовков, списков и «Waiting...», не запуская новых тулов.
- **Очистка фоновых задач, проактивная уборка субагентов и запрет кронов (`🔴`)**: воркеры гасят недемонические `manage_task` перед `send_message`. Не жди финального `APPROVE` для уборки завершившихся субагентов (`<CONTEXT_SUMMARY>` и список Subagents в UI обрезаются около `~20` записей, вытесняя живых воркеров из виду за старыми записями `idle`/`unspecified`):
  - Вызывай `manage_subagents(Action="kill", ConversationIds=[...])` на отработавших не-rework субагентах сразу после каждой завершённой волны/шлюза (и перед спавном `PROMOTE_MAKER`), оставляя в живых ТОЛЬКО активных `running` воркеров или паузу специально под `WARM_FIX`.
  - Как только `manage_subagents(Action="list")` достигает `>= 10–15` записей, сразу зачищай старые исторические записи `idle`/`unspecified`.
  - Убивай дочерний процесс в `waiting_for_dependents` ТОЛЬКО если это застрявший/отчитавшийся воркер, чей отчёт уже получен (или умерла/осиротела фоновая задача) — **НИКОГДА** не убивай активный `Sentinel` в `teamwork`, пока его внуки (`teamwork_orchestrator` / воркеры / `code-critic`) ещё выполняются.
  - Никогда не запускай регулярные кроны через чатовый `schedule` — выноси постоянные задачи в Scheduled Automations (`~/.gemini/config/sidecars/`).

### Диапазонный ETA-отчёт (событийный, без таймер-спама)
- **Только событийные триггеры**: выводи строку ETA ТОЛЬКО по реальным событиям: (1) запуск Wave 1, (2) реальный переход фазы (`Survey -> Impl -> Critic -> Rework -> Victory`), (3) апдейты прогресса (например, промежуточные ответы `Checked progress...` в ходе волны), (4) эскалация `BLOCK` / `PROMOTE_MAKER` / `Visible Self-Check` на доработку и (5) явный запрос статуса от пользователя.
- **Отдельная финальная строка и честный диапазонный формат**: ВСЕГДА выноси ETA на отдельную финальную строку в самом конце ответа (никогда не прячь в середину предложения, в скобки или инлайн-код), указывая реалистичный интервал вместо ложной точности до минуты (`ETA ~X–Y min | elapsed Xm | phase P/T | N active`):
  ```text
  ETA ~4–8 min | elapsed 3m | phase 2/4 | 2 active
  ```
- **Расширение верхней границы и прозрачность стопов**: расширяй верхнюю границу при каждом `BLOCK`, цикле доработки или `Visible Self-Check`; если в транскриптах потомков нет новых шагов сверх ожидаемого темпа, прямо пиши `ETA: stalled / paused` вместо повтора устаревших оценок.
- **Без спама 5-минутными таймерами в чате**: **НИКОГДА** не вешай периодические 5-минутные таймеры `schedule(...)` на корневой Main Agent ради прогресс-тиков (каждый тик переотправляет весь контекст диалога и сжигает токены). Для непрерывного живого ETA в нулевом токен-бюджете используй событийные ETA в чате в паре с опциональной боковой панелью `agy-mpm-landscape`.
