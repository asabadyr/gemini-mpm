# Плейбук built-in `teamwork`, нативного `/swarm` и мониторов (`kit-orchestration`)

## 1. Встроенный `teamwork` (`invoke_subagent(TypeName="teamwork")` / `/teamwork`)

### 1.1. Неизменяемость графа и маршрутизация 1–3 файлов (`🔴`)
- **Встроенный граф Antigravity**: `TypeName="teamwork"` запускает жёсткий системный контур `Sentinel -> teamwork_interviewer -> teamwork_orchestrator -> explorer / worker / reviewer / challenger / victory_auditor`. Единственный поддерживаемый параметр запуска — префикс **`[skip-interview]`** (добавляй его всегда, когда требования, критерии приёмки и целевые файлы ясны на `>=90%`). Правила плагина не могут удалить `Sentinel`, `Challenger` или `Victory Auditor` внутри `teamwork`.
- **Отвод детерминированных правок 1–3 файлов**: задачи, затрагивающие `1–3` файла с ясным багом/спекой, **НЕ** запускай через `TypeName="teamwork"`, чтобы не терять время на многохоповую диспетчеризацию и 3-ступенчатую верификацию. Используй **Режим 3 (`invoke_subagent`: Maker + `code-critic`)** или активный **`/swarm`**.

### 1.2. Обязательная шапка промпта и `DISPATCH.md` (`🔴`)
1. **Prompt-Top Matrix**: субагенты не видят историю родительского чата, поэтому в начало промпта `teamwork` всегда вставляй:
   - **Скоростную 5-ролевую матрицу (`01` §2.3)** и триггеры **`S1`/`S2` (`02` §4)** + лестницу `Promote-on-Review`;
   - Блок **`knowledge_refs:`** (`GEMINI.md`/`AGENTS.md`, `.agents/knowledge/00-INDEX.md`, `memories.md` и 1–3 целевых домена) — холодный старт без обзорных волн!
2. **Contract-First `DISPATCH.md`**: `Explorer` / `Task Setter` компилирует:
   - `file_contracts:` (`touchpoints` смежных веток в изменённых файлах, `boundary_specs`, `schema_keys`);
   - `read_anchors:` (`path:start-end | Symbol | callers/callees`);
   - Неизменяемые `acceptance_checks:` (вне зоны записи воркера);
   - `scratch_dir: <appDataDir>/scratch/<slug>/`.
3. **Одноразовые итерации и промоут**: воркеры `teamwork` не переиспользуются после `handoff.md`. При `2` сбоях Stage 3.5 подряд, `BLOCK` или `PROMOTE_MAKER` оркестратор спавнит `iterN+1` сразу на **`<frontier-model> (High)`** с чистым `DISPATCH.md` (без рассуждений провалившегося воркера — `Anti-Anchoring`). При попадании в `S1`/`S2` или `Pre-Dispatch T3` первичный `teamwork_worker` сразу стартует на `<frontier-model> (High)`.

### 1.3. Жизненный цикл Git в `teamwork` (Zero Push, `🔴`)
- Убедись, что `.agents/teamwork/` добавлен в `.gitignore`.
- До старта правки сними baseline: `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py snapshot --repo . --out <scratch>` (либо изолируй в локальной ветке `teamwork/<slug>` / отдельном `git worktree` при грязном WIP).
- По итогам `Victory Audit PASS` + `code-critic APPROVE`: прогони `<mpm-scripts>/mpm-py <mpm-scripts>/mpm-git-guard.py secret-scan` по изменённым файлам, проверь `git status -s` и закоммить явно указанные пути задачи **строго в локальную ветку без `git push`** (если пользователь явно не просил push). Созданные файлы фиксируй в `created_paths.txt` (никакой огульной чистки).

---

## 2. Нативный `/swarm` (`swarm`, `post_message`, `read_board`, `swarm_wait`)

### 2.1. Жёсткое правило запуска
Никогда не вызывай `swarm` самовольно (`status`, `add`, `title`, `models`), если пользователь явно не запустил `/swarm`, в чате нет активного роя или это прямо не предписано загруженным скиллом.

