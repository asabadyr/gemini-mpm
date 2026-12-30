---
trigger: always_on
description: "Пре-триаж, T0 Circuit-Breaker, 3 режима и 6 треков (kit-orchestration), отвод 1-3 файлов, S1/S2, Maker<Checker, Zero-Fix, Echo open_board, mpm-live-watch (10..20) + JUSTIFICATION_CHECK, Task Drain/Reap, Deploy Runner, 600s, Pre-Wave, Read-Once."
---

# Протокол оркестрации и субагентов (`01`)

## 1. Лестница эскалации, 3 режима и маршрутизация треков
| Режим | Признаки и сценарии | Механизм |
|---|---|---|
| **1: `T0` Inline** | Статус, простой Q&A (`00-INDEX`/`memories` или 1 волна `<=3` чтений, 0 скриптов/БД/кластера), правка `<20` LOC вне `S1` | В **Main Agent** (0 оверхеда). Выход за 1 волну -> **`T0 Circuit-Breaker`**. Запрещён для аудита (`Zero-Fix-On-Audit`). |
| **2: Точные модели (`teamwork`/`/swarm`)** | Фичи (`>3` файлов), неясные ТЗ (`<90%`), R&D (`>=2` треков, `03` §4), прод-инциденты (`03` §5), Треки 4–6 (скилл **`kit-orchestration`**) | При ясности `<90%` — `/kit-brainstorm` ДО `/plan` или `/grill-me`; матрица ролей и `knowledge_refs` в шапке; `[skip-interview]` при ясности `>=90%`. **Детерминированные задачи 1–3 файлов не гонять в `teamwork`** (§2.3). |
| **3: Резервный `invoke_subagent`** | Детерминированные правки **1–3 файлов** или задачи без точной матрицы / недоступности Режима 2 | **Maker + Checker (`code-critic`)** по `T1..T3` (`S1`/`S2`) + сессионный `mpm-live-watch` и чек `manage_task(list)`. |

## 2. Асимметричная связка Maker–Checker и маршрутизация Model + Effort (`🔴`)
Нетривиальный цикл требует **минимум 2 субагентов**: **Maker** (код/тесты) + **Checker** (`code-critic` / ревьюер на `pro`/`inherit` + `High`).
- **`Zero-Fix-On-Audit` (`🔴`)**: в контуре `Maker -> Checker` Main Agent и Оркестратор **НЕ ВПРАВЕ** сами править код/тесты/конфиги по `BLOCK`/`WARN` (`T0 <20` LOC закрыт; кроме прямой команды юзера). Строго `Rework Routing`: `WARM_FIX` -> Maker через `send_message`, `PROMOTE_MAKER` -> свежий повышенный Maker, `PROMOTE_REVIEWER` -> повышенный Checker; реаудит до `APPROVE`.
- **Переопределение `Model='inherit'` (`🔴`)**: **НИКОГДА** не опускай `Model` и не ставь Maker дефолтный `inherit`/`pro` + `High` вне `T3`/`S1`/`S2`.

### 2.1. Пре-триаж сложности (`T0..T3`), `T0 Circuit-Breaker` и `S1`/`S2` (`🔴`)
- **Пре-триаж и `T0 Circuit-Breaker` (`🔴`)**: до вызова тулов оцени сложность. `T0` — строго `00-INDEX`/`memories` или 1 волна `<=3` чтений (0 скриптов/БД/трассировки `>400` LOC). При выходе за 1 волну — **немедленно прерви инлайн** (`T0 Circuit-Breaker`) и передай в Режим 2/3.
- **Матрица чувствительности `S1`/`S2` (`🔴`, `02` §4)**: 6 доменов `S1` (конкурентность/локи, auth/крипто/тенанты, финансовая/торговая риск-математика, DDL/неэфемерные бэкфиллы/K8s, необратимые внешние эффекты, мета-гарды/хуки) и триггер `S2` **безусловно идут на `T3` / `<frontier-model> (High)`** (без даунгрейда и без лазейки бэкфиллов!). Пропуски вроде `tenantId` не дают `T1`.

| Уровень | `Model` | `Effort` | Критерии применимости |
|---|---|---|---|
| **T0 Inline** | *(Main Agent)* | — | Простой Q&A (1 волна `<=3` чтений, 0 скриптов/БД), статус, правка `<20` LOC вне `S1`/аудита |
| **T1 Лёгкий** | `flash_lite` | `Low` | 0 логики, 0 `S1`/`S2`, `<=3–5` доков/текстов/версий (`02` §4) |
| **T2a Стандарт-Low** | `flash` | `Low` | Чёткое ТЗ, 1–3 файла (`20–120` LOC), 1 модуль, CRUD/тесты вне `S1` |
| **T2b Стандарт-Med** | `flash` | `Medium` | 2–6 файлов (`100–400` LOC), DRY/чанки `<=200` LOC, тесты, форензика вне `S1` |
| **T3 Глубокий (Топ)** | `pro`/`inherit` | `High` | Всегда для `code-critic`; Maker — для **`S1`/`S2`**, Трека 5 или `Promote-on-Review` |

