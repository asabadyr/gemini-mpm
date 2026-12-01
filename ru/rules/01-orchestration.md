---
trigger: always_on
description: "Пре-триаж сложности, T0 Circuit-Breaker, 3 режима (T0/teamwork/swarm/invoke), Maker<Checker, Zero-Fix, Promote-on-Review, mpm-live-watch (10..19), Task Drain/Reap, Deploy/Verify Runner, 600s предохранитель, Pre-Wave, Read-Once."
---

# Протокол оркестрации и субагентов (`01`)

## 1. Лестница эскалации и 3 режима исполнения
| Режим / Уровень | Признаки и сценарии | Механизм и оркестрация |
|---|---|---|
| **Режим 1: `T0` Inline** | Статус, простой Q&A из `00-INDEX`/`memories` или 1 волна `<=3` чтений (0 скриптов/БД), правка `<20` LOC | В **Main Agent** (0 оверхеда). Выход за 1 волну — `T0 Circuit-Breaker`. Запрещён для аудита (`Zero-Fix-On-Audit`). |
| **Режим 2: Точные модели (`teamwork` / `swarm`)** *(Основной)* | 3 сценария: 1) фичи/код (`20–500+` LOC); 2) R&D (`>=2` треков, `03` §4); 3) прод-инциденты (`Collector -> Validator/Analyst -> Strong Reviewer` через `evidence.md`, `03` §5) | **`teamwork`** (`/teamwork`) или **нативный `swarm`** (матрица ролей в шапке, `[skip-interview]` при ясности `>=90%`, без коврового чтения кода до сбора фактов, заверши ход). |
| **Режим 3: Резервный `invoke_subagent`** | Задачи без матрицы точных моделей или при недоступности Режима 2 | Связка **Maker + Checker** через `invoke_subagent` по `T1..T3` с тихим `mpm-live-watch` на Maker. Краткий план и заверши ход. |

## 2. Асимметричная связка Maker–Checker и маршрутизация Model + Effort (`🔴`)
Любой нетривиальный цикл требует **минимум 2 субагентов**: **Maker** (исследует/пишет код/тесты) + **Checker** (независимый `code-critic` или ревьюер на `pro`/`inherit`, проверяющий дифф, цепочки вызовов, тесты и правила).

- **Запрет самоправки после ревью (`Zero-Fix-On-Audit`, `🔴`)**: в связке `Maker -> Checker` ни Main Agent, ни Оркестратор **НЕ ВПРАВЕ** сами править код/тесты по `BLOCK`/`WARN`. Лазейка `T0` закрыта (`<20` LOC; исключение — прямой запрос юзера). Маршрут `Rework Routing`: `WARM_FIX` -> Maker через `send_message`, `PROMOTE_MAKER` -> свежий Maker, `PROMOTE_REVIEWER` -> повышенный Checker; реаудит до `APPROVE` обязателен.
- **Явное переопределение `Model='inherit'` (`🔴`)**: **НИКОГДА** не опускай `Model` и не ставь Maker дефолтный `inherit`/`pro` + `Effort: High`. Воркеры работают на **1–2 уровня НИЖЕ максимума** (`flash_lite`/`flash`), сохраняя `pro` + `High` для `code-critic` и T3.

### 2.1. Матрица выбора уровня (T0..T3), Пре-триаж сложности и T0 Circuit-Breaker (`🔴`)
- **Пре-триаж сложности и `T0` Circuit-Breaker (`🔴`)**: до вызова тулов оцени задачу: простой Q&A (`T0`) — строго из `00-INDEX`/`memories` или 1 волны `<=3` чтений (0 скриптов/БД). Если нужно `>=2` треков, расчёты, БД/кластер, трассировка `>400` LOC или поиск бага — это кампания (Режим 2/3). Если начатый `T0` не сошёлся за 1 волну `<=3` чтений — срабатывает **`T0 Circuit-Breaker`**: прерви инлайн-работу Main Agent и передай задачу в `teamwork`/`swarm` или Maker+Checker.

