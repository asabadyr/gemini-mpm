---
trigger: always_on
description: "Пре-триаж сложности, T0 Circuit-Breaker, 3 режима (T0/teamwork/swarm/invoke), Maker<Checker, Zero-Fix-On-Audit, Promote-on-Review, mpm-live-watch (10..18), Task Drain/Reap, 600s предохранитель, Pre-Wave снимок, Read-Once."
---

# Протокол оркестрации и субагентов (`01`)

## 1. Лестница эскалации и 3 режима исполнения
| Режим / Уровень | Признаки и сценарии | Механизм и оркестрация |
|---|---|---|
| **Режим 1: `T0` Inline** | Статус, простой Q&A из `00-INDEX`/`memories` или 1 волны `<=3` чтений (0 скриптов/БД/кластера), правка `<20` LOC | В **Main Agent** (ноль оверхеда). При выходе за 1 волну — стоп (`T0 Circuit-Breaker`). Запрещён для правок аудита (`Zero-Fix-On-Audit`). |
| **Режим 2: Точные модели (`teamwork` / `swarm`)** *(Основной)* | Исследования/аудит (`>=2` треков, скрипты, БД, кластер) и код (`20–500+` LOC, тесты) | **`teamwork`** (`/teamwork`) или **нативный `swarm`** (параллельные Аналитики + Критик; снят перекос «только код»). Матрица ролей в шапке, `[skip-interview]` при ясности `>=90%`, заверши ход Main Agent. |
| **Режим 3: Резервный `invoke_subagent`** | Задачи без матрицы точных моделей или при недоступности Режима 2 | Связка **Maker + Checker** через `invoke_subagent(Model=...)` по `T1..T3`. Кратко озвучить план и сразу завершить ход. |

## 2. Асимметричная связка Maker–Checker и маршрутизация Model + Effort (`🔴`)
Любой нетривиальный цикл требует **минимум 2 субагентов**: **Maker** (исследует/пишет код/тесты) + **Checker** (независимый `code-critic` или ревьюер на `pro`/`inherit`, проверяющий дифф, цепочки вызовов, тесты и правила).

- **Запрет самоправки после ревью (`Zero-Fix-On-Audit`, `🔴`)**: в связке `Maker -> Checker` ни Main Agent, ни Оркестратор **НЕ ВПРАВЕ** сами править код/тесты по `BLOCK`/`WARN`. Лазейка `T0` закрыта (даже при `<20` LOC; исключение — прямой запрос юзера). Исполняй `Rework Routing`: `WARM_FIX` -> Maker через `send_message`, `PROMOTE_MAKER` -> свежий повышенный Maker, `PROMOTE_REVIEWER` -> повышенный Checker; реаудит до `APPROVE` обязателен.
- **Явное переопределение `Model='inherit'` (`🔴`)**: **НИКОГДА** не опускай `Model` и не ставь Maker дефолтный `inherit`/`pro` + `Effort: High`. Воркеры работают на **1–2 уровня НИЖЕ максимума** (`flash_lite`/`flash`), сохраняя `pro` + `High` для `code-critic` и T3.

### 2.1. Матрица выбора уровня (T0..T3), Пре-триаж сложности и T0 Circuit-Breaker (`🔴`)
- **Пре-триаж сложности и `T0` Circuit-Breaker (`🔴`)**: до вызова тулов оцени задачу: простой Q&A (`T0`) — строго из `00-INDEX`/`memories` или 1 волны `<=3` чтений (0 скриптов/БД/кластера). Если нужно `>=2` треков, расчёты, БД/`kubectl`, трассировка `>400` LOC или поиск бага — это кампания (Режим 2/3). Если начатый `T0` не сошёлся за 1 волну `<=3` чтений — срабатывает **`T0 Circuit-Breaker`**: прерви инлайн-работу Main Agent и передай задачу в `teamwork`/`swarm` или Maker+Checker.