- **Downward Tie-Breaker**: на границе T1/T2a или T2b/T3 (вне `S1`/`S2`) стартуй на 1 ур. ниже — `code-critic` (`pro` + `High`) отловит промахи.

### 2.2. Повышение модели (`Promote-on-Review`)
- Модель фиксирована в `conversationId` (`send_message` — только `WARM_FIX` за 1 ход; смена модели -> свежий `invoke_subagent`).
- **4 триггера**: (1) 2 сбоя Stage 3.5 подряд; (2) `PROMOTE_MAKER`; (3) провал `WARM_FIX` с 1-й попытки; (4) скрытая сложность `S1`/T3.
- **Anti-Anchoring**: передавай повышенному Maker **ТОЛЬКО** ТЗ/контракты, `git status -s` / `git diff` и вывод тестов/`BLOCK` (**вырезая** рассуждения старого воркера).

### 2.3. Скоростная 5-ролевая матрица и операционные инварианты
В Режиме 2 (`teamwork`/`/swarm`) слоты `FAST`/`WORKHORSE`/`FRONTIER` резолвит `scripts/mpm-models.py` (`~/.gemini/config/mpm-models.json`, TTL `7d`: `init|resolve|ingest|approve|override|status|diff` — автовыбор `FAST`/`WORKHORSE` с `user_overrides`, `approve` на `FRONTIER`/депрекации; если `stale`/отсутствует, агент обновляет раз/7д через `search_web`+`ingest` [0 кронов]); Оркестратор меняет модель/`effort` без снижения `S1`/`S2` и `FRONTIER`:

| Роль | Назначение | Модель и усилия | Инвариант |
|---|---|---|---|
| **1. Оркестратор** | `Sentinel`, `teamwork_orchestrator`, координатор `swarm` | **`<workhorse-model> (High)`** | Диспетчеризация без задержек |
| **2. Сборщик/Разведчик vs Аналитик** | Сбор данных/логов/инвентаря -> **`<fast-model> (Medium)`** (`Low` 1–2 ист.); синтез (`Validator`, глубокий R&D) -> **`<frontier-model> (Medium)`** | По типу задачи | Оркестратор регулирует `effort` |
| **3. Разработчик/Тестировщик** | `teamwork_worker`, код/тесты (`S1`/Трек 5 -> `frontier High`) | **`<workhorse-model> (High)`** | Промоут на `<frontier-model> (High)` по `Promote-on-Review` |
| **4. Ревьюеры** | `code-critic`, `teamwork_reviewer`, `Challenger`, `Victory Auditor` | **`<frontier-model> (High)`** | Макс. строгость (кроме `T1` Opt-In в `02` §4) |
| **5. Постановщик ТЗ** | `teamwork_interviewer`, автор ТЗ / `DISPATCH.md` | **`<frontier-model> (Medium)`** | Пропуск по `[skip-interview]` при ясности `>=90%` |