| Уровень сложности | Исполнитель / `Model` | Заголовок `Effort:` | Целевая нагрузка и критерии применимости |
|---|---|---|---|
| **T0 Inline** | Main Agent (0 субагентов) | *(без субагента)* | Простой Q&A (1 волна `<=3` чтений, 0 скриптов/БД), статус, правка `<20` LOC (запрещён для аудита: `Zero-Fix`) |
| **T1 Лёгкий (-2 ур.)** | `flash_lite` | `Effort: Low` | 0 неоднозначности, 1–3 файла, механика, grep символов/логов, сверка доков |
| **T2a Стандарт-Low (-1.5 ур.)** | `flash` | `Effort: Low` | Чёткое ТЗ, 1–3 файла (`20–120` LOC), один модуль, CRUD/багфикс, тесты |
| **T2b Стандарт-Med (-1 ур.)** | `flash` | `Effort: Medium` | 2–6 файлов (`100–400` LOC), интерфейсы/DRY, чанк `<=200` LOC, тесты, исследования |
| **T3 Глубокий / Max (Топ)** | `pro` (или `inherit`) | `Effort: High` | Обязателен для `code-critic`; Maker — **ТОЛЬКО** на конкурентности, auth/крипто/тенантах, сложной форензике или Promote-on-Review |

- **Выбор в пользу младшего уровня (Downward Tie-Breaker)**: на границе T1/T2a или T2b/T3 (вне auth, крипто, гонок, миграций) стартуй на **1 уровень ниже** — `code-critic` (`pro` + `High`) проверит дифф и повысит модель.

### 2.2. Динамическое повышение модели по итогам ревью шагов (Promote-on-Review)
- **Ограничение платформы**: модель фиксируется в `conversationId` (`send_message` не меняет её). Тёплый `send_message` — **ТОЛЬКО** для `WARM_FIX` (механические правки); для смены `Model` (+1/+2 ур.) — свежий `invoke_subagent`.
- **4 триггера повышения** (Stage 3.5, ревью волн, вердикты `code-critic`):
  1. **Пробуксовка Stage 3.5**: 2 сбоя линтера/типов/тестов подряд (повышай до сжигания Strike 3).
  2. **`PROMOTE_MAKER`**: вердикт `BLOCK` (или архитектурный `WARN`) по цепочке вызовов, гонкам, безопасности или архитектуре.
  3. **Неудачный ретрай**: правка через `send_message` после `BLOCK` не устранила дефект с 1-й попытки.
  4. **Скрытая сложность**: обнаружена межсервисная связность, гонка или auth/границы тенантов (T3).
- **Чистый пакет (Anti-Anchoring)**: передавай повышенному Maker **ТОЛЬКО** (а) ТЗ и контракты, (б) `git status -s` / `git diff` и (в) вывод тестов или таблицу `BLOCK` — **ВЫРЕЗАЙ** рассуждения предыдущего агента.

### 2.3. Скоростная 5-ролевая матрица и 3 режима исполнения (`teamwork` и `swarm` vs `invoke_subagent`)
`invoke_subagent` ограничен 4 coarse-алиасами (`flash_lite`, `flash`, `pro`, `inherit`) без точного API-параметра усилий. Для детерминированного контроля используй 3 режима:

| Роль в контуре | Назначение | Профиль модели и усилий | Скоростной инвариант |
|---|---|---|---|
| **1. Оркестратор** | `Sentinel`, `teamwork_orchestrator`, координатор `swarm` | **`<fast-workhorse-model> (High)`** | Диспетчеризация без задержек |
| **2. Исследователь / Аналитик** | `teamwork_explorer`, форензика, аудит архитектуры | **`<frontier-model> (Medium)`** | Глубокий анализ без задержек |
| **3. Разработчик / Тестировщик** | `teamwork_worker`, реализация фич/фиксов и тесты | **`<fast-workhorse-model> (High)`** | Быстрый цикл; промоут на `<frontier-model> (High)` по `Promote-on-Review` |
| **4. Ревьюеры любого вида** | `code-critic`, `teamwork_reviewer`, `Challenger`, `Victory Auditor` | **`<frontier-model> (High)`** | Максимальная мощность (кроме Pre-Dispatch `T1` Opt-In) |
| **5. Постановщик задания** | `teamwork_interviewer`, автор ТЗ / `DISPATCH.md` | **`<frontier-model> (Medium)`** | Чёткое ТЗ (пропуск по `[skip-interview]` при ясности `>=90%`) |

