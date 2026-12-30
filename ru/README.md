# `agy-mpm-core-ru` — Нативная русскоязычная редакция `agy-mpm-kit`

Каталог `ru/` содержит полную нативную русскоязычную редакцию плагина **`AGY MPM Core Kit (RU)` (`v4.6.0`)** для **Google Antigravity** (IDE, Antigravity 2.0 App и `agy` CLI): все универсальные, предметные и бизнес-правила (`rules/`), слэш-скиллы и шаблоны (`skills/`), контекстно-изолированные read-only субагенты-проверяющие (`agents/code-critic.md`, `incident-verifier.md`, `security-auditor.md`, `business-critic.md`), хуки жизненного цикла (`hooks.json` `PreToolUse` + `Stop`), симлинк на скрипты (`scripts/ -> ../scripts`) и фоллбэк-плейбуки (`extras/manual-rules-fallback/`).

- 📖 **[Полная документация на русском](../README.ru.md)**
- 🌐 **[English Documentation](../README.md)**

---

## Быстрая установка и переключение языка

**Установка в 1 команду из GitHub через CLI (без `git clone`, ставит `EN`-редакцию):**

```bash
agy plugin install https://github.com/asabadyr/gemini-mpm
```

> `agy plugin install` чисто устанавливает английскую (`EN`) редакцию без ручного `git clone` (идеально для `agy` CLI и быстрого старта). Для **русской (`RU`) редакции**, переключения `EN`/`RU`, автоустановки встроенного UI-сайдкара [`companions/landscape/`](../companions/landscape/) (`--no-landscape` отключает; при первом включении UI-плагина перезапустите Antigravity App один раз) или явного пиннинга бинарника Python (`~/.gemini/config/agy-mpm-core.env`) при запусках из GUI Dock без `$PATH` рекомендуется `./install.sh --lang en|ru`.

**Штатный установщик из клона (для `RU`-редакции и переключения `EN`/`RU`):**

Используйте штатный установщик из корня репозитория (переключает единый слот `~/.gemini/config/plugins/agy-mpm-core` на каталог `ru/`):

```bash
../install.sh --lang ru
```

Или создайте симлинк вручную:

```bash
ln -sfn ~/Projects/gemini-mpm/ru ~/.gemini/config/plugins/agy-mpm-core
```

> [!CAUTION]
> **Держите подключённой только ОДНУ языковую редакцию одновременно!**
> Antigravity дедуплицирует правила строго по физическому пути файла (`realpath`), а активные плагины суммируются. Использование единого слота `~/.gemini/config/plugins/agy-mpm-core` через `./install.sh --lang ru` гарантирует отсутствие задвоения правил между `en` и `ru`. Управление в 1 клик доступно через `/plugin` (`[agy-mpm-core](customization://agy-mpm-core)` — ссылка всегда строится по имени директории установки `agy-mpm-core`).

---

## Как начать в существующем проекте (Шаг 1)

| Состояние существующего проекта | Рекомендуемая команда |
|---|---|
| **Крупный проект БЕЗ доков и памяти ИИ** | `/kit-bootstrap --deep-kb` *(или `/kit-bootstrap --full --deep-kb`)* |
| **Проект, где УЖЕ есть правила** (`CLAUDE.md`, `.cursorrules`, `GEMINI.md` и др.) | `/kit-bootstrap --migrate` *(или `--migrate --deep-kb` для сборки проверенной БЗ)* |
| **Небольшая библиотека / CLI-утилита** (`<5` модулей) | `/kit-bootstrap --lite` |
| **Адаптер уже настроен, но нужна глубокая БЗ с нуля** | `/kit-wiki-sync --init` |

**Что происходит на самом первом шаге (до изменения любых файлов проекта):**
1. **Read-only сканирование (`0` записей в репозиторий)**: проверяет топологию `.git` vs мультирепо-зонтики `*/*/.git`, манифесты стека, `external_surfaces:`, `git log` и существующие файлы инструкций без изменения ни одного байта в проекте.
2. **Авто-защита существующих правил**: копирует все найденные правила в `scratch/rule-migration-backup/` и **автоматически переключает `--lite`/`--full` в `--migrate`**, чтобы существующие инструкции не затёрлись и не задвоились.
3. **Одно подтверждение до записи (`ask_question`)**: показывает сводку сканирования/триажа и запрашивает **одно подтверждение** перед записью `GEMINI.md` / `.agents/` — а в режимах `--deep-kb` / `--init` после каркаса запускает `Index Surveyor` -> параллельных `Code Researchers` (`UNRESOLVED_AMBIGUITIES`) -> **адаптивный шлюз владельца (`Phase 2.5`, тихий пропуск при `>=90%`)** -> `KB Editor` -> **Двухраундовую проверку (Раунд 1 `Fact Critic` против живого кода + Раунд 2 слепой `Cold-Start Reader` против `Comprehension Assessor`)** -> **пост-`APPROVE` `BRIEF.md` и `DEEP-DIVE.md`**.

### Глубокий онбординг проекта (`--deep-kb` / `--init`)

Для крупных проектов без документации и памяти ИИ команды `/kit-bootstrap --deep-kb` и `/kit-wiki-sync --init` проводят полный проверенный онбординг в 4 шага:
1. **Обзор и параллельные срезы**: `Index Surveyor` строит `kb_map.json` (`3–8` срезов), а параллельные `Code Researchers` сканируют код без вопросов посередине и складывают неясности в `UNRESOLVED_AMBIGUITIES`.
2. **Адаптивный шлюз владельца (`Phase 2.5`)**: при уверенности `>=90%` пропускается молча (`0` вопросов); при `<90%` задаёт **1 пакетный вопрос (`2–5` пунктов)** и помечает ответы `[Verified by Owner YYYY-MM-DD]`.
3. **Обязательная двухраундовая проверка**: `KB Editor` собирает `.agents/knowledge/*`, Раунд 1 (`Fact Critic`, `pro High`) сверяет факты и лимиты с живым кодом, а Раунд 2 (слепой `Cold-Start Reader`, не видящий кода + `Comprehension Assessor`) проверяет понимание архитектуры.
4. **Итоговые документы для человека**: строго после `APPROVE` обоих раундов `KB Editor` создаёт **`BRIEF.md`** и **`DEEP-DIVE.md`**.

