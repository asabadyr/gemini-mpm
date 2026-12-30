<img src="assets/logo.svg" width="88" align="right" alt="agy-mpm-kit logo" />

# `gemini-mpm` (`agy-mpm-core`)

**Переносимый набор мультиагентной инженерии, контекстно-изолированного код-ревью и компактных правил для Google Antigravity (IDE, Antigravity 2.0 App и `agy` CLI)**

**[🇬🇧 English](README.md) | [🇷🇺 Русский](README.ru.md)**

`v4.6.0` · **Лицензия MIT** · **Нативные PreToolUse + Stop хуки и 0 демонов** · **`~7.5K` EN / `~9.3K` RU стартовых токенов (бюджет `20K`)** · **Редакции EN + RU**

> **Полная документация находится в [GitHub Wiki](https://github.com/asabadyr/gemini-mpm/wiki/Home-RU)** — быстрый старт, архитектура и бюджет токенов, оркестрация и роли, хуки безопасности и приватность, бизнес-набор, топологии установки и полная история изменений (EN + RU).

---

`gemini-mpm` (`agy-mpm-kit`) упаковывает мультиагентную инженерную дисциплину, рыночную и финансовую строгость и детерминированные хуки безопасности в **100% нативные примитивы Google Antigravity** — без фоновых демонов и внешних CLI-обёрток. Установите ядро один раз глобально, разворачивайте тонкие проектные адаптеры за ~90 секунд и поддерживайте чистоту архитектуры, дисциплину верификации и предсказуемый бюджет моделей во всех репозиториях при **`~7.5K` EN / `~9.3K` RU стартовых токенов** (`~37.4%` от лимита `20K` для EN; `rules/30` даёт `0` токенов тела правила на старте за счёт `model_decision`), с нативными редакциями **EN + RU** и встроенной боковой панелью [`companions/landscape/`](companions/landscape/) без внешних зависимостей.

---

## Почему `gemini-mpm`?

1. **Замкнутый `Visible Self-Check` + предохранитель `3/3`**
   Открытые пункты `ACTION_REQUIRED` / `BLOCKED` в аналитических отчётах или после завершения мультиагентных потоков (`teamwork`, `/swarm`, Mode 3) автоматически запускают разбор на месте (`Контур A`, прямой доразбор с соблюдением быстрого инлайн-пути `T0` и запрета самоправок после ревью `Zero-Fix-On-Audit`) или параллельный веер участвующим оркестраторам (`Контур B`, доразбор через оркестратор), опираясь на глобальный стоп-кран `3/3` (`ask_question`) и детерминированный `Stop`-хук.
2. **Асимметричный Maker-Checker + дельта-перепроверки `DELTA_CHECK`**
   Четыре контекстно-изолированных read-only критика (`code-critic`, `security-auditor`, `incident-verifier`, `business-critic`) обеспечивают `Zero-Fix-On-Audit` (запрет самоправок после ревью) и фильтр уверенности `>=80%`. Повторные ревью сужаются до `prev_findings` + `rework_diff` (`DELTA_CHECK`) или `SKIP` для незатронутых доменов, оставляя `FULL_RESET` для смены архитектуры/контрактов.
3. **Нативный `PreToolUse` Deletion Shield, `Stop`-хук и zero-token телеметрия**
   Stdlib-гарды `hooks.json` блокируют `rm`, `git clean`, `git reset --hard`, `git push --force` и небезопасные heredoc/инлайн-Python через AST и quote-aware парсер шелла ещё до выполнения, дополняясь вотчдогом `mpm-live-watch.py` (`--checkpoint`, коды `10..20`) и боковой панелью `agy-mpm-landscape` с `0` токенов в чате.
4. **Шлюз живых источников (Live Source & Freshness Gate) + Бизнес-набор**
   Запрещает опираться на устаревшую память обучения для внешних API, SDK, цен и рыночных данных (`[Verified Live YYYY-MM-DD]`), а `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients` и `scripts/business_calc.py` формируют размеченную источниками юнит-экономику, 3-сценарный P&L и коммерческие планы со шлюзом `business-critic`.
5. **Трейлеры аудита только ревьюера, `review-config` и `/kit-bugreport`**
   `mpm-git-guard.py` поддерживает проектный opt-in `review-config` (`unset | on | off`) для трейлеров `Reviewed-By-Model` / `Review-Verdict`, всегда фиксируя очищенные записи в `.agents/audit/review-log.jsonl` (в `.gitignore`); `/kit-bugreport` собирает 2-шаговые обезличенные отчёты о дефектах самого `gemini-mpm` с обязательным предпросмотром.

---

## Визуальный обзор

![PreToolUse Deletion Shield & Doctor Live Output](assets/demo-pretooluse-guard.gif)

*Детерминированный stdlib-гард `PreToolUse` блокирует `git clean`, `git push --force` и `shell_heredoc_write` до выполнения, а `--doctor` и `320` Python-тестов в `tests/` подтверждают живую верификацию.*

![AGY MPM Kit Pipeline](assets/demo-orchestration-cycle.png)

*Полный мультиагентный цикл: органический `/kit-brainstorm` + `--deep-kb` → ограниченная `Wave 1` (`<=60%` CPU/RAM) → изолированный `code-critic` → `Post-APPROVE` Public Surface Sync и `Pre-Push Changelog Gate`.*

---

## Трёхуровневая загрузка и бюджет токенов (`~7.5K` EN / `~9.3K` RU из `20K`)

Вместо загрузки монолитного промпта в каждый ход `gemini-mpm` делит инструкции на три нативных уровня Antigravity:

```text
Уровень 1 (~7.5K EN / ~9.3K RU из бюджета 20K)
  ├── rules/00..01 (always_on: Базовые гарды, оркестрация)
  └── rules/02..04 (model_decision, на старте только описания: Maker-Checker, форензика, БЗ)
Уровень 2 (0 стартовых токенов — ленивые триггеры glob и model_decision)
  ├── rules/20..28 (9 стековых пакетов: тесты/контракты, Python, TS/JS, Go, Rust, SQL, K8s, JVM/.NET, UI)
  └── rules/30     (Бизнес- и финстрогость — model_decision, 0 токенов тела на старте)
Уровень 3 (0 стартовых токенов — вызов по требованию)
  ├── skills/kit-*/ (14 воркфлоу + 15 пресетов ролей + плейбуки Треков 4–7)
  └── agents/*.md   (4 read-only критика с маской инструментов)
Хуки и компаньоны (0 токенов в чате — защита на уровне ОС и живой UI)
  └── hooks.json + scripts/* + companions/landscape/ (боковая панель agy-mpm-landscape)
```

---

## Быстрый старт за 2 минуты

**Установка в 1 команду через CLI (редакция EN, без `git clone`):**

```bash
agy plugin install https://github.com/asabadyr/gemini-mpm
```

**Полный установщик (переключение `EN`/`RU` одним симлинком, пиннинг Python и `agy-mpm-landscape`):**

```bash
git clone https://github.com/asabadyr/gemini-mpm.git ~/Projects/gemini-mpm
cd ~/Projects/gemini-mpm

./install.sh --lang en                  # По умолчанию: ядро EN + панель agy-mpm-landscape
# ./install.sh --lang ru                # Нативное ядро RU + панель agy-mpm-landscape
# ./install.sh --lang en --no-landscape # Только правила и хуки ядра (без UI-сайдкар панели)
./install.sh --doctor                   # Проверка симлинков, Python-обёртки и гардов/ландшафта
```

> `./install.sh --lang en|ru` управляет единым симлинком активной редакции (`agy-mpm-core`) без задвоения правил, закрепляет найденный интерпретатор Python (`~/.gemini/config/agy-mpm-core.env`) для запусков из GUI Dock и подключает [`companions/landscape/`](companions/landscape/), если не передан `--no-landscape`. При первом включении `agy-mpm-landscape` перезапустите Antigravity App один раз. Нужен быстрый обзор или синк моделей? Вызывайте `/kit-help` в любой момент или `/kit-models refresh` для принудительного обновления 7-дневного реестра моделей.

### С какой команды начать в существующем проекте?

| Состояние проекта | Рекомендуемая команда | Что происходит на Шаге 1 |
|---|---|---|
| **Крупный проект БЕЗ документации и памяти ИИ** | `/kit-bootstrap --deep-kb` | Read-only скан -> 1 подтверждение -> `Index Surveyor` + `Code Researchers` + шлюз владельца `Phase 2.5` + 2-раундовая проверка БЗ + `BRIEF.md` / `DEEP-DIVE.md` |
| **Проект, где УЖЕ есть правила** (`CLAUDE.md`, `.cursorrules`, `GEMINI.md`) | `/kit-bootstrap --migrate` | Сохраняет копии старых правил в `scratch/rule-migration-backup/` и переносит без потерь и перезаписи (`--migrate --deep-kb` дополнительно строит БЗ) |
| **Небольшая библиотека / CLI** (`<5` модулей) | `/kit-bootstrap --lite` | Разворачивает компактный адаптер `GEMINI.md` + `.agents/` после read-only сканирования и 1 подтверждения |
| **Адаптер уже есть, нужна глубокая БЗ** | `/kit-wiki-sync --init` | Запускает полный конвейер глубокого онбординга БЗ поверх существующего адаптера |

### Повседневные слэш-команды (`14` скиллов)

| Команда | Назначение |
|---|---|
| `/kit-bootstrap` | Онбординг репо (`--lite`, `--full`, `--migrate`, `--deep-kb`, `--greenfield`) с авто-детектом `external_surfaces:` |
| `/kit-brainstorm` | 4-фазное проектирование (`Elephant` варианты -> свежий взгляд `Goldfish` -> Шлюз владельца -> `3-Gate Nygard ADR` / `HSDF`) |
| `/kit-architecture` | Аудит God-файлов (`>400/600` LOC), вынос DRY, паттерны SOLID/OOP и глубокие гайды по 12 стекам |
| `/kit-orchestration` | Плейбуки Треков 4–7 (Деплой, Миграции/Бэкфиллы, Форензика, Бизнес-кампании) и `teamwork`/`/swarm` |
| `/kit-roles` | `15` переносимых контрактов `role_preset:` + рецепты масок тулов `define_subagent` |
| `/kit-wiki-sync` | Фоновая 3-агентная синхронизация БЗ/доков (`Analyst -> Editor <-> Reviewer`) + алиас `--init` для глубокой БЗ |
| `/kit-handoff` | Пауза/возобновление сессий через очищенный `.agents/handoffs/LATEST.md` и выжимка уроков в `/learn` |
| `/kit-models` | Управление 3-слотовым реестром моделей (`refresh`, `status`, `approve`, `override`, `clear`) с TTL `7d` |
| `/kit-help` | Понятный гид по всем `14` скиллам по задачам (`/kit-help [start\|code\|models\|business\|safety]`) |
| `/kit-research` | 5-фазное исследование рынка, конкурентов, цен и VoC с тегами `[VERIFIED]` и шлюзом `business-critic` |
| `/kit-strategy` | Lean/BMC Canvas, JTBD, OKR/AARRR, Pre-Mortem и 3-сценарный P&L через `scripts/business_calc.py` |
| `/kit-gtm` | Сегментация ICP/Anti-ICP, каналы `ICE`/`RICE`, воронка `MEDDPICC`/`BANT` и 4-недельный план запуска |
| `/kit-clients` | Онбординг 30/60/90 `TTFV`, `Health Score` (`Green`/`Yellow`/`Red`), `Save-Play`, QBR и `Scope-Guard` |
| `/kit-bugreport` | 2-шаговый упаковщик обезличенных баг-репортов о подтверждённых дефектах самого `gemini-mpm` |

Подробности `--migrate`, пиннинга Python для GUI Dock, `--doctor` и `--check-projects` — в [Руководстве по быстрому старту (RU)](https://github.com/asabadyr/gemini-mpm/wiki/Quick-Start-Guide-RU).

---

## Документация и полные руководства (GitHub Wiki)

Архитектурные схемы, расчёт бюджета токенов, 15 пресетов ролей, устройство хуков и топологии установки собраны в двуязычной GitHub Wiki:

| Раздел | Содержание |
|---|---|
| **[Главная и обзор (RU)](https://github.com/asabadyr/gemini-mpm/wiki/Home-RU)** | Философия ядра, ключевые возможности, маршрутизация по аудиториям, шпаргалка по скиллам/агентам и карта гайдов EN/RU |
| **[Быстрый старт (RU)](https://github.com/asabadyr/gemini-mpm/wiki/Quick-Start-Guide-RU)** | Установка через CLI/скрипт, режимы `/kit-bootstrap`, `--deep-kb`, `--doctor`, повседневные команды |
| **[Архитектура и бюджет токенов (RU)](https://github.com/asabadyr/gemini-mpm/wiki/Architecture-and-Token-Budget-RU)** | Монолит vs уровневая загрузка, раскладка `~7.5K` EN / `~9.3K` RU токенов, пирамида контрактов, матрица `S1`/`S2` |
| **[Оркестрация и роли (RU)](https://github.com/asabadyr/gemini-mpm/wiki/Orchestration-and-Roles-RU)** | 3 режима работы, `teamwork`/`/swarm`, замкнутый `Visible Self-Check`, `DELTA_CHECK`, 15 пресетов `/kit-roles` |
| **[Хуки безопасности и приватность (RU)](https://github.com/asabadyr/gemini-mpm/wiki/Safety-Hooks-and-Privacy-RU)** | `PreToolUse` Deletion Shield, AST/shell-гарды, `Stop`-хук, `mpm-live-watch`, `review-config`/`review-log`, `/kit-bugreport` |
| **[Бизнес-набор (RU)](https://github.com/asabadyr/gemini-mpm/wiki/Business-Suite-RU)** | `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, Трек 7, `business_calc.py`, `business-critic` |
| **[Топологии установки и кастомизация (RU)](https://github.com/asabadyr/gemini-mpm/wiki/Installation-Topologies-and-Customization-RU)** | 4 мультипроектные топологии (`realpath`), авто-пиннинг `mpm-py`, свои стековые правила (`29-*`), лимит `<24KB` |
| **[История изменений (RU)](https://github.com/asabadyr/gemini-mpm/wiki/Changelog-RU)** | Полная история релизов от `v2.0.0` до `v4.4.x` |

---

## Компактная карта возможностей

| Слой | Компоненты | Ключевые особенности |
|---|---|---|
| **Правила** | `rules/00..04`, `20..28`, `30` | Ядро в табличном сжатии (`Caveman-compressed`, `00..04`), `9` языковых `glob`-пакетов (`20..28`) с `0` токенов в простое, бизнес-протокол `model_decision` (`30`, `0` токенов тела на старте) |
| **Скиллы (`14`)** | `skills/kit-*/` | `/kit-bootstrap`, `/kit-brainstorm`, `/kit-architecture`, `/kit-orchestration`, `/kit-roles` (`15` пресетов), `/kit-handoff`, `/kit-wiki-sync`, `/kit-models`, `/kit-help`, `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, `/kit-bugreport` |
| **Критики (`4`)** | `agents/*.md` | Read-only субагенты с маской инструментов: `code-critic`, `security-auditor`, `incident-verifier`, `business-critic` (фильтр `>=80%`) |
| **Хуки и утилиты** | `hooks.json`, `scripts/`, `companions/landscape/` | `destructive-cmd-guard.py` + AST/shell-сканеры, `swarm-stop-guard.py`, `mpm-live-watch.py`, `mpm-git-guard.py`, `business_calc.py`, `mpm-bugreport.py`, боковая панель `agy-mpm-landscape` |
| **Редакции** | `plugin.json`, `ru/plugin.json` | Нативные редакции EN + RU (`agy-mpm-core v4.6.0; agy-mpm-core-ru v4.6.0; MIT`), переключение одним симлинком через `./install.sh --lang en\|ru` |

Детали русской редакции см. в [`ru/README.md`](ru/README.md); устройство zero-dependency панели субагентов и ETA — в [`companions/landscape/`](companions/landscape/).

### Контекстно-изолированные read-only критики (`agents/`, `4` агента)

| Агент-критик | Зона аудита и ответственность | Ограничения |
|---|---|---|
| `code-critic` | Аудит диффов, цепочек вызовов, качества тестов и соблюдения правил | Только чтение/проверка (`0` правок репо), фильтр `>=80%`, `DELTA_CHECK` |
| `security-auditor` | Аудит OWASP, STRIDE, мультитенантной изоляции и lockfile/CVE зависимостей | Только чтение/проверка (`0` правок репо), фильтр `>=80%` |
| `incident-verifier` | Верификация Stage 3 инцидентов и форензики Трека 6 по сырым фактам `evidence.md` | Только чтение/проверка (`0` правок репо), 6-пунктовая проверка |
| `business-critic` | Аудит исследований рынка, прайсинга, финмоделей и защиты ПДн/SLA | Только чтение/проверка (`0` правок репо), сверка с `business_calc.py` |

---

## Обновление, диагностика и проверка тестами

```bash
git pull origin main && ./install.sh --lang ru   # Обновить симлинки после git pull
./install.sh --status                             # Показать активную редакцию, Python и landscape
./install.sh --doctor                             # Проверить хуки, обёртки и тесты landscape (node --test)
./install.sh --check-projects ~/Projects/*        # Проверить совместимость проектных адаптеров
python3 -m unittest discover -s tests -p "test_*.py"  # Прогнать все 320 Python-тестов гардов и контрактов
```

---

## История изменений (Changelog)

> **Политика Changelog**: фиксируются **MAJOR (`X.0.0`)** и **MINOR (`x.Y.0`)** вехи; единичные багфиксы и **PATCH-релизы (`x.y.Z`, `Z > 0`)** исключены (полная история в [Changelog Wiki (RU)](https://github.com/asabadyr/gemini-mpm/wiki/Changelog-RU)).

### `v4.6.0` — Встроенное ленивое обновление моделей, `/kit-models` и `/kit-help`
- **Встроенное ленивое 7-дневное обновление и `install.sh`**: инициализирует `~/.gemini/config/mpm-models.json` при установке/миграции и проверяет свежесть (`[OK]`/`[INFO]`/`[WARN]`) в `--doctor`, лениво обновляя при истечении `7d` TTL (`320` Python-тестов).
- **Скилл `/kit-models` (`refresh` | `status` | `approve` | `override` | `clear`)**: принудительно обновляет живой каталог, показывает статус слотов, явный `approve` для `frontier`-апгрейдов и переопределения слотов через `scripts/mpm-models.py`.
- **Скилл `/kit-help` и стартовая карточка**: добавляет понятный гид по всем `14` скиллам по задачам (`/kit-help [topic]`) и подсказки быстрых команд после `install.sh` и `/kit-bootstrap`.

### `v4.5.0` — Динамический 3-слотовый реестр моделей (`mpm-models.py`)
- **3-слотовая архитектура без зашитых моделей (`FAST` / `WORKHORSE` / `FRONTIER`)**: заменяет статические имена моделей в EN + RU `rules/`, `skills/` и `agents/` на переносимые слоты тиров и fail-closed блокировки `FRONTIER` для `S1`/`S2` и ролей критиков.
- **Pure-stdlib CLI реестра (`scripts/mpm-models.py`)**: управляет `~/.gemini/config/mpm-models.json` (`init | ingest | approve | override | resolve | status | diff`) с TTL `7d`, транзитивным разрешением `replaces` и явными `user_overrides`.
- **Тестовое покрытие (`tests/test_mpm_models.py`)**: добавляет `13` юнит- и security-тестов (всего `319` Python-тестов) на валидацию схемы, fail-closed блокировки, переопределения и замены устаревших моделей.

### `v4.4.0` — Проектный opt-in для трейлеров и локальный журнал аудита (`review-config`, `review-log`)
- **Проектный opt-in (`scripts/mpm-git-guard.py review-config`)**: атомарно читает и сохраняет `.agents/mpm-config.json` (`unset | on | off`), отклоняя битые значения и симлинки и сообщая статус `audit_gitignored` без молчаливой правки `.gitignore`.
- **Всегда включённый локальный лог (`scripts/mpm-git-guard.py review-log`)**: дописывает очищенные записи только ревьюера в `.agents/audit/review-log.jsonl` (в `.gitignore`) с фильтром `--query` (`--commit`, `--role`, `--limit`) и правилом одного вопроса в `rules/00` и `rules/02`.

### `v4.3.0` — Трейлеры аудита только ревьюера (`mpm-git-guard.py review-trailer`)
- **Pure-stdlib подкоманда `review-trailer`**: валидирует и выводит очищенные RFC-822/Git-трейлеры (`Reviewed-By-Model`, `Review-Verdict: APPROVE`, опционально `Review-Round`) со строгим белым списком ролей ревьюера и сканированием `SECRET_PATTERNS`.
- **Правило только ревьюера (`rules/00`, `rules/02`, EN + RU)**: добавляет модель и effort одобрившего ревьюера в санкционированные коммиты, PR и мерджи при полном запрете метаданных maker/воркера/оркестратора.

### `v4.2.0` — Упаковщик безопасных анонимных баг-репортов (`/kit-bugreport`)
- **2-шаговый упаковщик с предпросмотром (`skills/kit-bugreport`, `scripts/mpm-bugreport.py`)**: запускается вручную или при подтверждённом дефекте самого `gemini-mpm`, удаляя секреты, пути, email, IP и имена проектов в Markdown-предпросмотр с требованием `--confirmed` перед отправкой.
- **Гибкие каналы отправки (`companions/bugreport-worker/`, `.github/ISSUE_TEMPLATE/bug_report.yml`)**: поддерживает опциональную анонимную шифрованную отправку (`AGY_MPM_BUGREPORT_URL`), предзаполненный URL GitHub Issue, `gh issue create` или копирование в буфер.

### `v4.1.0` — Встроенный компаньон `agy-mpm-landscape` и автоустановка
- **UI-сайдкар без внешних зависимостей ([`companions/landscape/`](companions/landscape/))**: read-only панель на Node.js ESM, отслеживающая транскрипты `brain/` и деревья `.system_generated/swarm/` с волновыми диапазонными ETA и нулевым расходом токенов в чате.
- **Единый установщик (`install.sh`)**: автоматически подключает оба плагина `agy-mpm-core` и `agy-mpm-landscape` (отключается флагом `--no-landscape`), расширяя `--status`, `--doctor` и `--uninstall`.

<details>
<summary>Более ранние минорные и мажорные релизы (v2.0.0 – v4.0.0)</summary>

- **`v4.0.0` / `v3.4.0`**: замкнутый цикл `Visible Self-Check` (`Контур A`/`B`, стоп-кран `3/3`, `Stop`-хук), `DELTA_CHECK` / `SKIP` / `FULL_RESET`, событийные диапазонные `ETA`, AST-анализатор инлайн-Python и вотчдог без шума (`mpm-live-watch.py`).
- **`v3.0.0` – `v3.3.0`**: Шлюз живых источников, Бизнес-набор (`/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, Трек 7, `business_calc.py`, `business-critic`), органический `/kit-brainstorm`, шлюз дизайн-критики (`rules/28`) и `Pre-Push Changelog Gate`.
- **`v2.0.0` – `v2.14.0`**: `PreToolUse` Deletion Shield, `mpm-git-guard.py`, `Post-APPROVE` Public Surface Sync, `Stop`-хук `/swarm`, `--deep-kb` / `--init` со шлюзом `Phase 2.5` и `BRIEF.md` / `DEEP-DIVE.md`, `/kit-roles` и `run_workflow` `/kit-wiki-sync`.

</details>

---

## Благодарности, атрибуция и лицензия MIT

- **[Bob Matsuoka (`@bobmatnyc`)](https://github.com/bobmatnyc)** и контрибьюторы проектов [**`claude-mpm`**](https://github.com/bobmatnyc/claude-mpm), [**`claude-mpm-agents`**](https://github.com/bobmatnyc/claude-mpm-agents) и [**`claude-mpm-skills`**](https://github.com/bobmatnyc/claude-mpm-skills) — за разработку табличного Caveman-сжатия промптов, формата делегирования HSDF, 5-фазной систематической отладки, контекстно-изолированного ревью `code-critic` с порогом уверенности, инспекции анти-тавтологичности тестов, типизированной ограниченной памяти и 7-секционных слепков передачи сессий.
- **Michael Nygard** — за формат легковесных архитектурных записей (ADR), дополненный здесь 3-критериальным входным фильтром.
- **Bertrand Meyer** — за принципы Design by Contract (предусловия, постусловия, инварианты), лежащие в основе 3-уровневой пирамиды контрактного тестирования.

Распространяется под лицензией [MIT License](LICENSE). Copyright (c) 2026 Contributors.