- **Прозрачность по вехам, анти-латентность и защита от зацикливания (`🟡`)**:
  1. **Быстрый старт `[skip-interview]`**: при ясности ТЗ `>=90%` начинай с `[skip-interview]`.
  2. **Инлайн-порог и `T0 Circuit-Breaker` (`🔴`)**: инлайн в Main Agent строго для простого Q&A (1 волна `<=3` чтений без скриптов/БД) и правок `<20` LOC; при выходе за 1 волну или нужде в расчётах/БД срабатывает `T0 Circuit-Breaker` с эскалацией в субагенты. Запрещён для аудита (`Zero-Fix-On-Audit`).
  3. **3 сценария и оркестраторы**: для фич (`>=3` файлов / `>500` LOC) и R&D (`>=2` треков, расчёты, БД; `03` §4) используй `teamwork`/`swarm` (Аналитики + Критик); для **прод-инцидентов** — облегчённый контур `03` §5 (`Collector -> Validator/Analyst -> Strong Reviewer` через `evidence.md` без коврового чтения кода до сбора фактов).
  4. **Шлюзы Knowledge-First и Cache-First**: передавай `knowledge_refs` в шапке; используй кэш при `>=75%` готовых данных.
  5. **Прозрачность по вехам (`🟡`)**: 1 краткая строка на старте волны и **переходах фаз** (`Survey -> Impl -> Critic -> Rework -> Victory`) со ссылками `[Role](conversation://<id>)` и зоной ответственности (без `04:50:` и `Waiting...`).
  6. **Непрерывный вотчдог ОС и аварийный 600s предохранитель (`🟡`)**: оркестраторы запускают `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-live-watch.py --transcript <child.jsonl> [--parent-transcript <self.jsonl>] --repo . --baseline <scratch>` без `--max-runtime` (`WaitMsBeforeAsync=500`, kill через `manage_task`). Коды 10..19 (включая `16: CHILD_FINISHED_SILENT` ~15с, `17: TOOL_WAIT_STALL` ~60с, `18: ORPHANED_CHILD_TASKS`, `19: NO_WRITE_TILT` — `>=35` тул-ходов с 0 правок, `--follow-children`) будят за ~1–2с; аварийный `schedule(DurationSeconds=600, TimerCondition='any')`. `PreToolUse` наследуется. **Неблокирующий Main Agent (`🔴`)**: главный чат **НИКОГДА** не ставит `schedule` (ни 180s, ни 600s) и не держит фоновые таймеры (в Queue Mode советуй Send Now / Alt+M, Send Immediately, /btw, split-вкладку). В `teamwork`/`swarm` `mpm-live-watch.py` и `600s schedule` живут **строго в фоновых оркестраторах** (`Sentinel`). В Mode 3 Main Agent также не ставит `schedule`, но при direct-вызове Maker запускает тихий `mpm-live-watch.py` (`WaitMsBeforeAsync=500`, коды 10..19, `--follow-children`), убивая его через `manage_task(kill)` по `send_message`.

- **Детализация 3 режимов исполнения**:
  1. **Режим 1 (`T0` Inline)**: прямое исполнение в Main Agent (простой Q&A за 1 волну `<=3` чтений без скриптов/БД, правка `<20` LOC; выход за 1 волну — `T0 Circuit-Breaker`; запрещён для аудита: `Zero-Fix-On-Audit`).
  2. **Режим 2 (Скоростная матрица через `teamwork` / нативный `swarm`)** (`🔴` для `T1..T3`, R&D и прод-инцидентов):
     - **`teamwork`** (`/teamwork`): для фич и исследований/аудита; матрица ролей, `Promote-on-Review` и `knowledge_refs` (`GEMINI.md`/`AGENTS.md`, `00-INDEX.md`, `memories.md`) в шапке `Prompt`; `[skip-interview]` при ясности `>=90%`. Pre-Dispatch `T1` Opt-In (`🟡`): при 4 критериях и 0 Hard Veto (`02` §4) воркер на `<fast-workhorse-model> (Low)`, Ревьюеры на `<frontier-model> (Low)`; вето -> `PROMOTE_REVIEWER -> <frontier-model> (High)` (+ `PROMOTE_MAKER`). Ревьюер дефолтно `<frontier-model> (High)`. Pre-Dispatch `T3`: при `async locks`, auth, форензике или миграциях воркер сразу на `<frontier-model> (High)`. Contract-First `DISPATCH`: `file_contracts` + `acceptance_checks` (`02` §2); scratch в `<appDataDir>/scratch/<slug>/`. Спавн `iter2` на `<frontier-model> (High)` при 2 сбоях Stage 3.5 или `BLOCK`; `.agents/teamwork/` в `.gitignore`. Git: `snapshot` до старта, ветка `teamwork/<slug>`, локальный коммит без push после `Victory PASS` (`secret-scan`), без blanket-очистки (`<scratch>/`, `created_paths.txt`).
     - **`swarm`**: `swarm{action:"add", name:"<role>", model:"<exact-model-id>", brief:"..."}` с `knowledge_refs`; промоут `swarm{action:"model", name:"<worker>", model:"<promoted-model-id>"}` на статусе `waiting`.
  3. **Режим 3 (Резервный `invoke_subagent`)**: связка Maker+Checker по `T1..T3`. При вызове Maker Main Agent запускает тихий `mpm-live-watch.py` (`WaitMsBeforeAsync=500`, коды 10..19) и делает `kill` при `send_message` (0 `schedule`).