Подробнее (Mermaid-диаграмма пайплайна, пример шлюза владельца, перехваты Раунда 1/2 и превью `BRIEF.md` / `DEEP-DIVE.md`) см. в **[§1.1 полной документации на русском](../README.ru.md#11-глубокий-онбординг-проекта-и-верифицированная-база-знаний-kit-bootstrap---deep-kb--kit-wiki-sync---init)**.

---

## Python-окружение, менеджеры пакетов и виртуальные среды (`v2.3.0`)

### 1. Требования к рантайму
- **`Python >= 3.8`**.
- **Только стандартная библиотека**: `0` внешних зависимостей PyPI в рантайме хуков и скриптов (`sys`, `os`, `re`, `json`, `subprocess`, `argparse`, `time`, `pathlib`).
- В корне репозитория присутствует `pyproject.toml` со спецификацией проекта и опциональной группой `[dev]` (`pytest`, `ruff`) исключительно для тестирования самого кита.

### 2. Принцип работы `scripts/mpm-py` и пиннинга интерпретатора
Для надёжного запуска хуков `PreToolUse` / `Stop` и вспомогательных CLI-скриптов используется обёртка `scripts/mpm-py`:
- **Auto-detect + Pin**: при установке `./install.sh` автоматически находит подходящий интерпретатор Python `>=3.8` и пинит его абсолютный путь в глобальном файле окружения `~/.gemini/config/agy-mpm-core.env`.
- **Dock / GUI Launchpad**: когда IDE Antigravity запускается из GUI/Dock, переменная `PATH` часто урезана до системного минимума (`/usr/bin:/bin`). Пин в `agy-mpm-core.env` гарантирует безотказный запуск хука даже при отсутствии Python в урезанном GUI `PATH`.
- **Чистота Git**: пиннинг через внешний файл окружения оставляет отслеживаемый репозиторный `hooks.json` абсолютно чистым и переносимым между разработчиками и ОС.
- **Цепочка разрешения (Resolution Chain)** в `scripts/mpm-py`:
  1. Явная переменная окружения `$AGY_MPM_PYTHON` (если задана).
  2. Запиненный путь в `~/.gemini/config/agy-mpm-core.env` (создаётся установщиком).
  3. Локальный виртуальный venv кита (`.venv/bin/python`).
  4. Активное окружение текущей сессии (`$VIRTUAL_ENV/bin/python` или `$CONDA_PREFIX/bin/python`).
  5. Поиск в `PATH` / Homebrew (`/opt/homebrew/bin/python3`, `/usr/local/bin/python3`, `python3`, `python`).
  6. Менеджеры версий: `uv`, `pyenv`, `mise`, `asdf`.

### 3. Поддержка менеджеров пакетов и виртуальных окружений
Вы можете использовать любой инструмент управления Python:

- **Системный Python / Homebrew** (по умолчанию):
  ```bash
  ./install.sh --lang ru
  ```
- **Встроенный `venv` / `virtualenv`**:
  ```bash
  ./install.sh --lang ru --venv=stdlib          # Создаст .venv через python3 -m venv
  ./install.sh --lang ru --venv=virtualenv      # Создаст .venv через virtualenv
  # Либо передайте существующий venv напрямую:
  ./install.sh --lang ru --python .venv/bin/python
  ```
- **`uv`** (быстрый менеджер пакетов):
  ```bash
  ./install.sh --lang ru --venv=uv              # Создаст .venv через uv venv
  # Если нужен конкретный рантайм:
  uv python install 3.12
  ./install.sh --lang ru --python "$(uv python find 3.12)"
  ```
- **Poetry / PDM / Hatch**:
  ```bash
  ./install.sh --lang ru --python "$(poetry run which python)"
  # или для PDM:
  ./install.sh --lang ru --python "$(pdm info --where)/.venv/bin/python"
  ```
- **Conda / Mamba**:
  ```bash
  ./install.sh --lang ru --python "$CONDA_PREFIX/bin/python"
  ```
- **Pyenv / Mise / asdf**:
  ```bash
  ./install.sh --lang ru --python "$(pyenv which python3)"
  # или mise:
  ./install.sh --lang ru --python "$(mise which python)"
  ```

### 4. Совместимость с `.venv` рабочих проектов
Интерпретатор для хуков плагина и проверочных скриптов полностью изолирован: запуск тестов внутри целевого репозитория (например, `pytest`) запускается агентом в проектном виртуальном окружении проекта, тогда как хук безопасности `PreToolUse` выполняется через независимый интерпретатор `mpm-py`.

### 5. Диагностика и проверка статуса
```bash
./install.sh --doctor               # Глубокая проверка Python, пиннинга, прав и хуков
./install.sh --status               # Быстрая сводка активной редакции, версии и пути плагина
agy plugin validate . --strict      # Валидация EN-манифеста, скиллов, агентов и hooks.json (0 ошибок/предупреждений)
agy plugin validate ru --strict     # Валидация RU-манифеста, скиллов, агентов и hooks.json (0 ошибок/предупреждений)
```

---

## Состав русскоязычного пакета (`ru/`)

- **`plugin.json` + `assets/logo.svg`** — манифест (`agy-mpm-core-ru`, `v4.6.0`, `$schema` Marketplace v1, `license: MIT`, `keywords`, описание `<=450` символов, `3` промпта; проходит `agy plugin validate ru --strict`) и иконка плагина.
- **`hooks.json`** — нативные хуки жизненного цикла (`./scripts/mpm-py`):
  - `PreToolUse` (`scripts/destructive-cmd-guard.py --lang ru`): Deletion Shield и гард `shell_heredoc_write` на `run_command` (фиксы `v2.3.1` против ложных `parse_failure` на `#`, `\`, `<<EOF`, bash-массивах, безопасных glob `/tmp/prefix_*` и недеструктивных командах; блокировка шелл-записи через heredoc в `v2.6.0`; поддержка `${TMPDIR:-/tmp}` для `mktemp -d` и паритет кавычек heredoc в `v2.11.1`; сохранение инлайн-самоприсваиваний `VAR="$VAR"`, поддержка литеральных подкаталогов системного `/tmp` с блокировкой удаления корня temp и усиление правил проб/очистки в `v2.12.1`).
  - `Stop` (`scripts/swarm-stop-guard.py`, `v2.12.0`): детерминированная защита корневого координатора `/swarm` от пропущенных вызовов `swarm(add)`/`swarm_wait` (`0` токенов на чистых ходах; fail-open на Q&A, финальных итогах и воркерах).
- **`scripts/` -> `../scripts`** — симлинк на `18` Python-модулей стандартной библиотеки + `mpm-py` (`<550` LOC на файл, покрыты **`232+` Python-тестами** в `tests/`):
  - Обёртка и общие хелперы: `mpm-py` (автодетект + пин Python `>=3.8`), `guard_common.py` (общие регулярки, git porcelain и проверки секретов), `watch_helpers.py` (`_decode_arg`, классификатор `exit 12` с `--max-errors 3` и персистентные чекпоинты).
  - Парсинг шелла и защита `mktemp -d`: `shell_tokens.py` (quote-aware лексер и парсер редиректов), `shell_scan_ops.py` (линейный рекурсивный сканер шелл-подстановок и heredoc), `shell_subst_guard.py` (рекурсивный анализатор подстановок команд и неэкранированных heredoc), `tmpdir_guard.py` (листовой модуль резолвинга `TMPDIR`, валидации `mktemp -d` и подкаталогов системного `/tmp` с `v2.12.1`), `mktemp_guard.py` (трекер состояния `mktemp -d`, изоляция веток/пайпов `TMPDIR` и инлайн-самоприсваиваний `VAR="$VAR"` с `v2.12.1`), `shell_guard.py` (единый парсер шелла и безопасная внутрикомандная очистка `mktemp -d`).
  - Хуки и CLI-гарды: `destructive-cmd-guard.py`, `python_inline_guard.py` (AST-анализатор инлайн-Python `-c` и heredoc), `swarm-stop-guard.py` и `stop_guard_checks.py` (очистка кода/ссылок/URL перед проверкой `?`, учёт состояния воркеров, приоритета `last_launch_pos > last_done_pos`, `Visible Self-Check` и `dangling_question`), `mpm-git-guard.py` (`snapshot`, `audit`, `restore`, `secret-scan`), `mpm-bugreport.py` (2-шаговый упаковщик обезличенных баг-репортов: предпросмотр -> безопасная анонимная отправка / GitHub Issue / буфер), `business_calc.py` (`379` LOC: `unit-economics`, `runway-pnl`, `tam-sam-som` с проверкой `NaN`/нулевых знаменателей).
  - Мониторинг и фоновые воркфлоу: `mpm-live-watch.py` и `watch_transcript_io.py` (единый персистентный вотчдог с `--checkpoint`/`--after-epoch`, построчными смещениями JSONL, `transcript_full.jsonl`, кодами `10..20` вкл. `16: CHILD_FINISHED_SILENT`, `17: TOOL_WAIT_STALL`, `18: ORPHANED_CHILD_TASKS` с UUID-изоляцией, гибридный `19: NO_WRITE_TILT` с `--no-write-sec`/`--deliverable`, `20: WRITE_REWRITE_LOOP`, скользящий `12: ERROR_LOOP`, `_decode_arg`, `--follow-children` и `--parent-transcript`), `wiki_sync_workflow.py` (`Wiki Analyst pro` с `v2.8.0`).
- **`rules/00..04`** — универсальное ядро (сжато ниже `23 KB` на файл за счёт выноса тяжёлых плейбуков в `skills/kit-orchestration/` и `skills/kit-roles/`):
  - *Базовые гарантии и Git (`00`)*: приоритеты, Item-by-Item, верификация артефактов, Deletion Shield и нативные файловые тулы, гигиена Git/WIP и секретов (`mpm-git-guard` snapshot/audit/restore/secret-scan), цикл локальных коммитов `teamwork` без push.
  - *Оркестрация, роли и `/swarm` (`01`)*: 3 режима оркестрации и 7 треков (`T0` inline, скоростная 5-ролевая матрица `teamwork`/`swarm` с `Promote-on-Review`, резервный `invoke_subagent`), инъекция `role_preset:` (`/kit-roles`) и встроенных read-only агентов (`code-critic`, `incident-verifier`, `security-auditor`), отвод детерминированных правок 1–3 файлов мимо `teamwork`, рекомендация `/swarm` + `open_board` при важности живой UI-видимости воркеров, `tool-first` эхо `open_board` в `/swarm`, `swarm_pane`, `swarm_monitor` (defense-in-depth, окно засыпания `~15m`) и ротация/эскалация координатора при `>150K` токенов, проактивная по-волновая и при `>=10–15` записях уборка субагентов `manage_subagents(kill)` (кроме активного `Sentinel` в `teamwork`), прозрачность по вехам и вложенные листовые ссылки `teamwork` `[Role](conversation://<child-id>)` (инспекция транскриптов потомков при `waiting_for_dependents`).
  - *Контракты, `S1`/`S2` и приёмка (`01`, `02`)*: единая матрица чувствительных доменов `S1` и односторонний эскалатор `S2` (`frontier High` без даунгрейда на бэкфиллы), пре-триаж сложности и `T0 Circuit-Breaker` (`🔴`), шлюз `T1` opt-in, Contract-First `DISPATCH`, замороженные `acceptance_checks`, запрет самоправки `Zero-Fix-On-Audit` (`🔴`) и `Rework Routing`, условная синхронная фаза `Post-APPROVE Public Surface Sync` (`v2.11.0`, `Zero-Waste Skip Gate` -> `public-surface-sync.md` для `external_surfaces:`, до коммита и фонового `kit-wiki-sync`), пост-задачный фоновый `kit-wiki-sync` (`04` §5, `Wiki Analyst pro`).
  - *Вотчдоги, параллелизм и ресурсы (`01`, `02`)*: единый сессионный `mpm-live-watch v2.10.0` (коды `10..20`, `--checkpoint`, `--deliverable` вместо `--read-tilt 999`, проверка `manage_task(list)` до сна в Mode 3, двунаправленный `JUSTIFICATION_CHECK` -> `1x EXTEND` с `--after-epoch` или `HALT`) + `600s` предохранитель в оркестраторах при `0` `schedule` на Main Agent (`Send Now`/`Alt+M`, `Send Immediately`, `/btw`, `Cmd+D` в Antigravity App `>= v2.36.0`), `Task Drain`, `Deploy/Verify Runner`, Pre-Wave снимок и Kill Switch, безопасный ограниченный параллелизм `<=60%` CPU/RAM (`v2.10.1`, запрет `pytest -n auto`, квота `1/K`), общий `<appDataDir>/scratch/<slug>/`.
  - *Инженерия, форензика и память (`01`..`04`)*: `Knowledge-First Boot`, `Read-Once` (`Grep-Before-Read`, `read_anchors`), `Cache-First`, 5-фазная отладка, пре-чек зависимостей/lockfile и негативных API-контрактов (`02`), пайплайн траблшутинга прод-инцидентов (`Collector` с `LIMIT` и редакцией секретов -> `Validator/Analyst` -> `Strong Reviewer`, `🔴`), 6-пунктный `Visible Self-Check`, матрица сравнения и журнал гипотез `Hypothesis Ledger` с правилом невоскрешения (`03` §6), `FIFO`-память `memories.md` и ADR.
- **`rules/20..28`** — предметные `glob`-правила (тесты и контракты вкл. матрицу негативных API-контрактов `400/422`, `401/403`, `404`, `409`, `408/429/504`, безопасный ограниченный параллелизм батчей и тестов `<=60%` CPU/RAM: явный `pytest -n <N>`, запрет голого `pytest -n auto`, `--maxWorkers=60%`, квота `1/K` на субагента, Python со `spawn`/`ProcessPoolExecutor`, TypeScript/Node.js, Kubernetes/Docker/Terraform/Shell, SQL/MongoDB и миграции, Go, Rust, JVM/.NET, Frontend UI со шлюзом визуального и дизайн-критики `4` состояний / `3` вьюпортов / `CLS` / `generative_ui` + `browser`), расходующие `0` токенов вне целевых файлов.
- **`rules/30-domain-business-rigor.md`** (`trigger: model_decision`, `8,424 B` — `0` токенов тела на старте) — теги провенанса `[VERIFIED]`/`[ESTIMATED]`/`[ASSUMED]`, `UNKNOWN`, детерминированная математика через `business_calc.py` (`CAC / (ARPU × GM)`), `Hypothesis Ledger`, защита ПДн/`.agents/rules/11-*`, дисклеймер `NON-BINDING PROPOSAL` и эскалация `S1` на `business-critic`.
- **`skills/kit-architecture/`** — слэш-скилл `/kit-architecture` + `4` справочника в `references/` (включая `stack-deep-dives.md` с базовыми инженерными привычками, деревом DI/скрипт + `asyncio`/Pydantic v2 для Python, MSRV + `tokio` + 4-командной планкой Rust, рантайм-валидацией + защитой от watch-режима + CWV для TS/React/Next, потребительскими интерфейсами + `-race` для Go и безопасным рефакторингом).
- **`skills/kit-bootstrap/`** — слэш-скилл `/kit-bootstrap` (`--lite`, `--full`, `--migrate`, `--deep-kb`) + 8 русскоязычных шаблонов проектного адаптера (`resources/`) + гайд [`references/deep-kb-onboarding.md`](skills/kit-bootstrap/references/deep-kb-onboarding.md) (`v2.13.0 – v3.2.0`: `Index Surveyor` с авто-детектом `workspace_profile: code | hybrid | business-repo` -> параллельные `Code`/`Business Researchers` `<=60%` CPU/RAM с `UNRESOLVED_AMBIGUITIES` -> адаптивный шлюз владельца `Phase 2.5` [`>=90%` тихий пропуск / 1 пакетный чекпоинт `2–5` пунктов, `[Verified by Owner YYYY-MM-DD]`] -> `KB Editor` -> Раунд 1 `Fact Critic` [+ обязательная для `hybrid`/`business-repo` проверка `business_calc.py` / `business-critic`] + Раунд 2 слепой `Cold-Start Reader` & `Comprehension Assessor` -> пост-`APPROVE` `BRIEF.md` и `DEEP-DIVE.md`) с авто-детектом `external_surfaces:` (`{{EXTERNAL_SURFACES}}`), сохранением скоростной матрицы моделей, матрицы `S1`/`S2`, пре-тюнинга ролей `/kit-roles`, протокола `Read-Once`, чеклиста `v2.3.0` – `v3.2.0` и подсказок `knowledge_refs`/`role_preset`/`read_anchors`.
- **`skills/kit-brainstorm/`** — слэш-скилл `/kit-brainstorm`: 4-фазное структурированное проектирование (`Elephant` дивергенция `>=3` вариантов + матрица компромиссов -> `Goldfish` изолированная критика свежим взглядом + опциональный `generative_ui` прототип -> Фаза 3 адаптивный шлюз владельца `>=90%` / `2–4` пункта -> Фаза 4 конвергенция в 3-Gate Nygard ADR, макет `generative_ui` или Contract-First HSDF/`DISPATCH`).
- **`skills/kit-bugreport/`** — слэш-скилл `/kit-bugreport` (`14` скиллов всего): 2-шаговый упаковщик обезличенных баг-репортов о самом `gemini-mpm` (предпросмотр без `--confirmed` -> безопасная анонимная отправка / публичный GitHub Issue / буфер обмена; `companions/bugreport-worker/`, `.github/ISSUE_TEMPLATE/bug_report.yml`).
- **`skills/kit-clients/`** — слэш-скилл `/kit-clients` (`11,919 B` + `references/retention-and-qbr.md`): 4-фазный воркфлоу клиентского успеха (онбординг 30/60/90 с `TTFV`, `Account Health Score` `Green`/`Yellow`/`Red`, `Save-Play`, QBR, `Scope-Guard` / `Change Order`, `business_calc.py` `NDR`, защита ПДн/`.agents/rules/11-*`, шлюз `business-critic` и опциональные мосты Zoho CRM, Bigin, Atlassian, Any.do, Google Docs, Google Sheets).
- **`skills/kit-gtm/`** — слэш-скилл `/kit-gtm` (`11,892 B` + `references/launch-and-channels.md`): 4-фазный GTM-воркфлоу (ICP/Anti-ICP, пирамида сообщений, каналы `ICE`/`RICE`, `business_calc.py` `unit-economics` & `tam-sam-som`, воронка `MEDDPICC`/`BANT`, 4-недельный запуск, `NON-BINDING PROPOSAL`, шлюз `business-critic` и опциональные мосты Zoho CRM, Bigin, HubSpot, Canva, Google Docs, Google Sheets).
- **`skills/kit-handoff/`** — слэш-скилл `/kit-handoff` (`pause`, `resume`, `postmortem`) + шаблон `LATEST.template.md`.
- **`skills/kit-help/`** — слэш-скилл `/kit-help`: понятный гид по всем `14` скиллам с группировкой по задачам, стартом за 3 шага и фильтром по темам (`/kit-help [start|code|models|business|safety]`).
- **`skills/kit-models/`** — слэш-скилл `/kit-models`: управление локальным 3-слотовым реестром моделей (`~/.gemini/config/mpm-models.json`, TTL `7d`) без зашитых имён моделей (`refresh`, `status`, `approve`, `override`, `clear`).
- **`skills/kit-orchestration/`** — скилл `/kit-orchestration` (`SKILL.md` + `references/tracks-4-5-6.md`, `references/track-7-business.md`, `references/swarm-and-teamwork.md`), вынесенный из `01`:
  - *Треки 4–7*: Деплой/Инфра (со стопом `Deploy Runner` и `frontier High` верификацией), Миграции/Бэкфиллы на `frontier High`, Глубокая кросс-репо/транскрипт-форензика (`Index Surveyor` + `search_targets.json`), и сквозные бизнес-кампании Трека 7 (`/kit-research -> /kit-strategy -> /kit-gtm -> /kit-clients` с шлюзом `business-critic`).
  - *`built-in teamwork` и `/swarm`*: `[skip-interview]`, отвод 1–3 файлов, вложенные листовые ссылки и статус-инспекция `waiting_for_dependents`, `tool-first` `open_board`, `Echo open_board`, `swarm_pane`, `Stop`-гард `swarm-stop-guard.py`, `swarm_monitor` defense-in-depth, ротация `>150K` и предпочтение `/swarm` при важности живой UI-видимости.
  - *Роли и мониторинг*: интеграция `/kit-roles`, проактивная по-волновая уборка субагентов, единый сессионный `mpm-live-watch v2.10.0` (`--checkpoint`, `--deliverable`) и протокол `JUSTIFICATION_CHECK`.
- **`skills/kit-research/`** — слэш-скилл `/kit-research` (`10,986 B` + `references/competitive-and-voc.md`): 5-фазное исследование рынка, конкурентов, тарифов и VoC под решение с тегами провенанса, `business_calc.py tam-sam-som`, `Hypothesis Ledger`, шлюзом `business-critic` и опциональными нулевыми мостами (Tavily, Firecrawl, Semrush, Notion).
- **`skills/kit-roles/`** — слэш-скилл `/kit-roles` (`17,854 B` + `15` пресетов ролей в `references/`): двухуровневая библиотека переносимых стартовых контрактов `role_preset:` для всех 3 движков (`spec-architect`, `code-researcher`, `incident-collector`, `incident-verifier`, `infra-deployer`, `deploy-verifier`, `dba-parity-critic`, `security-auditor`, `qa-user-tester`, `public-surface-sync`, `market-researcher`, `finance-modeler`, `business-critic`, `gtm-growth-strategist`, `client-success-lead`) и рецепты маскировки инструментов `define_subagent(..., EnableSubagentTools=false)`.
- **`skills/kit-strategy/`** — слэш-скилл `/kit-strategy` (`10,226 B` + `references/unit-economics-and-pnl.md`): единое бизнес-планирование (Lean/BMC Canvas, JTBD, GTM, OKR/North Star/AARRR, Pre-Mortem) и `S1` 3-сценарное финмоделирование Bear/Base/Bull через `business_calc.py`, с опциональными мостами (Stripe, Google Sheets, Looker, Databricks).
- **`skills/kit-wiki-sync/`** — слэш-скилл `/kit-wiki-sync` фонового 3-агентного обновления иерархической базы знаний (`.agents/knowledge/`) после приёмки задачи (`APPROVE`/`PASS`) через `run_workflow` (`wiki_sync_workflow.py`, `WaitMsBeforeAsync=0`) с изолированным контуром `Wiki Analyst (pro с v2.8.0) -> Wiki Editor (flash -> pro) <-> Wiki Reviewer (pro)` без блокировки Main Agent, а также алиас `--init` для глубокого онбординга БЗ с нуля (двухраундовая проверка фактов и слепого понимания `Cold-Start`).
- **`agents/{business-critic,code-critic,incident-verifier,security-auditor}.md`** — четыре контекстно-изолированных read-only проверяющих без `edit_file`/`write_file` (набор `[read_file, run_command, manage_task, send_message]`, запрет создания/редиректа файлов в репо через шелл, фильтр уверенности `>=80%`, строгий возврат через `send_message`):
  - `business-critic` (`11,416 B`): 5-шлюзовый аудит рынка, стратегии, цен и финмоделей с независимой перепроверкой `business_calc.py`, проверкой провенанса, `Hypothesis Ledger`, ПДн/SLA/`NON-BINDING PROPOSAL`.
  - `code-critic`: универсальный ревьюер кода (6 шлюзов, Deletion Shield & Scope-Escape Guard через `mpm-py`, `Rework Routing`, `Zero-Fix-On-Audit`, мини-аудит `Post-APPROVE Public Surface Sync`).
  - `incident-verifier`: верификатор инцидентов и форензики (Этап 3 / Трек 6, сверка с сырым `evidence.md`, 6-пунктная проверка и невоскрешение `FALSIFIED` гипотез из `Hypothesis Ledger`).
  - `security-auditor`: аудитор безопасности (OWASP Top 10, STRIDE, IDOR/изоляция тенантов, `mpm-git-guard secret-scan`, цепочка поставок: typosquatting, install-хуки, паритет lockfile, CVE).
- **`extras/manual-rules-fallback/`** — ручные плейбуки `@90-playbook-bootstrap.md`, `@91-playbook-handoff.md` и `@92-playbook-architecture.md` (`trigger: manual`) для сред без `skills/`.

---

## Миграция и обновление с версий до `v2.0` (`v1.x`) и `v2.0–v3.1` до `v3.2.0`

### Маршрут для пользователей устаревших версий (до `v2.0` / `v1.x` и `v2.0–v2.5`)
Если вы обновляетесь с версий до `v2.0` (где ещё не было слоя Python и `hooks.json`, либо плагин был скопирован вручную без симлинка), следуйте пошаговому алгоритму:

1. **Получите актуальный код**:
   ```bash
   cd ~/Projects/gemini-mpm
   git pull --ff-only
   ```
2. **Запустите автоматическую миграцию**:
   ```bash
   ./install.sh --migrate --lang ru
   ```
   *Что делает флаг `--migrate`*:
   - Безопасно сохраняет старую не-симлинк папку плагина в резервную копию `~/.gemini/config/plugins/agy-mpm-core.bak.<timestamp>`.
   - Проверяет наличие Python `>=3.8` в системе или разворачивает виртуальное окружение через `uv` / `virtualenv` / `venv`.
   - Пинит интерпретатор в `~/.gemini/config/agy-mpm-core.env`.
   - Прогоняет smoke-тест скрипта `destructive-cmd-guard.py` **ДО** активации хуков в Antigravity.
   - Создаёт корректный симлинк на выбранную редакцию (`ru/`).
3. **Проверьте окружение**:
   ```bash
   ./install.sh --doctor
   ```
   Запускает 5-этапную диагностику (статус установки и пин `agy-mpm-core.env`, доступные менеджеры окружений Python, источник резолва Python, smoke-тест `destructive-cmd-guard.py` и сьют юнит-тестов `tests/test_guards.py`; всего **`232+` Python-тестов** в `tests/`, плюс тесты канала обратной связи и `scanner.test.mjs`) — убедитесь, что все проверки завершились со статусом `PASS`.
4. **Проверьте и обновите проекты**:
   ```bash
   ./install.sh --check-projects ~/Projects/*
   ```
   В каждом проекте, где утилита порекомендует обновиться, откройте Antigravity и выполните:
   ```text
   /kit-bootstrap --migrate
   ```
   Это обновит проектный `GEMINI.md` и добавит `.agents/teamwork/` в `.gitignore` с гарантией нулевых потерь проектных правил.

---

## История изменений (Changelog)

> **Политика Changelog**: фиксируются только **MAJOR (`X.0.0`)** и **MINOR (`x.Y.0`)** вехи по реальным git-тегам; единичные багфиксы и **PATCH-релизы (`x.y.Z`, `Z > 0`)** исключаются. Полная история версий доступна в [README.ru.md](../README.ru.md#10-история-изменений-changelog).

### `v4.6.0` — Встроенное ленивое обновление моделей, `/kit-models` и `/kit-help`
- **Встроенное ленивое 7-дневное обновление и `install.sh`**: инициализирует `~/.gemini/config/mpm-models.json` при установке/миграции и проверяет свежесть (`[OK]`/`[INFO]`/`[WARN]`) в `--doctor`, лениво обновляя при истечении `7d` TTL (`320` Python-тестов).
- **Скилл `/kit-models` (`refresh` | `status` | `approve` | `override` | `clear`)**: принудительно обновляет живой каталог, показывает статус слотов, явный `approve` для `frontier`-апгрейдов и переопределения слотов через `scripts/mpm-models.py`.
- **Скилл `/kit-help` и стартовая карточка**: добавляет понятный гид по всем `14` скиллам по задачам (`/kit-help [topic]`) и подсказки быстрых команд после `install.sh` и `/kit-bootstrap`.

### `v4.5.0` — Динамический 3-слотовый реестр моделей (`mpm-models.py`)
- **3-слотовая архитектура без зашитых моделей (`FAST` / `WORKHORSE` / `FRONTIER`)**: заменяет статические имена моделей в EN + RU `rules/`, `skills/` и `agents/` на переносимые слоты тиров и fail-closed блокировки `FRONTIER` для `S1`/`S2` и ролей критиков.
- **Pure-stdlib CLI реестра (`scripts/mpm-models.py`)**: управляет `~/.gemini/config/mpm-models.json` (`init | ingest | approve | override | resolve | status | diff`) с TTL `7d`, транзитивным разрешением `replaces` и явными `user_overrides`.
- **Тестовое покрытие (`tests/test_mpm_models.py`)**: добавляет `13` юнит- и security-тестов (всего `319` Python-тестов) на валидацию схемы, fail-closed блокировки, переопределения и замены устаревших моделей.

### `v4.4.0` — Проектный opt-in для трейлеров и локальный лог аудита (`review-config`, `review-log`)
- **`review-config` (`scripts/mpm-git-guard.py`)**: читает/атомарно пишет `.agents/mpm-config.json` (`unset | on | off`, сохраняет прочие ключи, отвергает битый JSON/не-bool/выход через симлинк, показывает `audit_gitignored` + `gitignore_hint`).
- **`review-log` (`scripts/mpm-git-guard.py`)**: дописывает записи только ревьюера в `.agents/audit/review-log.jsonl` (в `.gitignore`) и ищет через `--query` (`--commit`, `--role`, `--limit`, от новых к старым, счётчик `corrupt_lines`).
- **Правила и тесты (`rules/00`, `rules/02` EN + RU, `tests/test_review_trailer.py`, `tests/test_guards.py`)**: при `unset` один раз спрашивает пользователя и всегда пишет локальный лог.

### `v4.3.0` — Трейлеры аудита только ревьюера (`mpm-git-guard.py review-trailer`)
- **Pure-stdlib `review-trailer` (`scripts/mpm-git-guard.py`)**: RFC-822/Git-трейлеры только ревьюера (`Reviewed-By-Model: <role> | <model> (<effort>)`, `Review-Verdict: APPROVE`, опционально `Review-Round: <N>`) в форматах `text` / `json`, с белым списком ролей, дедупликацией, проверкой управляющих символов/`|`/длины, `--round` (`1..99`) и `SECRET_PATTERNS`.
- **Правила (`rules/00`, `rules/02`, EN + RU)**: обязательный формат для санкционированных коммитов/PR/мерджей после `APPROVE` и строгий запрет метаданных maker/исполнителя/воркера/оркестратора.
- **Тесты (`tests/test_review_trailer.py`, `tests/test_guards.py`)**: сквозной `git commit --trailer` и контракты EN+RU (`TestV430ReviewTrailersContract`).

### `v4.2.0` — Упаковщик безопасных анонимных баг-репортов (`/kit-bugreport`)
- **Скилл и правило (`skills/kit-bugreport/SKILL.md`, `rules/00-core-guardrails.md`, EN + RU)**: ручной `/kit-bugreport` и проактивное предложение только при дефекте внутри самого `gemini-mpm` (с явным уведомлением об анонимизации и обязательным предпросмотром).
- **2-шаговый упаковщик (`scripts/mpm-bugreport.py`)**: предпросмотр без `--confirmed`, безопасная шифрованная анонимная отправка (`--send-worker --confirmed`, `AGY_MPM_BUGREPORT_URL`), предзаполненный URL GitHub Issue (`--github-url`), `gh issue create` (`--gh-issue --confirmed`) или буфер обмена (`--copy --confirmed`).
- **Безопасный приём и шаблон Issue (`../companions/bugreport-worker/`, `../.github/ISSUE_TEMPLATE/bug_report.yml`)**: опциональный self-hosted приёмник проверенных обезличенных отчётов (ноль зашитых секретов) и публичный шаблон формы Issue.

### `v4.1.0` — Встроенный компаньон `agy-mpm-landscape` и автоустановка
- **Встроенный read-only UI-сайдкар ([`../companions/landscape/`](../companions/landscape/))**: `agy-mpm-landscape` на чистом Node.js ESM (`0` внешних npm-зависимостей) для мониторинга транскриптов `brain/` и `.system_generated/swarm/` с самокалибрующимися диапазонными ETA по волнам.
- **Единый `install.sh`**: авто-симлинк `agy-mpm-core` + `agy-mpm-landscape`, опция `--no-landscape`, проверки `--status` / `--doctor` (`node --test`) / `--uninstall` и мягкое предупреждение при отсутствии Node.js (при первом включении UI-плагина нужен перезапуск Antigravity App).

### `v4.0.0` — Замкнутый цикл `Visible Self-Check`, веер по оркестраторам, честные ETA и AST-усиленные гарды
- **Замкнутая ответственность исполнения (`rules/03` §2.1, `rules/01`, `skills/kit-orchestration`, `scripts/stop_guard_checks.py`, EN + RU)**: переводит `Visible Self-Check` в обязательный замыкающий шлюз (Контур A инлайн с `T0` / `Zero-Fix-On-Audit` или Контур B параллельным веером ВСЕМ оркестраторам) с глобальным предохранителем `3/3` (`ask_question`) и детерминированным `Stop`-хуком. *(Включает `v3.4.0`, вышедшую ранее в ту же ночь.)*
- **Дельта-перепроверки и честные диапазонные ETA (`rules/01`, `skills/kit-orchestration`)**: режим повторного ревью `DELTA_CHECK` / `SKIP` / `FULL_RESET` плюс событийные `ETA ~X–Y min | elapsed Xm | phase P/T | N active` без 5-мин спама в чате (в паре с опциональной локальной боковой панелью `agy-mpm-landscape`).
- **AST-гарды и снижение шума вотчдога (`213` тестов)**: AST-проверка инлайн-Python (`python_inline_guard.py`), рекурсивный шелл-гард (`shell_scan_ops.py`, `shell_subst_guard.py`, `trap EXIT`, литеральные scratch-переменные) и очистка шума `mpm-live-watch.py` (`--max-errors 3`, `watch_transcript_io.py`).

### `v3.4.0` — Замкнутый цикл `Visible Self-Check`, веер по оркестраторам и усиленные гарды
- **Замкнутый протокол `Visible Self-Check` (`rules/03` §2.1, `rules/01`, `skills/kit-orchestration`)**: явные статусы `PASS | N/A — <причина> | ACTION_REQUIRED | BLOCKED` на аналитических/бизнес-отчётах **и после завершения ЛЮБОГО мультиагентного флоу** (`teamwork`, `/swarm`, `Mode 3`); быстрый чистый выход; глобальный `Cycle k/3` (`self-check-state.json`); Контур A инлайн (`T0 Circuit-Breaker` + `Zero-Fix-On-Audit`) и Контур B параллельным веером ВСЕМ оркестраторам с отложенной уборкой; порог `3/3` -> `ask_question`.
- **Детерминированный `Stop`-хук (`scripts/swarm-stop-guard.py`, `scripts/stop_guard_checks.py`)**: требует закрывающий разбор, делегирование или эскалацию при `ACTION_REQUIRED`/`BLOCKED` (макс. 1 повтор на ход, `0` токенов на чистых ответах).
- **Доработки после `v3.3.0` (`98110d5`)**: AST-проверка инлайн-Python (`python_inline_guard.py`), снижение шума вотчдога (`mpm-live-watch.py`, `watch_helpers.py`) и режим повторного ревью `DELTA_CHECK` / `SKIP` / `FULL_RESET` (`rules/01`).

### `v3.3.0` — Шлюз живых источников и свежести, `--greenfield`-онбординг и усиленные гарды
- **Шлюз живых источников и свежести (`rules/{00,02,30}`, `agents/{code-critic,business-critic}`, `kit-roles`, `kit-research`, `kit-brainstorm`)**: запрет полагаться на память весов модели или старые копии для внешних API, версий SDK, цен, статистики и состояния продуктов. Добавляет `external_contracts_verified` (`[Verified Live YYYY-MM-DD]`, `HIGH` `BLOCK` на непроверенные `S1` API), `LIVE_CHECK_REQUIRED` для оффлайн `TypeName="research"`, 3 уровня свежести (`<=3m` / `<=6–12m` / `<=24m`) и обязательную проверку эволюции/Changelog продукта (`v1→v2`, закрытия, ребрендинги).
- **`/kit-bootstrap --greenfield` и маршрутизация веб-исследований на `TypeName="self"`**: пустые папки без `.git` и инструкций автоматически идут в `--greenfield` (`--migrate` приоритетнее), направляя веб-/рыночный сбор в сетевой `TypeName="self"` вместо оффлайн `TypeName="research"`, и запрещают тег `[VERIFIED]` для сырых сниппетов поиска.
- **Усиленные `Stop`-хук, watchdog и гард подстановок (`178` тестов)**: не-`/swarm` проверка `dangling_question` (`stop_guard_checks.py`, линейные regex) и гарды `raw_dump`/пост-алерт зависаний; построчные смещения JSONL, дочитывание `transcript_full.jsonl` до `exit 11` и проверка снятых родителей (`watch_transcript_io.py`); разбор вложенных `$(...)`/`${...}` в двойных кавычках (`shell_tokens.py`) и линейный рекурсивный аудит подстановок и неэкранированных heredoc (`shell_scan_ops.py`, `shell_subst_guard.py`).

### `v3.2.0` — Go-To-Market, Клиентский успех, оркестрация Трека 7 и бизнес-`--deep-kb`
- **Скиллы `/kit-gtm` и `/kit-clients`**: авто-активируемые и ручные 4-фазные коммерческие воркфлоу (ICP/каналы/воронка `MEDDPICC`/`BANT` + онбординг 30/60/90 с `TTFV`, `Account Health Score`, `Save-Play`, QBR, `Scope-Guard`, `NDR` через `business_calc.py` и защита ПДн/`.agents/rules/11-*`) с опциональными мостами без затрат и шлюзом `business-critic`.
- **Оркестрация Трека 7, `15` пресетов `/kit-roles` и бизнес-`--deep-kb`**: сквозной бизнес-конвейер `track-7-business.md`, пресеты `gtm-growth-strategist.md` и `client-success-lead.md`, а также классификация `workspace_profile: code | hybrid | business-repo` в `--deep-kb`.

### `v3.1.0` — Набор для исследования рынка, стратегии и детерминированного финмоделирования
- **Протокол бизнес-строгости (`rules/30-domain-business-rigor.md`, `trigger: model_decision`, `8,424 B` — `0` токенов тела на старте)**: теги `[VERIFIED]` / `[ESTIMATED]` / `[ASSUMED]` (`UNKNOWN`), правило невоскрешения `Hypothesis Ledger`, редакция `.agents/rules/11-*` / ПДн, `NON-BINDING PROPOSAL` и эскалация `S1` на `business-critic`.
- **Детерминированный финкалькулятор (`scripts/business_calc.py`, `379` LOC stdlib Python >=3.8)**: `unit-economics` (GM-скорректированный CAC payback, защита `churn=0`, 5-строчная матрица), `runway-pnl` (`bear`/`base`/`bull` 1..36 мес., `break_even_month`, `runway_months`, `peak_funding_need`, `NDR`) и `tam-sam-som` (bottom-up + проверка `>25%` с top-down), с отклонением `NaN`/нулевых знаменателей.
- **Скиллы `/kit-research` и `/kit-strategy` + агент `business-critic` + `13` пресетов `/kit-roles`**: авто-активируемые и ручные воркфлоу исследования и стратегии/финмоделирования (с опциональными мостами без затрат), read-only `agents/business-critic.md` (`>=80%` фильтр) и пресеты `market-researcher.md`, `finance-modeler.md`, `business-critic.md`.

### `v3.0.0` — Органическое проектирование и сквозная верификация цикла
- **Органический `/kit-brainstorm` (`Organic Ideation Gate`)**: авто-активация 4-этапного брейншторма (`Elephant` -> `Goldfish` -> Адаптивный шлюз владельца -> `ADR` / `generative_ui` / `HSDF`) в `rules/00`, `rules/01`, `spec-architect` и `skills/kit-brainstorm/SKILL.md`.
- **Шлюз визуальной критики и `Goldfish Pass`**: 4 состояния UI + 3 вьюпорта (`1920x1080`, `768x1024`, `375x667`) + `browser`/`BROWSER_HOST_FACTS` (`rules/28`, `qa-user-tester`) и проверка документации с нуля (`public-surface-sync`).
- **Негативные API-контракты, Supply-Chain пре-чек, `Hypothesis Ledger` и `Pre-Push Changelog Gate`**: детерминированные коды `400..504`, аудит lockfile/typosquatting/CVE, правило невоскрешения `FALSIFIED`-гипотез и обязательное обновление Changelog для `MINOR`/`MAJOR` (`patch == 0`) релизов.