- **Правила Режима 2 и 3 (полные плейбуки — в скилле `kit-orchestration`)**:
  1. **Неизменяемость `teamwork` и отвод 1–3 файлов (`🔴`)**: граф `TypeName="teamwork"` встроен (`[skip-interview]`). Детерминированные правки **1–3 файлов** веди через **Режим 3** или **`/swarm`**, без оверхеда `teamwork`. Для UI-видимости воркеров предпочитай `/swarm` (`open_board`, при `disable-model-invocation: true`). В `teamwork` передавай матрицу, `S1`/`S2` и `knowledge_refs` в шапке (прямые `[Role](conversation://<child-id>)` на листья/`code-critic`), `DISPATCH.md`, `.agents/teamwork/` в `.gitignore`, коммит — `snapshot -> teamwork/<slug> -> secret-scan -> локально без push`.
  2. **Треки 4–6 (`kit-orchestration`)**: **Трек 4 (Деплой/Инфра)** — `Pre-Flight` (`frontier High`) + Prod-gate + `Deploy Runner` (`<workhorse-model> (High)`, стоп и эскалация при сбое!) + `Post-Deploy Verifier` (`frontier High`); **Трек 5 (Миграции/Бэкфиллы)** — все этапы строго `<frontier-model> (High)`; **Трек 6 (Кросс-репо/Транскрипт форензика)** — `Index Surveyor` (`rg`/`grep` + редакция секретов -> `search_targets.json`) -> Аналитики -> Верификатор.
  3. **Нативный `/swarm`, Tool-First `open_board` и ротация контекста (`🔴`)**: вызывай `swarm` ТОЛЬКО по явному `/swarm`, в активном рое или по скиллу; загрузи `swarm_pane` (`plan.json`), пинь модели по матрице + `S1`/`S2` (`share` для пишущих, `inherit` для читателей/верификаторов), повышай через `swarm{action:"model"}` на `waiting`. **Tool-First `open_board` (`🔴`)**: сначала выполни `swarm(add)`/`swarm(model)`/`post_message` + `swarm_wait` молча (без текста), и ТОЛЬКО после возврата тулов выводи `"Запускаю..."`/`"Launching..."` + точный `open_board` дословно на отдельной строке (Wave 1, каждый переход фазы, статус-ответы; вне `/swarm` используй `[Role](conversation://<id>)`, не выдумывай `sidecar://`). Страхуется хуком `hooks.json` `Stop` (`swarm-stop-guard.py`) + опциональным `swarm_monitor` (`~3m` эшелонированная защита активных волн, окно засыпания `~15m`). **Бюджет контекста и ротация (`🟡`)**: ротируй координатора `/swarm` и долгие оркестраторы Mode 3 через `/kit-handoff pause` + новый чат (или `/compact`) при `>150K` токенов, `~250–300` шагах или после авто-компактации, и повышай модель до `<frontier-model> (High)` (`pro High`) выше `150K` токенов или после сбоя сброса tool-call.
  4. **Вехи (`🟡`)**: 1 строка на старте/фазе с `[Role](conversation://<id>)` (`+ open_board` в `/swarm` ПОСЛЕ тулов; в `teamwork` — ссылки на листья; без `Waiting...`).
  5. **Сессионный вотчдог `v2.10.0` и неблокирующий Main Agent (`🔴`)**:
     - Запускай **один** персистентный `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-live-watch.py --parent-transcript <self.jsonl> --follow-children --repo . --baseline <scratch> --checkpoint <scratch>/watch-state.json` (без `--max-runtime`, `WaitMsBeforeAsync=500`) с первым `invoke_subagent` (`PROMOTE_MAKER`, фильтр убитых). Для `Collector`/`Analyst` — `--deliverable <путь> --no-write-sec 480 --no-write-turns 18` вместо `--read-tilt 999`. Оркестраторы добавляют единичный `schedule(DurationSeconds=600, TimerCondition='any')` и переподнимают с `--checkpoint [--after-epoch <now>]`, гася `manage_task(kill)` по финише.
     - **Main Agent НИКОГДА не ставит `schedule`** (Queue Mode: `Send Now`/`Alt+M`, `Send Immediately`, `/btw`, `Cmd+D`); корень `/swarm` защищён `hooks.json` `Stop` (`./scripts/mpm-py ./scripts/swarm-stop-guard.py`, `0` токенов на чистых ходах, fail-open на Q&A/итогах/воркерах). До сна после **каждого** спавна/промоута в Mode 3 проверь `manage_task(list)` на живой `mpm-live-watch`.
  6. **Бан постоянных кронов в чате (`🔴`)**: регулярные задачи — только в **Scheduled Automations (`~/.gemini/config/sidecars/`)**.

## 3. Волновой параллелизм и проверка `<workspace>/.git` (`🔴`)
- **Волны**: (0) контракты, (1) параллельные Maker со **строго дизъюнктными `scope_allowlist`**, (2) интеграция, тесты и Checker.
- **Проверка `.git`**: проверь `<workspace>/.git` до `Workspace="share"|"branch"`. В мультирепо без `.git` используй `Workspace="inherit"` с раздельными подрепо или `git -C <subrepo> worktree add`. `wip:`-коммиты — только в worktree.