### 2.2. Swarm UI: обязательный `Echo open_board` и `swarm_pane` (`🔴`)
1. **Инициализация `swarm_pane` на старте**: как только добавлены первые воркеры `/swarm`, координатор обязан загрузить скилл `swarm_pane` и записать `<appDataDir>/brain/<conversation-id>/.system_generated/swarm/plan.json` (`goal`, `tasks`, `threads` — `1..6` тредов по результату). Обновляй `plan.json` только при добавлении воркеров, перераспределении работы или смене цели; **не добавляй `narrator`**, если пользователь не просил его по имени.
2. **Обязательное эхо `open_board` в каждом ключевом ответе (`🔴`)**:
   - Инструменты `swarm{action:"add"}` и `swarm{action:"status"}` возвращают поле `open_board` (`[Open the Swarm UI](sidecar://swarm/swarm_board/?auto_open=false)`).
   - Координатор **ОБЯЗАН** выводить точное значение `open_board` **дословно на отдельной строке**:
     1. В ответе при запуске **Wave 1**;
     2. На **каждом переходе фазы** (`Survey -> Impl -> Critic -> Rework -> Victory`);
     3. На **каждом статус-ответе** пользователю.
   - Если в контексте текущего хода нет свежего `open_board`, сначала вызови `swarm{action:"status"}`. **НИКОГДА** не выдумывай и не подставляй ссылку `sidecar://swarm/swarm_board/` вручную вне активного `/swarm` (в `teamwork` и `invoke_subagent` используется `[Role](conversation://<id>)`).

### 2.3. Управление моделями и рабочими деревьями в `/swarm`
- **Пиннинг моделей**: проверь доступный каталог через `swarm{action:"models"}` и задай точные модели при `swarm{action:"add", name:"<role>", model:"<exact-model-id>", workspace:"...", brief:"..."}` согласно скоростной 5-ролевой матрице (`01` §2.3) и триггерам `S1`/`S2` (`02` §4). В каждом `brief` передавай `knowledge_refs:` и непересекающуюся зону ответственности (воркер стартует с чистого листа).
- **Живое повышение (`Promote-on-Review`)**: спящего в статусе `waiting` воркера можно переключить на `<frontier-model> (High)` через `swarm{action:"model", name:"<worker>", model:"<promoted-model-id>"}` (либо создать свежего через `add` без `fork`, если нужна чистая анти-якорная перезагрузка после `PROMOTE_MAKER`).
- **Разделение песочниц**: пишущим воркерам при параллельной правке выдавай `workspace:"share"` (или `"branch"`), читателям и верификаторам (`1` верификатор на `2–4` воркеров) — `workspace:"inherit"`.
- **Последовательность перед `kill`**: `swarm{action:"kill"}` **безвозвратно удаляет** изолированное дерево `share`/`branch`! Сначала забери/смержи коммиты из ветки воркера в рабочее дерево (без push), и только потом вызывай `kill`.

---

## 3. Прозрачность, вотчдоги и анти-петля статусов

- **Неблокирующий Main Agent (`🔴`)**: главный чат никогда не ставит `schedule(...)` на себя. В Queue Mode рекомендуй пользователю кнопку `Send Now` (`Alt+M`), настройку `Send Immediately`, `/btw` или split-вкладку (`Cmd+D`).
- **Мониторинг в оркестраторах (`teamwork` / `Sentinel`)**:
  ```bash
  <mpm-scripts>/mpm-py <mpm-scripts>/mpm-live-watch.py \
    --transcript <child.jsonl> --parent-transcript <self.jsonl> \
    --repo . --baseline <scratch> --follow-children
  ```
  Запуск с `WaitMsBeforeAsync=500`, без `--max-runtime`, в связке с единичным аварийным `schedule(DurationSeconds=600, TimerCondition='any')`. По кодам `10..19` (включая `16: CHILD_FINISHED_SILENT`, `17: TOOL_WAIT_STALL`, `18: ORPHANED_CHILD_TASKS`, `19: NO_WRITE_TILT`) оркестратор просыпается за `~1–2` с и проводит 3-точечный аудит комы/тильта (`01` §6). По завершении волны/задачи обязательно гасить наблюдатель через `manage_task(kill)`.
- **Анти-петля ретрансляции статусов (`🔴`)**: на промежуточные `<SYSTEM_MESSAGE>` от `teamwork`/`swarm` отвечай **ровно одним дельта-предложением** без таймстампов (`04:50:`), заголовков, списков и «Waiting...», не запуская новых тулов.