- **Запрет постоянных schedule-кронов в интерактивном чате (`🔴`)**: выноси регулярные задачи в **Scheduled Automations (`~/.gemini/config/sidecars/`)**, мониторы с кодом — в git worktree.

## 3. Волновой параллелизм и проверка `<workspace>/.git` (`🔴`)
- **Волны**: (0) типы и контракты, (1) параллельные Maker со **строго непересекающимися `scope_allowlist`** (не параллелить зависимые файлы в общем дереве), (2) интеграция, тесты и Checker.
- **Проверка `<workspace>/.git` до worktree**: проверяй `.git` перед `Workspace="share"|"branch"`. В мультирепо без корневого `.git` используй `Workspace="inherit"` с раздельными папками или `git -C <subrepo> worktree add`. Промежуточные `wip:`-коммиты — **только** в изолированных worktree.

## 4. Батчинг, шлюз Stage 3.5 и тёплое vs повышенное делегирование
| Механизм | Правило |
|---|---|
| **Шлюз Knowledge-First Boot (`🔴`)** | Передавать `knowledge_refs` в HSDF/брифах. Воркеры ОБЯЗАНЫ читать `GEMINI.md`/`AGENTS.md`, `00-INDEX.md`, `memories.md` до поиска; пропускать обзорные волны |
| **Протокол чтения Read-Once & референсы (`🟡`)** | Соблюдать §5: Read-Once (без дублей), файлы <=800 строк за 1 вызов, Grep-Before-Read (>400 строк), переход по кодовым ссылкам (import/callers) и grep/DRY-аудит |
| **Связный батчинг** | Объединять `реализация + lint + typecheck + тесты + сырой вывод` в `5–7` крупных делегирований вместо `20+` микро-вызовов |
| **Шлюз Cache-First (`🟡`)** | При `>=75%` данных в кэше/scratch запрещено считать с нуля — резать/рендерить инлайн или хелпером `T1` (`Low/Medium`) |
| **Шлюз Stage 3.5** | Maker **ОБЯЗАН** пройти сборку, линтер, проверку типов и тесты до вызова Checker |
| **Тёплый `send_message` (`WARM_FIX`)** | `send_message(Recipient=conversationId)` **только** для механических правок (1 ход) без смены модели |
| **Свежий `invoke_subagent` (Promote)** | Свежий субагент при смене роли (`Research -> Maker`, `Maker -> Critic`), расширении скоупа или `PROMOTE_MAKER` (+1/+2 ур.) с чистым пакетом |
| **Проверка ложной живучести** | Инспектировать хвост `transcript.jsonl` (не только `lastStepTime`), ловя циклы `The stream was interrupted` от овер-размерных вызовов `write_file` |
| **Анти-петля ретрансляции статусов (`🔴`)** | `<SYSTEM_MESSAGE>` из `teamwork`/`swarm`: отвечать 1 дельта-предложением без таймстампов (`04:50:`), заголовков и `Waiting...`. 1 сообщение -> 1 факт, 0 спекуляций, 0 тул-вызовов |
| **Финальная приёмка и Zero-Fix-On-Audit (`🔴`)** | Main Agent принимает итог, но **НИКОГДА** не правит код/тесты сам по `BLOCK`/`WARN` (лазейка `T0` закрыта). Строго по `Rework Routing`: `WARM_FIX` -> Maker через `send_message`; `PROMOTE_MAKER` -> свежий Maker; `PROMOTE_REVIEWER` -> повышенный Checker; реаудит до `APPROVE`. Правка вручную — только по запросу юзера |
| **Пост-приёмочная уборка субагентов (Subagent Reap, `🔴`)** | При `manage_subagents(list)`, если ребёнок остался в `waiting_for_dependents`, предупредить и вызвать `kill`; после `APPROVE` вызвать `manage_subagents(list)` и `kill`/`kill_all` завершившихся воркеров |
| **Пост-задачный Wiki Sync (`🔴`)** | После `APPROVE`/`PASS` в репо с `.agents/knowledge/` запускать фоновый `run_workflow` (`<mpm-scripts>/wiki_sync_workflow.py`, `WaitMsBeforeAsync=0`) по `04` §5 (Аналитик -> Редактор <-> Ревьюер; без занятия Main Agent) |
| **Делегирование деплоя (`Deploy/Verify Runner`, `🟡`)** | Тяжёлые пост-аудитные операции (`build / docker / Cloud Build / kubectl rollout / live verify` >30–60с) после `APPROVE` делегировать субагенту (`Deploy/Verify Runner`) или вести в `teamwork`, не занимая Main Agent на 30 мин |