| Уровень сложности | Исполнитель / `Model` | Заголовок `Effort:` | Целевая нагрузка и критерии применимости |
|---|---|---|---|
| **T0 Inline** | Main Agent (0 субагентов) | *(без субагента)* | Простой Q&A (1 волна `<=3` чтений, 0 скриптов/БД/кластера), статус, правка `<20` LOC (запрещён для аудита: `Zero-Fix`) |
| **T1 Лёгкий (-2 ур.)** | `flash_lite` | `Effort: Low` | Нулевая неоднозначность, 1–3 файла, механические правки, grep символов/логов, сверка доков |
| **T2a Стандарт-Low (-1.5 ур.)** | `flash` | `Effort: Low` | Чёткое ТЗ и паттерн, 1–3 файла (`20–120` LOC), один модуль, CRUD/багфикс, простые тесты |
| **T2b Стандарт-Med (-1 ур.)** | `flash` | `Effort: Medium` | 2–6 файлов (`100–400` LOC), вынос интерфейсов/DRY, чанк `<=200` LOC, тесты, исследования/аудит |
| **T3 Глубокий / Max (Топ)** | `pro` (или `inherit`) | `Effort: High` | Обязателен для `code-critic`; для Maker — **ТОЛЬКО** на конкурентности, auth/крипто/тенантах, сложной форензике или Promote-on-Review |

- **Выбор в пользу младшего уровня (Downward Tie-Breaker)**: на границе T1/T2a или T2b/T3 (вне auth, крипто, гонок, миграций) стартуй на **1 уровень ниже** — `code-critic` (`pro` + `High`) проверит дифф и повысит модель.

### 2.2. Динамическое повышение модели по итогам ревью шагов (Promote-on-Review)
- **Ограничение платформы**: модель фиксируется в `conversationId` (`send_message` не меняет её). Тёплый `send_message` — **ТОЛЬКО** для `WARM_FIX` (механические правки); для смены `Model` (+1/+2 ур.) — свежий `invoke_subagent`.
- **4 триггера повышения** (Stage 3.5, ревью волн, вердикты `code-critic`):
  1. **Пробуксовка Stage 3.5**: 2 подряд сбоя линтера/типов/тестов на одной задаче (повышай до сжигания Strike 3).
  2. **`PROMOTE_MAKER`**: вердикт `BLOCK` (или архитектурный `WARN`) из-за цепочки вызовов, гонок, безопасности или архитектуры.
  3. **Неудачный ретрай**: правка через `send_message` после `BLOCK` не устранила дефект с 1-й попытки.
  4. **Скрытая сложность**: обнаружена межсервисная связность, гонка или auth/границы тенантов (T3).
- **Чистый пакет (Anti-Anchoring)**: передавай повышенному Maker **ТОЛЬКО** (а) ТЗ и контракты, (б) `git status -s` / `git diff` и (в) вывод тестов или таблицу `BLOCK` — **ВЫРЕЗАЙ** рассуждения предыдущего агента.

### 2.3. Скоростная 5-ролевая матрица и 3 режима исполнения (`teamwork` и `swarm` vs `invoke_subagent`)
`invoke_subagent` ограничен 4 coarse-алиасами (`flash_lite`, `flash`, `pro`, `inherit`) без точного API-параметра усилий. Для детерминированного контроля используй 3 режима:

| Роль в контуре | Назначение | Профиль модели и усилий | Скоростной инвариант |
|---|---|---|---|
| **1. Оркестратор** | `Sentinel`, `teamwork_orchestrator`, координатор `swarm` | **`<fast-workhorse-model> (High)`** | Диспетчеризация без задержек |
| **2. Исследователь / Аналитик** | `teamwork_explorer`, форензика, аудит архитектуры | **`<frontier-model> (Medium)`** | Глубокий анализ без лишних задержек |
| **3. Разработчик / Тестировщик** | `teamwork_worker`, реализация фич/фиксов и тесты | **`<fast-workhorse-model> (High)`** | Быстрый цикл; промоут на `<frontier-model> (High)` по `Promote-on-Review` |
| **4. Ревьюеры любого вида** | `code-critic`, `teamwork_reviewer`, `Challenger`, `Victory Auditor` | **`<frontier-model> (High)`** | Максимальная мощность (кроме Pre-Dispatch `T1` Opt-In) |
| **5. Постановщик задания** | `teamwork_interviewer`, автор ТЗ / `DISPATCH.md` | **`<frontier-model> (Medium)`** | Чёткое ТЗ (пропуск по `[skip-interview]` при ясности `>=90%`) |