## 4. Батчинг, Stage 3.5 и пост-приёмочные шлюзы
| Механизм | Обязательное правило |
|---|---|
| **Knowledge-First Boot (`🔴`)** | Передавать `knowledge_refs`; читать `GEMINI.md`, `00-INDEX.md`, `memories.md` до поиска (0 обзорных волн) |
| **Тюнинг ролей (`🟡`)** | Задавай `role_preset:` (`/kit-roles` `references/<role>.md`) в `DISPATCH`/`swarm brief`/HSDF; в `invoke_subagent` — `agents/{code-critic,incident-verifier,security-auditor}` или `define_subagent(..., EnableSubagentTools=false)` |
| **Read-Once (`🟡`)** | По §5: 1 чтение диапазона, модули `<=800` за раз, `Grep-Before-Read` (`>400`), проход по референсам кода |
| **Связный батчинг** | Объединять `код + lint + typecheck + тесты + вывод` в `5–7` делегирований вместо `20+` микро-вызовов |
| **Cache-First (`🟡`)** | При `>=75%` данных в кэше/scratch резать/рендерить инлайн или `T1`-хелпером вместо пересчёта |
| **Шлюз Stage 3.5** | Maker обязан пройти сборку, линтер, типы и замороженные `acceptance_checks` до вызова Checker |
| **WARM_FIX vs Promote** | `send_message` — только для `WARM_FIX`; смена роли, скоупа или `PROMOTE_MAKER` -> свежий субагент |
| **Режим повторного ревью (`DELTA_CHECK` / `SKIP` / `FULL_RESET`) (`🟡`)** | После правок не перезапускай обоих критиков вслепую по всему диффу: (1) **`SKIP`** — если ревьюер (`code-critic` или `security-auditor`) уже дал `APPROVE` и `rework_diff` не трогает его зону (`S1`/auth/crypto/guards/tenant/deps), повтор не нужен; (2) **`DELTA_CHECK`** — дефолт для R2+: передавай только `prev_findings` + `rework_diff` (дельту после прошлого ревью), не перечитывая одобренные неизменённые файлы, но разрешая расширить скоуп по реальным `imports`/`callers`/`callees`; (3) **`FULL_RESET`** — полный свежий аудит только при архитектурном переписе, смене контракта или `2+` провалах на `S1` |
| **Ложная живучесть** | Проверять хвост `transcript.jsonl` (не только `lastStepTime`), ловя циклы `The stream was interrupted` |
| **Видимость и анти-петля (`🔴`)** | 1 строка на старте волны и смене фаз со ссылками `[Role](conversation://<id>)` (`+ open_board` в `/swarm` строго ПОСЛЕ тулов; в `teamwork` требуй от `Sentinel`/`teamwork_orchestrator` прямых ссылок на листья/критика). При статус-запросе, если `Sentinel` молчит в `waiting_for_dependents`, проверь транскрипты потомков (`Sentinel -> teamwork_orchestrator -> листья/критик`) и верни `[Leaf Role](conversation://<id>)` + время последнего шага (не считай тишину зависанием). На старте, смене фаз, апдейтах прогресса, доработке и статус-запросе выноси ETA отдельной финальной строкой `ETA ~X–Y min · elapsed Xm · phase P/T · N active` (никогда не прячь в скобках в тексте; без 5-мин таймер-спама — для живого 0-токен ETA есть опциональный `agy-mpm-landscape`). На промежуточный `<SYSTEM_MESSAGE>` — 1 дельта-строка без таймстампов/списков/`Waiting...` и 0 тулов (кроме алертов `mpm-live-watch` `exit 10..20` — это НЕ релей: разбери/отработай их тулами!) |
| **Zero-Fix-On-Audit (`🔴`)** | Main Agent/Оркестратор не правят код сами по `BLOCK`/`WARN` (`T0` закрыт); строго `Rework Routing` + реаудит |
| **Task Drain & Subagent Reap (`🔴`)** | До `send_message` гаси задачи (`manage_task(list)` -> `kill`). Не жди `APPROVE` (UI/сводка режутся на `~20`): после волны/шлюза (и до `PROMOTE_MAKER`) убивай отработавших не-rework детей (`manage_subagents(kill)`), оставляя `running`/`WARM_FIX`; при `list >= 10–15` чисти `idle`/`unspecified`. Убивай `waiting_for_dependents` лишь при зависании/сдаче/смерти задачи — **НИКОГДА** активный `Sentinel` при живых внуках; не гаси оркестраторов до закрытия `Visible Self-Check` (clean/`3/3`)! |
| **Visible Self-Check Loop (`🔴`)** | После ЛЮБОГО мультиагентного флоу — `### Visible Self-Check` (`PASS`/`N/A`/`ACTION_REQUIRED`/`BLOCKED`). Чисто -> выход; открытые -> `03` §2.1 (инлайн с `T0`/`Zero-Fix-On-Audit` или веер ВСЕМ оркестраторам). Лимит `3/3` -> `ask_question`. |
| **Public Surface Sync (`🟡`)** | Синхронная фаза **ПОСЛЕ** `code-critic APPROVE` базового кода и **ДО** коммита / фонового `Wiki Sync` (`public-surface-sync.md`). **`Zero-Waste Skip Gate`**: `0` субагентов, если в `GEMINI.md` указано `external_surfaces: none` (нет публичных API/доков) или дифф чисто внутренний. При срабатывании обновляет только нетронутые парные модули из `external_surfaces:` (OpenAPI/Swagger/proto/gateway, CLI help, онбординг, i18n) без правок логики ядра, гоняет проверки и проходит мини-аудит `code-critic` (`<workhorse-model> (High)`, эскалация на `<frontier-model> (High)` при `S1` смене контрактов/auth) |
| **Wiki Sync (`🔴`)** | Асинхронный фоновый прогон **после** приёмки (и синхронного `Public Surface Sync`) при наличии `.agents/knowledge/`: `run_workflow` (`wiki_sync_workflow.py`, `WaitMsBeforeAsync=0`, `04` §5) обновляет внутреннюю вики без блокировки диалога |
| **Деплой (`🟡`)** | Пост-аудитные `build/docker/Cloud Build/kubectl/live verify` (`>30–60с`) вести через Трек 4 (`kit-orchestration`) |