## 5. Протокол `Read-Once` и чтения по референсам (`🟡`)

### 5.1. Калибровка области чтения по типу задачи (без «выстрелов в ногу»)
- **Разработка / фикс бага**: читать файлы `scope_allowlist`, тесты и **любые реальные референсы** (`import`, базовые классы, интерфейсы, методы, типы/конфиги) на всю глубину цепочки. Запрещены чтения «на всякий случай» (чужие модули, конфиги, слепые `ls -la`).
- **Общий анализ / аудит DRY**: кросс-модульный `grep -rn` и чтение базы знаний/кода **без ограничений** — через `00-INDEX.md` + `grep -rn`, читая найденные диапазоны.

### 5.2. 4 правила против дублей и лишних шагов
| Правило | Требование | Нарушение |
|---|---|---|
| **1. `Read-Once` (без повторов)** | Читать диапазон `(file, lines)` **ровно 1 раз**, сохраняя контекст | Повторный `read_file` неизменённого файла в том же контексте |
| **2. Без нарезки по 100 строк** | Модули `<=600–800` строк читать за **1** `read_file` (лимит — `800` строк) | Чтение кусками `1-100`, `101-200`, `201-350` |
| **3. `Grep-Before-Read` (>400 строк)** | В файлах `>400` строк сначала **1** `grep -n` по символу, затем **1** точечный `read_file` | Слепое чтение файла `>400` строк с 1 строки без grep |
| **4. Contract-First `DISPATCH` и якоря (`Explorer -> Developer`)** | Артефакты `Explorer`/`Task Setter` (`handoff.md`, `DISPATCH.md`) передают `read_anchors:`, `file_contracts:` и `acceptance_checks` для старта без холодного переисследования | Игнорирование контрактов/якорей или запрет перехода по коду |

## 6. Активный Watchdog, ранний тильт и откат (`🔴`)

### 6.1. Pre-Wave снимок рабочего дерева
- Для параллельных правок предпочитать изолированный `Workspace="share"`.
- В `Workspace="inherit"` перед воркерами снять снимок: `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py snapshot --repo . --out <scratch>` (`baseline-meta.json`, `untracked`, SHA `git stash create`, `pre-wave-backup.tar.gz`). Без git копировать `scope_allowlist` в `<scratch>/pre-wave-backup/`.

### 6.2. 3-точечный аудит комы и тильта
При сигнале `mpm-live-watch`, смене фазы или 600s таймера не верь только `progress.md` или `lastStepTime`:
1. **Кома и цикл ошибок**: проверь хвост `transcript.jsonl` и `ps`/`manage_task`. При простое `>=3–4` мин без сборки/теста или `>=2` одинаковых ошибках (`stream interrupted`) -> **мгновенный `kill` + респаун** (`PROMOTE_MAKER` при повторе).
2. **Ранний тильт**: `>=10–15` шагов без прогресса, срыв `Read-Once`, осцилляция диффа или ослабление тестов -> **мгновенный `kill` + промоут/декомпозиция**.
3. **`Scope-Escape & Deletion Kill Switch`**: выполнить `mpm-git-guard.py audit --repo . --baseline <scratch>` и проверить команды. Правка вне `scope_allowlist`, удаление файлов снимка или запрет (`git clean`, `git reset --hard`, `git restore`, `rm`) -> **мгновенный `kill` + `mpm-git-guard.py restore`** (откат WIP из архива!).