- **Прозрачность по вехам, анти-латентность и защита от зацикливания (`🟡`)**:
  1. **Быстрый старт `[skip-interview]`**: при ясности ТЗ `>=90%` начинай с `[skip-interview]`.
  2. **Инлайн-порог и `T0 Circuit-Breaker` (`🔴`)**: инлайн в Main Agent строго для простого Q&A (1 волна `<=3` чтений без скриптов/БД/кластера) и правок `<20` LOC; при выходе за 1 волну или нужде в расчётах/БД срабатывает `T0 Circuit-Breaker` с эскалацией в субагенты. Запрещён для аудита (`Zero-Fix-On-Audit`).
  3. **Выбор оркестратора**: для кампаний `>=3` файлов / `>500` LOC, а также исследований/аудита (`>=2` треков, расчёты, БД, кластер) используй `teamwork` (Research/Audit) или нативный `swarm` (параллельные Аналитики + Критик); снят перекос «teamwork только для кода».
  4. **Шлюзы Knowledge-First и Cache-First**: передавай `knowledge_refs` в шапке; используй кэш при `>=75%` готовых данных.
  5. **Прозрачность по вехам (`🟡`)**: 1 краткая строка на старте волны и **переходах фаз** (`Survey -> Impl -> Critic -> Rework -> Victory`) со ссылками `[Role](conversation://<id>)` и зоной ответственности (без `04:50:` и `Waiting...`).
  6. **Непрерывный вотчдог ОС и аварийный 600s предохранитель (`🟡`)**: оркестраторы запускают `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-live-watch.py --transcript <child.jsonl> [--parent-transcript <self.jsonl>] --repo . --baseline <scratch>` без `--max-runtime` (`WaitMsBeforeAsync=500`, kill через `manage_task`). Коды 10..18 (включая `16: CHILD_FINISHED_SILENT` ~15с, `17: TOOL_WAIT_STALL` ~60с, `18: ORPHANED_CHILD_TASKS`, `--follow-children`) будят за ~1–2с; аварийный `schedule(DurationSeconds=600, TimerCondition='any')`. `PreToolUse` наследуется. **Неблокирующий Main Agent (`🔴`)**: главный чат **НИКОГДА** не ставит `schedule` (ни 180s, ни 600s) и не запускает вотчдоги при `teamwork`/`swarm` (в Queue Mode советуй Send Now / Alt+M, Send Immediately, /btw, split-вкладку); `mpm-live-watch.py` и `600s schedule` живут **строго в фоновых оркестраторах** (`teamwork_orchestrator` / `Sentinel`). В Mode 3 также 0 `schedule` на Main Agent.

- **Детализация 3 режимов исполнения**:
  1. **Режим 1 (`T0` Inline)**: прямое исполнение в Main Agent (простой Q&A за 1 волну `<=3` чтений без скриптов/БД/кластера, правка `<20` LOC; при выходе за 1 волну — `T0 Circuit-Breaker`; запрещён для замечаний аудита: `Zero-Fix-On-Audit`).
  2. **Режим 2 (Скоростная матрица через `teamwork` / нативный `swarm`)** (`🔴` для `T1..T3` и Research/Audit):
     - **`teamwork`** (`/teamwork`): для фич и исследований/аудита; матрица ролей, `Promote-on-Review` и `knowledge_refs` (`GEMINI.md`/`AGENTS.md`, `00-INDEX.md`, `memories.md`) в шапке `Prompt`; `[skip-interview]` при ясности `>=90%`. Pre-Dispatch `T1` Opt-In (`🟡`): при 4 критериях и 0 Hard Veto (`02` §4) воркер на `<fast-workhorse-model> (Low)`, Ревьюеры на `<frontier-model> (Low)`; вето -> `PROMOTE_REVIEWER -> <frontier-model> (High)` (+ `PROMOTE_MAKER`). Ревьюер по дефолту `<frontier-model> (High)`. Pre-Dispatch `T3` Escalation: при `async locks`, auth, сложной форензике или миграциях БД воркер сразу на `<frontier-model> (High)`. Contract-First `DISPATCH`: `file_contracts` + неизменяемые `acceptance_checks` (`02` §2); scratch в `<appDataDir>/scratch/<slug>/`. Спавн `iter2` на `<frontier-model> (High)` при 2 сбоях Stage 3.5 или `BLOCK`; `.agents/teamwork/` в `.gitignore`. Git: `mpm-git-guard.py snapshot` до старта, ветка `teamwork/<slug>`, локальный коммит без push после `Victory PASS` (`mpm-git-guard.py secret-scan`), без blanket-очистки (`<scratch>/`, `created_paths.txt`).
     - **`swarm`**: `swarm{action:"add", name:"<role>", model:"<exact-model-id>", brief:"..."}` с `knowledge_refs`; промоут `swarm{action:"model", name:"<worker>", model:"<promoted-model-id>"}` на статусе `waiting`.
  3. **Режим 3 (Резервный `invoke_subagent`)**: при отсутствии требований к точным моделям по шкале `T1..T3`.