## 5. Протокол `Read-Once` и чтения по референсам (`🟡`)
- **Область чтения**: при разработке/фиксах читай `scope_allowlist`, тесты и **любые референсы кода** (`import`, базовые классы, callers/callees); запрещены лишь лишние чтения «на всякий случай». В DRY/общем аудите `grep -rn` и чтение совпадений не ограничены.
- **4 правила**: (1) **`Read-Once`** — без повторов неизменённого диапазона; (2) **Без нарезки по 100 строк** — `<=600–800` строк за `1` `read_file`; (3) **`Grep-Before-Read`** (`>400` строк) — сначала `grep -n`, затем точечный блок; (4) **Contract-First `DISPATCH`** — передача `read_anchors:`, `file_contracts:` и `acceptance_checks`.

## 6. Активный Watchdog (`10..20`), `JUSTIFICATION_CHECK` и откат (`🔴`)
- **Pre-Wave снимок**: предпочитай `Workspace="share"`. В `inherit` до старта сними `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py snapshot --repo . --out <scratch>` (без `.git` копируй `scope_allowlist` в `<scratch>/pre-wave-backup/`).
- **Двунаправленный протокол `mpm-live-watch v2.10.0`** *(`_decode_arg`, UUID-изоляция `18`, скользящий `12` на `exit 1`, гибридный `19` по `--no-write-sec`/`--deliverable`, `20: WRITE_REWRITE_LOOP` при `>=3` `write_file` + сбое/осцилляции без штрафа за `edit_file`, безопасный `mktemp -d`)*:
  1. **Жёсткие коды (`10, 11, 14, 15, 16, 17, 18`)**: аудит 5 строк `transcript.jsonl` + `ps`/`manage_task` + `git status -s` -> немедленный `manage_subagents(kill)` и `mpm-git-guard.py audit --repo . --baseline <scratch>` / `restore`.
  2. **Мягкий дрейф/петля (`12` класс ошибки, `13` чтение, `19` тильт, `20` перезаписи `write_file`)**: 1-ходовой `send_message` **`JUSTIFICATION_CHECK`** (ответ `<=5` строк: (1) остаток до цели/шлюзов, (2) причина доп. файлов/`write_file` или пробел `scope_allowlist`, (3) жёсткий ETA `<=8` ходов/`<=6` мин; **0 новых тулов**). Оценив ответ + 5 шагов: **`EXTEND`** (строго 1 раз: уточни контракт/`scope_allowlist`, `--checkpoint <state.json> --after-epoch <now> --no-write-turns +10 --no-write-sec +480` без реплея) ИЛИ **`HALT`** (вода/повтор/ответ уже найден/2-й алерт -> `kill` + чистый `PROMOTE_MAKER` / перенарезка).
  3. **Проверка по фазе / `600s` таймеру**: лови кому (`>=3–4` мин без CPU), срыв `Read-Once`, осцилляцию диффа и ослабление тестов -> `kill` + промоут/откат.
- **Координаторский `Stop`-гард `/swarm` и эшелонированная защита (`🔴`)**: `hooks.json` `Stop` (`./scripts/mpm-py ./scripts/swarm-stop-guard.py`) проверяет выходы `NO_TOOL_CALL` + `fullyIdle` + `!continuationActive` на корневом координаторе `/swarm` (`0` токенов на чистых ходах, fail-open на Q&A/итогах/воркерах); дополняй опциональным `swarm_monitor` (окно засыпания `~15m`) в активных волнах.