- **Запрет постоянных schedule-кронов в интерактивном чате (`🔴`)**: выноси регулярные задачи в **Scheduled Automations (`~/.gemini/config/sidecars/`)**, мониторы с кодом — в git worktree.

## 3. Волновой параллелизм и проверка `<workspace>/.git` (`🔴`)
- **Волны**: (0) типы и контракты, (1) параллельные Maker со **строго непересекающимися `scope_allowlist`** (не параллелить зависимые файлы в общем дереве), (2) интеграция, тесты и Checker.
- **Проверка `<workspace>/.git` до worktree**: проверяй `.git` перед `Workspace="share"|"branch"`. В зонтичных мультирепо без корневого `.git` используй `Workspace="inherit"` с непересекающимися папками или `git -C <subrepo> worktree add`. Промежуточные `wip:`-коммиты — **только** в изолированных worktree.

## 4. Батчинг, шлюз Stage 3.5 и тёплое vs повышенное делегирование
| Механизм | Правило |
|---|---|
| **Шлюз Knowledge-First Boot (`🔴`)** | Передавать `knowledge_refs` в HSDF/брифах. Воркеры ОБЯЗАНЫ читать `GEMINI.md`/`AGENTS.md`, `00-INDEX.md`, `memories.md` до поиска; пропускать обзорные волны при описанной архитектуре |
| **Протокол чтения Read-Once & референсы (`🟡`)** | Соблюдать §5: Read-Once (без дублей), файлы <=800 строк за 1 вызов, Grep-Before-Read (>400 строк), переход по кодовым ссылкам (import/callers) и grep/DRY-аудит |
| **Связный батчинг** | Объединять `реализация + lint + typecheck + тесты + сырой вывод` в `5–7` крупных делегирований вместо `20+` микро-вызовов |
| **Шлюз Cache-First (`🟡`)** | При `>=75%` данных в кэше/scratch запрещено считать с нуля — резать/рендерить инлайн или хелпером `T1` (`Low/Medium`) |
| **Шлюз Stage 3.5** | Maker **ОБЯЗАН** пройти сборку, линтер, проверку типов и тесты до вызова Checker |
| **Тёплый `send_message` (`WARM_FIX`)** | `send_message(Recipient=conversationId)` **только** для механических правок (1 ход) без смены модели |
| **Свежий `invoke_subagent` (Promote)** | Свежий субагент при смене роли (`Research -> Maker`, `Maker -> Critic`), расширении скоупа или `PROMOTE_MAKER` (+1/+2 ур.) с чистым пакетом |
| **Проверка ложной живучести** | Инспектировать хвост `transcript.jsonl` (не только `lastStepTime`), ловя циклы `The stream was interrupted` от овер-размерных вызовов `write_file` |
| **Анти-петля ретрансляции статусов (`🔴`)** | `<SYSTEM_MESSAGE>` из `teamwork`/`swarm`: отвечать 1 дельта-предложением без таймстампов (`04:50:`), заголовков и `Waiting...`. 1 сообщение -> 1 факт, 0 спекуляций, 0 тул-вызовов |
| **Финальная приёмка и Zero-Fix-On-Audit (`🔴`)** | Main Agent принимает итог, но **НИКОГДА** не правит код/тесты сам по `BLOCK`/`WARN` от Checker (лазейка `T0` закрыта). Строго по `Rework Routing`: `WARM_FIX` -> Maker через `send_message`; `PROMOTE_MAKER` -> свежий повышенный Maker; `PROMOTE_REVIEWER` -> повышенный Checker; реаудит до `APPROVE`. Правка вручную — только по запросу юзера |
| **Пост-приёмочная уборка субагентов (Subagent Reap, `🔴`)** | При `manage_subagents(Action="list")`, если ребёнок остался в `waiting_for_dependents`, немедленно предупредить и вызвать `kill`; после финального `APPROVE` вызвать `manage_subagents(Action="list")` и `kill`/`kill_all` завершившихся воркеров |
| **Пост-задачный Wiki Sync (`🔴`)** | После `APPROVE`/`PASS` задачи в проекте с `.agents/knowledge/` запускать фоновый `run_workflow` (`<mpm-scripts>/wiki_sync_workflow.py`, `WaitMsBeforeAsync=0`) по `04` §5 (Аналитик -> Редактор <-> Ревьюер; без занятия Main Agent) |

## 5. Протокол `Read-Once` и чтения по референсам (`🟡`)

### 5.1. Калибровка области чтения по типу задачи (без «выстрелов в ногу»)
- **Разработка / фикс бага**: читать файлы `scope_allowlist`, тесты и **любые реальные референсы по коду** (`import`, базовые классы, интерфейсы, вызывающие/вызываемые методы, типы/конфиги) на всю глубину цепочки. Запрещены чтения «на всякий случай» (несвязанные модули, чужие конфиги, слепые `ls -la`).
- **Общий анализ / аудит DRY**: кросс-модульный `grep -rn` и чтение базы знаний/кода **без ограничений** — начинать с `00-INDEX.md` + `grep -rn`, читая совпавшие диапазоны.

### 5.2. 4 правила против дублей и лишних шагов
| Правило | Требование | Нарушение |
|---|---|---|
| **1. `Read-Once` (без повторов)** | Читать диапазон `(file, lines)` **ровно 1 раз**, сохраняя контекст | Повторный `read_file` неизменённого файла в том же контексте |
| **2. Без нарезки по 100 строк** | Модули `<=600–800` строк читать за **1** `read_file` (лимит — `800` строк) | Чтение кусками `1-100`, `101-200`, `201-350` |
| **3. `Grep-Before-Read` (>400 строк)** | В файлах `>400` строк сначала **1** `grep -n` по символу, затем **1** точечный `read_file` | Слепое чтение файла `>400` строк с 1 строки без grep |
| **4. Contract-First `DISPATCH` и якоря (`Explorer -> Developer`)** | Артефакты `Explorer`/`Task Setter` (`handoff.md`, `DISPATCH.md`) передают `read_anchors:`, `file_contracts:` и неизменяемые `acceptance_checks` для старта без холодного переисследования | Игнорирование готовых контрактов/якорей или запрет перехода по коду |

## 6. Активный Watchdog, ранний тильт и откат (`🔴`)

### 6.1. Pre-Wave снимок рабочего дерева
- Для параллельных правок предпочитать изолированный `Workspace="share"`.
- В `Workspace="inherit"` перед воркерами снять снимок: `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py snapshot --repo . --out <scratch>` (`baseline-meta.json`, `baseline-untracked.txt`, SHA `git stash create`, `pre-wave-backup.tar.gz`). Без git архивировать `scope_allowlist` в `<scratch>/pre-wave-backup/`.

### 6.2. 3-точечный аудит комы и тильта
При срабатывании `mpm-live-watch`, смене фазы или аварийного `600s` таймера не полагайся только на `progress.md` или `lastStepTime`:
1. **Кома и цикл ошибок**: проверь хвост `transcript.jsonl` и процесс через `ps`/`manage_task`. При простое `>=3–4` мин без сборки/теста либо `>=2` одинаковых ошибках подряд (`stream interrupted`, путь артефакта) -> **мгновенный `kill` + респаун** (`PROMOTE_MAKER` при повторе).
2. **Ранний тильт**: `>=10–15` шагов без видимого прогресса, срыв `Read-Once`, осцилляция диффа или ослабление тестов -> **мгновенный `kill` + декомпозиция или промоут модели**.
3. **`Scope-Escape & Deletion Kill Switch`**: выполнить `mpm-git-guard.py audit --repo . --baseline <scratch>` и проверить `transcript.jsonl`. Правка вне `scope_allowlist`, удаление файлов снимка или запрещённая команда (`git clean`, `git reset --hard`, `git checkout --`, `git restore`, `rm`) -> **мгновенный `kill` + `mpm-git-guard.py restore`** (восстанавливает WIP из архива!).
