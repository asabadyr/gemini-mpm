<img src="assets/logo.svg" width="88" align="right" alt="agy-mpm-kit logo" />

# `gemini-mpm` (`agy-mpm-core`)

**Переносимый набор мультиагентной инженерии, контекстно-изолированного код-ревью и компактных правил для Google Antigravity (IDE, Antigravity 2.0 App и `agy` CLI)**

**[🇬🇧 English](README.md) | [🇷🇺 Русский](README.ru.md)**

`v4.4.1` · **Лицензия MIT** · **Нативные PreToolUse + Stop хуки и 0 строк внешних CLI-обёрток** · **Стартовый бюджет `~7.5K` токенов Ур. 1 (`~37.4%` лимита `20K`)** · **Редакции EN + RU**

---

`gemini-mpm` (`agy-mpm-kit`) упаковывает проверенные продакшеном практики мультиагентной разработки, исследования рынка, финансового моделирования, Go-To-Market и удержания клиентов в **100% нативные примитивы Google Antigravity** — без внешних CLI-обёрток и фоновых демонов. Установите ядро один раз глобально как локальный плагин, разворачивайте тонкие проектные адаптеры за ~90 секунд и сохраняйте архитектурную чистоту, дисциплину верификации и предсказуемый бюджет моделей во всех репозиториях при **`~7.5K` стартовых токенов** (`~37.4%` бюджета `20K`; `rules/30` даёт `0` токенов тела правила на старте за счёт `model_decision`):

> **Ключевые прорывы мажорного релиза `v4.0.0`:**
> - **Замкнутая ответственность исполнения (`Closed-Loop Visible Self-Check`)**: блок `Visible Self-Check` больше не заканчивается пассивным футером — на аналитических/бизнес-отчётах **и после завершения ЛЮБОГО мультиагентного флоу** (`teamwork`, `/swarm`, Mode 3) открытые пункты `ACTION_REQUIRED` / `BLOCKED` запускают инлайн-разбор (**Контур A** с соблюдением `T0` и `Zero-Fix-On-Audit`) или параллельный веер **ВСЕМ** участвующим оркестраторам (**Контур B** с отложенной уборкой оркестраторов), с глобальным предохранителем `3/3` (`self-check-state.json` -> `ask_question`) и детерминированной страховкой `Stop`-хуком.
> - **Безотходные дельта-перепроверки (`DELTA_CHECK` / `SKIP` / `FULL_RESET`)**: после правок ревьюеры больше не перечитывают вслепую весь дифф — неизменённые домены получают `SKIP`, повторные раунды используют `DELTA_CHECK` (`prev_findings` + `rework_diff`), а `FULL_RESET` включается только при архитектурном переписе, смене контракта или повторных сбоях на `S1`.
> - **Честные диапазонные ETA без таймер-спама**: событийные строки `ETA ~X–Y min | elapsed Xm | phase P/T | N active` выводятся строго на старте Wave 1, реальных переходах фаз, доработках и статус-запросах — расширяя верхнюю границу или прямо сообщая `ETA: stalled / paused` без 5-минутного спама в чате (сочетается с опциональной локальной боковой панелью `agy-mpm-landscape` с 0 токенов).
> - **AST-усиленные гарды с нулём ложных срабатываний (`232+` тестов)**: AST-анализатор инлайн-Python (`python_inline_guard.py`), рекурсивный разбор шелла/heredoc/подстановок (`shell_scan_ops.py`, `shell_subst_guard.py`, `trap EXIT`, литеральные scratch-переменные) и очищенный от шума `mpm-live-watch.py` (`watch_transcript_io.py`, `--max-errors 3`).

- **Хуки и гарды безопасности (`hooks.json` + `scripts/`)**: `PreToolUse` Deletion Shield и гард `shell_heredoc_write` (`destructive-cmd-guard.py` + AST-анализатор инлайн-Python `python_inline_guard.py`, рекурсивные `shell_scan_ops.py`/`shell_subst_guard.py`, безопасная внутрикомандная очистка `mktemp -d` и усиление `${TMPDIR:-/tmp}` / литеральных подкаталогов `/tmp`), детерминированный `Stop`-хук (`swarm-stop-guard.py` + `stop_guard_checks.py` для зависаний `/swarm`, закрытия `Visible Self-Check` и `dangling_question`), переносимый авто-пиннинг Python (`mpm-py`), zero-dependency Git-безопасность (`mpm-git-guard.py`), детерминированный бизнес- и фин-калькулятор (`business_calc.py`) и очищенный от шума вотчдог `mpm-live-watch.py` (`--checkpoint`, `--after-epoch`, коды `10..20` вкл. скользящий `12: ERROR_LOOP`, гибридный `19: NO_WRITE_TILT`, `20: WRITE_REWRITE_LOOP` + `JUSTIFICATION_CHECK`).
- **Адаптивные правила и оркестрация (`rules/00..04`, `20..28`, `30`)**: сжатые по методу Caveman базовые правила с замкнутым `Visible Self-Check` (`3/3` и веер Контур A/B), режимом повторного ревью (`DELTA_CHECK` / `SKIP` / `FULL_RESET`), событийными диапазонными `ETA` (без 5-мин спама + опциональная локальная боковая панель `agy-mpm-landscape`), `Organic Ideation Gate` и `Pre-Push Changelog Gate`, 3 режимами оркестрации (`T0` inline, точный пиннинг моделей+effort в `teamwork`/`/swarm`, резервный `invoke_subagent`), отводом детерминированных правок 1–3 файлов мимо `teamwork`, tool-first эхо `open_board` + `swarm_pane` + ротация `>150K` в `/swarm`, единая матрица чувствительных доменов `S1`/`S2` (`frontier High`), условная фаза `Post-APPROVE Public Surface Sync` (`Zero-Waste Skip Gate`), предохранитель `T0 Circuit-Breaker`, `Promote-on-Review`, `Zero-Fix-On-Audit`, проактивная уборка субагентов и вложенные ссылки `conversation://`, ограниченный параллелизм `<=60%` CPU/RAM, `Read-Once`, `Knowledge-First Boot`, матрица сравнения и журнал гипотез `Hypothesis Ledger` (`03`), пре-чек зависимостей/lockfile и матрица негативных API-контрактов (`02`/`20`), шлюз визуального и дизайн-критики (`28`), `9` языковых `glob`-пакетов (`20..28`) с `0` токенов в простое и `rules/30-domain-business-rigor.md` (`model_decision`, `0` токенов тела на старте: теги `[VERIFIED]`/`[ESTIMATED]`/`[ASSUMED]`, `business_calc.py`, защита ПДн/SLA/`NON-BINDING PROPOSAL` и шлюз `business-critic`).
- **Скиллы по требованию (`skills/`, `12` скиллов)**: `/kit-brainstorm` (авто-триггер или ручной запуск, 4-фазное проектирование: `Elephant` -> `Goldfish` -> шлюз владельца -> `3-Gate Nygard ADR`/`generative_ui`/`HSDF`), `/kit-research` (авто-триггер или ручной запуск: 5-фазное исследование рынка, конкурентов, цен и VoC + шлюз `business-critic` + опциональные нулевые мосты Tavily/Firecrawl/Semrush/Notion), `/kit-strategy` (авто-триггер или ручной запуск: Lean/BMC Canvas, JTBD, GTM, OKR/North Star/AARRR, Pre-Mortem и 3-сценарное `S1` финмоделирование Bear/Base/Bull через `business_calc.py` + опциональные мосты Stripe/Sheets/Looker/Databricks), `/kit-gtm` (авто-триггер или ручной запуск: 4 фазы ICP/Anti-ICP, каналы `ICE`/`RICE`, воронка `MEDDPICC`/`BANT`, GM-окупаемость CAC и 4-недельный запуск + шлюз `business-critic` + опциональные мосты Zoho CRM/Bigin/HubSpot/Canva/Docs/Sheets), `/kit-clients` (авто-триггер или ручной запуск: онбординг 30/60/90 с `TTFV`, `Account Health Score` `Green`/`Yellow`/`Red` и `Save-Play`, QBR, `Scope-Guard` / Change Order, `business_calc.py` `NDR` и защита `.agents/rules/11-*` / `business-critic` + опциональные мосты Zoho CRM/Bigin/Atlassian/Any.do/Docs/Sheets), `/kit-bootstrap` (`--lite`, `--full`, `--migrate`, `--deep-kb` с авто-детектом `workspace_profile: code | hybrid | business-repo` и `external_surfaces:`, адаптивным шлюзом владельца `Phase 2.5`, 2-раундовой верификацией БЗ и пост-`APPROVE` `BRIEF.md` / `DEEP-DIVE.md`), `/kit-architecture` (рефакторинг God-файлов и глубокие гайды по 12 стекам), `/kit-orchestration` (Треки 4–7: Деплой, Миграции/Бэкфиллы, Глубокая форензика, Бизнес-кампании + `/swarm` vs `teamwork`), `/kit-roles` (`15` переносимых контрактов `role_preset:` вкл. `qa-user-tester`, `public-surface-sync`, `market-researcher`, `finance-modeler`, `business-critic`, `gtm-growth-strategist`, `client-success-lead` + рецепты `define_subagent`), `/kit-handoff` (очищенный `LATEST.md`), `/kit-bugreport` (упаковка обезличенных баг-репортов о самом `gemini-mpm` с 2-шаговым предпросмотром, безопасной шифрованной анонимной отправкой и фоллбэком GitHub Issue) и `/kit-wiki-sync` (фоновая 3-агентная синхронизация вики с `Wiki Analyst` на `pro` + алиас `--init` для глубокого онбординга БЗ).
- **Контекстно-изолированные read-only критики (`agents/`, `4` агента)**: четыре субагента с маской инструментов (`code-critic.md`, `incident-verifier.md`, `security-auditor.md`, `business-critic.md`), ограниченные инструментами чтения/проверки с нулевыми правами записи в репозиторий, фильтром уверенности `>=80%` и непредвзятым аудитом диффов, фактов и математики.

Поставляется с **нативными редакциями `EN` (корень) и `RU` (`./ru/`)**, переключаемыми одним симлинком (`./install.sh --lang en|ru`) без задвоения правил, с управлением в 1 клик через `/plugin`.

### Как это работает вживую

![PreToolUse Deletion Shield & Doctor Live Output](assets/demo-pretooluse-guard.gif)

*Детерминированный stdlib-гард `PreToolUse` блокирует `git clean`, `git push --force` и `shell_heredoc_write` до выполнения, а `--doctor` и набор тестов подтверждают живые проверки (`232+` Python-тестов в `tests/`, плюс тесты канала обратной связи и `scanner.test.mjs`).*

![AGY MPM Kit v3.2.0 Pipeline](assets/demo-orchestration-cycle.png)

*Полный мультиагентный цикл: органический `/kit-brainstorm` + `--deep-kb` → ограниченная `Wave 1` (`<=60%` CPU/RAM) → изолированный `code-critic` → `Post-APPROVE` Public Surface Sync и `Pre-Push Changelog Gate`.*

### Быстрый старт за 30 секунд

**Установка в 1 команду из GitHub через CLI (без `git clone`):**

```bash
agy plugin install https://github.com/asabadyr/gemini-mpm
```

> `agy plugin install` чисто устанавливает **английскую (`EN`) редакцию** без ручного `git clone` (идеально для `agy` CLI и быстрого старта).

**Полный установщик (переключение `EN`/`RU` и пиннинг Python для GUI Dock):**

```bash
git clone https://github.com/asabadyr/gemini-mpm.git ~/Projects/gemini-mpm
cd ~/Projects/gemini-mpm

# Установите глобальный плагин Antigravity (английская или русская редакция)
# Автоматически подключает ОБА плагина: agy-mpm-core и встроенный UI-сайдкар companions/landscape (--no-landscape отключает)
./install.sh --lang en      # По умолчанию: английское ядро (на ~35-40% меньше токенов) + agy-mpm-landscape
# ./install.sh --lang ru    # Альтернатива: полностью русское ядро + agy-mpm-landscape
# ./install.sh --lang en --no-landscape  # Только правила/хуки ядра (без UI-сайдкар панели)
```

> `./install.sh --lang en|ru` устанавливает **сразу оба** плагина — `agy-mpm-core` и встроенный [`companions/landscape/`](companions/landscape/) (ноль внешних npm-зависимостей; флаг `--no-landscape` отключает установку сайдкара), а также даёт переключение `EN`/`RU` и пиннинг Python (`~/.gemini/config/agy-mpm-core.env`) для запусков из GUI Dock без `$PATH`. При первом включении UI-плагина `agy-mpm-landscape` перезапустите Antigravity App **один раз**.

Затем откройте любой репозиторий в **Google Antigravity** (IDE, App или `agy` CLI) и выполните:

```text
/kit-bootstrap --migrate    # Миграция без потерь из GEMINI.md / CLAUDE.md / .cursorrules
/kit-bootstrap --full       # Проектный адаптер для продакшен-сервисов, монорепо и K8s/облака
/kit-bootstrap --deep-kb    # Глубокий онбординг БЗ (или /kit-wiki-sync --init): шлюз владельца, 2 раунда и BRIEF/DEEP-DIVE
/kit-bootstrap --lite       # Лёгкий адаптер для библиотек, CLI и небольших утилит
/kit-brainstorm             # 4-фазное проектирование (Elephant -> Goldfish -> Шлюз -> ADR/HSDF)
/kit-research               # 5-фазное исследование рынка, конкурентов, цен и VoC (business-critic)
/kit-strategy               # Бизнес-планирование (Lean/JTBD/OKR/AARRR/Pre-Mortem) и 3-сценарная финмодель
/kit-gtm                    # Выход на рынок: ICP, каналы ICE/RICE, воронка MEDDPICC/BANT и план запуска
/kit-clients                # Клиентский успех: онбординг 30/60/90 TTFV, Health Score, Save-Play, QBR, Scope-Guard
/kit-architecture audit     # Поиск God-файлов (>400/600 LOC), копипаста и нарушений SOLID/OOP
/kit-wiki-sync              # Фоновая синхронизация иерархической вики и доков (3 агента)
/kit-orchestration          # Плейбуки Треков 4-7 (Деплой, Миграции БД, Форензика, Бизнес-кампании)
/kit-roles                  # 15 переносимых пресетов ролей (role_preset:) и рецепты масок тулов
```

#### Как начать в существующем проекте — выбор команды и что происходит на Шаге 1

| Состояние существующего проекта | Рекомендуемая команда |
|---|---|
| **Крупный проект БЕЗ документации и памяти ИИ** | `/kit-bootstrap --deep-kb` *(или `/kit-bootstrap --full --deep-kb`)* |
| **Проект, где УЖЕ есть правила** (`CLAUDE.md`, `.cursorrules`, `GEMINI.md` и др.) | `/kit-bootstrap --migrate` *(или `--migrate --deep-kb` для сборки проверенной БЗ)* |
| **Небольшая библиотека / CLI-утилита** (`<5` модулей) | `/kit-bootstrap --lite` |
| **Адаптер уже настроен, но нужна глубокая БЗ с нуля** | `/kit-wiki-sync --init` |

**Что происходит на самом первом шаге (до изменения любых файлов в проекте):**
1. **Read-only сканирование (`0` записей в репозиторий)**: проверяет топологию `.git` vs мультирепо-зонтики `*/*/.git`, манифесты стека, `external_surfaces:`, `git log` и существующие файлы инструкций без изменения ни одного байта в репо.
2. **Автоматическая защита существующих правил**: копирует все найденные правила в `scratch/rule-migration-backup/` и **автоматически переключает `--lite`/`--full` в `--migrate`**, чтобы старые правила никогда не затирались и не дублировались.
3. **Одно подтверждение до записи (`ask_question`)**: показывает сводку сканирования/триажа и запрашивает **одно подтверждение** перед записью `GEMINI.md` / `.agents/` — а в режимах `--deep-kb` / `--init` после каркаса запускает `Index Surveyor` -> параллельных `Code Researchers` -> **адаптивный шлюз владельца (`Phase 2.5`, тихий пропуск при уверенности `>=90%`)** -> `KB Editor` -> **Двухраундовую проверку (Раунд 1 Fact Critic против живого кода + Раунд 2 слепой Cold-Start Reader против Assessor)** -> **пост-`APPROVE` `BRIEF.md` и `DEEP-DIVE.md`**.

**Хотите увидеть полный разбор? Перейдите в [§1.1 Глубокий онбординг проекта и верифицированная база знаний](#11-глубокий-онбординг-проекта-и-верифицированная-база-знаний-kit-bootstrap---deep-kb--kit-wiki-sync---init) ниже — там есть визуальный пайплайн, пример шлюза владельца, перехваты двухраундовой проверки и превью `BRIEF.md` / `DEEP-DIVE.md`.**

---

## Содержание

1. [Онбординг проекта и повседневные рабочие процессы](#1-онбординг-проекта-и-повседневные-рабочие-процессы)
   - [1.1 Глубокий онбординг проекта и верифицированная база знаний (`/kit-bootstrap --deep-kb` / `/kit-wiki-sync --init`)](#11-глубокий-онбординг-проекта-и-верифицированная-база-знаний-kit-bootstrap---deep-kb--kit-wiki-sync---init)
   - [1.2 Стандартный онбординг и миграция без потерь (`--lite`, `--full`, `--migrate`)](#12-стандартный-онбординг-и-миграция-без-потерь---lite---full---migrate)
   - [1.3 Пауза, возобновление сессий и накопление опыта (`/kit-handoff` и `/learn`)](#13-пауза-возобновление-сессий-и-накопление-опыта-kit-handoff-и-learn)
   - [1.4 Чистая архитектура, безопасный рефакторинг God-файлов и практики 12 языков (`/kit-architecture`)](#14-чистая-архитектура-безопасный-рефакторинг-god-файлов-и-практики-12-языков-kit-architecture)
   - [1.5 Синергия со встроенными слэш-командами Antigravity](#15-синергия-со-встроенными-слэш-командами-antigravity)
   - [1.6 Обновление и миграция существующих установок (`v1.x` / `v2.0–v3.1` -> `v3.2.0`)](#16-обновление-и-миграция-существующих-установок-версии-до-v20-v1x--v20v31---v320)
2. [Мотивация: почему монолитные файлы инструкций ломаются при масштабировании](#2-мотивация-почему-монолитные-файлы-инструкций-ломаются-при-масштабировании)
3. [Истоки и вдохновение (`bobmatnyc/claude-mpm`) — почему нужно `0` строк обёрток](#3-истоки-и-вдохновение-bobmatnycclaude-mpm--почему-нужно-0-строк-обёрток)
4. [Тридцать три ключевые инновации `agy-mpm-kit`](#4-тридцать-три-ключевые-инновации-agy-mpm-kit)
5. [Диаграмма архитектуры и бюджет токенов](#5-диаграмма-архитектуры-и-бюджет-токенов)
6. [Нативная двуязычность (`EN` в корне vs `RU` в `./ru/`)](#6-нативная-двуязычность-en-в-корне-vs-ru-в-ru)
7. [Четыре топологии установки и мультипроектной работы (гид по `realpath`)](#7-четыре-топологии-установки-и-мультипроектной-работы-гид-по-realpath)
   - [Python-окружение, менеджеры пакетов и виртуальные среды (`v2.3.0`)](#python-окружение-менеджеры-пакетов-и-виртуальные-среды-v230)
8. [Полная карта репозитория (`/` EN и `/ru` RU)](#8-полная-карта-репозитория--en-и-ru-ru)
9. [Кастомизация и расширение набора](#9-кастомизация-и-расширение-набора)
10. [История изменений (Changelog)](#10-история-изменений-changelog)
11. [Благодарности, атрибуция и лицензия MIT](#11-благодарности-атрибуция-и-лицензия-mit)

---

## 1. Онбординг проекта и повседневные рабочие процессы

### 1.1 Глубокий онбординг проекта и верифицированная база знаний (`/kit-bootstrap --deep-kb` / `/kit-wiki-sync --init`)

Когда вы открываете крупную существующую кодовую базу **с нулевой документацией и памятью ИИ**, однопроходные обзоры обычно путают живые и мёртвые модули, додумывают конфиги и упускают неявные межсервисные контракты. Запустите **`/kit-bootstrap --deep-kb`** в новом для кита репо (или **`/kit-wiki-sync --init`**, если `GEMINI.md` уже настроен), чтобы выполнить полный пайплайн из [`ru/skills/kit-bootstrap/references/deep-kb-onboarding.md`](ru/skills/kit-bootstrap/references/deep-kb-onboarding.md):

```mermaid
flowchart TD
    S1["Шаг 1: Read-Only сканирование и 1 подтверждение каркаса"] --> P1["Фаза 1: Index Surveyor (kb_map.json, 3-8 срезов)"]
    P1 --> P2["Фаза 2: Параллельные Researchers (UNRESOLVED_AMBIGUITIES)"]
    P2 --> P25["Фаза 2.5: Адаптивный шлюз владельца"]
    P25 -->|">=90% уверенности: тихий пропуск"| P3["Фаза 3: KB Editor (.agents/knowledge/*)"]
    P25 -->|"<90% уверенности: 1 пакетный запрос"| P3
    P3 --> R1["Фаза 4 Раунд 1: Fact Critic против живого кода"]
    R1 -->|"BLOCK"| P3
    R1 -->|"APPROVE"| R2["Фаза 4 Раунд 2: Слепой Cold-Start Reader + Assessor"]
    R2 -->|"BLOCK (UNDERSTANDING_GAP)"| P3
    R2 -->|"APPROVE"| P5["Фаза 5: Пост-APPROVE BRIEF.md и DEEP-DIVE.md"]
```

#### Пример 1 — Шаг 1 и адаптивный шлюз подтверждения с владельцем (`Фаза 2.5`)

До изменения любых файлов проекта Шаг 1 выполняет **read-only разведку** (`0` записей) и просит **одно подтверждение** на создание базового адаптера. Далее `Index Surveyor` нарезает проект (`kb_map.json`), а параллельные `Code Researchers` сканируют срезы без вопросов пользователю в процессе работы и складывают неясности в `UNRESOLVED_AMBIGUITIES`:
- **Высокая уверенность (`>= 90%`)**: **тихий пропуск (`0` вопросов пользователю)** — сразу передаёт данные в `KB Editor`.
- **Есть пробелы (`< 90%`)**: выводит **один компактный пакетный чекпоинт** (`2–5` пунктов) по бизнес- и эксплуатационному контексту, который нельзя доказать статическим кодом, маркируя ответы тегом `[Verified by Owner YYYY-MM-DD]`:

```text
[Шаг 1 — Read-Only сканирование (0 записей в репозиторий)]
Найдено: Git-корень | Монорепо Node/TS + Python (api/, workers/, billing_v1/, billing_v2/)
Старые правила ИИ: отсутствуют | external_surfaces: api: api/openapi.yaml | user_docs: docs/
-> 1 подтверждение (ask_question): «Развернуть --full адаптер и запустить Deep KB Onboarding?» -> Да

[Фаза 2.5 — Адаптивный шлюз владельца (3 неясности из срезов Волны 1)]
1. [DEAD_VS_LIVE] billing_v1/ vs billing_v2/: docker-compose.yml поднимает только billing_v2/,
   но в billing_v1/ остались юнит-тесты. billing_v1/ — мёртвый легаси-архив?
2. [EXTERNAL_CONTRACT] Внешний платёжный вебхук (POST /webhooks/billing): HMAC и ключ идемпотентности
   проверены в коде, но окно ретраев задано на стороне партнёра. Какой TTL ретраев?
3. [OWNERSHIP_BOUNDARY] packages/shared-events/: используется и в api/, и в workers/.
   Нужна ли обратная совместимость схем на 2 релиза вперёд?

Ответ владельца: «1) billing_v1 мёртв, только чтение; 2) Партнёр ретраит 72ч; 3) Да, совместимость 2 релиза.»
-> Сохранено в owner_confirmations.md и помечено [Verified by Owner 2026-12-14] в .agents/knowledge/
```

#### Пример 2 — Обязательная двухраундовая проверка (`Фаза 4`) ловит реальные дефекты

Все правки выполняются строго по правилу `Zero-Fix-On-Audit` (редактирует `KB Editor`, проверяет изолированный `code-critic`):

```text
[Раунд 1 — Fact Critic (pro High) против живого кода]
- Проверяет .agents/knowledge/services/workers.md по файлу workers/scheduler.py
- НАХОДИТ РАСХОЖДЕНИЕ: В доке написано «health-чек на :8080; опрос очереди раз в 30с»,
  но в живом workers/scheduler.py:L42-58 порт PORT=9090 и интервал POLL_INTERVAL_SEC=15.
- Вердикт: BLOCK (FACT_MISMATCH) -> KB Editor правит workers.md -> Повторная проверка: APPROVE.

[Раунд 2 — Слепой Cold-Start Reader (flash Med) + Comprehension Assessor (pro High)]
- Правило слепоты: Reader видит ТОЛЬКО GEMINI.md, .agents/rules/10-* и .agents/knowledge/**
  (строго запрещено читать исходный код, тесты, Dockerfile, git log или scratch/).
- Reader отвечает на 5 сквозных вопросов -> фиксирует COMPREHENSION_GAPS на вопросе #2:
  «В architecture/data-and-invariants.md указана таблица idempotency_keys, но не сказано,
   приведёт ли фейловер БД посреди вебхука к двойному списанию или сработает атомарный гард.»
- Assessor сверяет с workers/webhook_handler.py -> подтверждает пропуск «INSERT ... ON CONFLICT
  DO NOTHING + 24h TTL» -> Вердикт: BLOCK (UNDERSTANDING_GAP).
- Заражённый Reader уничтожен -> KB Editor дополняет поток -> Дельта-аудит Раунда 1 ->
  Новый чистый Cold-Start Reader проходит все 5 вопросов без пробелов -> Вердикт: APPROVE.
```

#### Пример 3 — Что вы получаете на выходе (`BRIEF.md` и `DEEP-DIVE.md`)

Строго **после того, как ОБА раунда (1 и 2) выдали `APPROVE`**, `KB Editor` синтезирует два документа для человека (`<24,000 B` каждый, `0` секретов, зарегистрированы в `00-INDEX.md`). Финальный отчёт начинается со ссылок на `BRIEF.md`, `DEEP-DIVE.md` и `00-INDEX.md`, а не со списка из десятка сырых файлов БЗ:

```markdown
# .agents/knowledge/BRIEF.md (Превью)
> **Generated from verified KB:** 2026-12-14

- **Назначение**: B2B SaaS пайплайн подписочного биллинга и приёма платёжных вебхуков.
- **Подсистемы**:
  | Модуль | Статус | Роль |
  |---|---|---|
  | `api/` | Live | Публичный REST API (`api/openapi.yaml`), приём HMAC-вебхуков |
  | `workers/` | Live | Асинхронные Python-воркеры (`:9090`), проводки в леджер |
  | `billing_v2/` | Live | Активный движок биллинга (`docker-compose.yml`) |
  | `billing_v1/` | Legacy `[Verified by Owner 2026-12-14]` | Выведенный архив (только чтение) |
- **Главные Red Lines**: Нельзя обходить `ON CONFLICT` в `idempotency_keys`; схемы `shared-events`
  обратно совместимы на 2 релиза `[Verified by Owner 2026-12-14]`.
- **Канонические команды**: `pnpm lint && pnpm test` (`api/`), `pytest -n 4` (`workers/`).
```

```markdown
# .agents/knowledge/DEEP-DIVE.md (Превью)
> **Generated from verified KB:** 2026-12-14

- **Сервисы и точки входа**: `api/src/server.ts` (`:3000`), `workers/scheduler.py` (`:9090`, опрос `15s`).
- **Слой данных и состояния**: PostgreSQL (`invoices` UUIDv7 PK, точный `Decimal` в центах; `idempotency_keys` TTL 24ч) + поток Redis `billing:events`.
- **Внешние интеграции**: Вебхук платёжного партнёра (окно ретраев `72ч` `[Verified by Owner 2026-12-14]`), проверка подписи HMAC-SHA256.
- **Сквозной поток**: `POST /webhooks/billing` -> проверка HMAC -> Redis enqueue -> `workers/` `INSERT ... ON CONFLICT DO NOTHING` -> проводка `billing_v2/`.
- **Эксплуатация**: Грейсфул-дрейн воркеров `30s` до `SIGTERM`; `billing_v1/` держится выключенным.
```

### 1.2 Стандартный онбординг и миграция без потерь (`--lite`, `--full`, `--migrate`)

- **Как начать в существующем проекте**:
  1. *Крупный существующий проект БЕЗ доков и памяти ИИ*: запустите **`/kit-bootstrap --deep-kb`** (см. [§1.1](#11-глубокий-онбординг-проекта-и-верифицированная-база-знаний-kit-bootstrap---deep-kb--kit-wiki-sync---init) выше).
  2. *Существующий проект, где УЖЕ есть правила (`CLAUDE.md`, `.cursorrules`, `GEMINI.md` и др.)*: запустите **`/kit-bootstrap --migrate`** (или `--migrate --deep-kb`, чтобы заодно собрать верифицированную БЗ).
  3. *Небольшая существующая библиотека / CLI (`<5` модулей)*: запустите **`/kit-bootstrap --lite`**.
  4. *Адаптер уже настроен, но нужна глубокая БЗ с нуля*: запустите **`/kit-wiki-sync --init`**.
- **Базовые режимы инициализации**:
  - **`/kit-bootstrap --lite`** *(~90 сек — библиотеки, CLI-утилиты, `<5` модулей)*: создаёт лаконичный `GEMINI.md` без YAML-фронтматтера (`~1.8 KB`), предзаполненный `.agents/knowledge/memories.md` и добавляет `.agents/handoffs/` и `.agents/teamwork/` в `.gitignore`.
  - **`/kit-bootstrap --full`** *(~90 сек — продакшен-сервисы, монорепо, зонтичные мультирепо, K8s/облако)*: дополнительно создаёт `.agents/rules/10-project-operations.md` (`model_decision` — убирает CI/CD, деплой в K8s, карты неймспейсов и скрипты секретов из обычных кодовых ходов), опциональный `.agents/rules/11-project-confidentiality.md` (`always_on`) и каркас базы знаний `.agents/knowledge/{00-INDEX.md, active-tasks.md, postmortems.md}`.
- **Бесшовная миграция существующих репозиториев (`/kit-bootstrap --migrate`)** переносит исторические и кросс-агентные правила в тонкий адаптер Уровня 2 за 5 верифицируемых шагов *(включается автоматически, если `--lite`/`--full` находит старые правила)*:
  1. **Исчерпывающий поиск правил**: сканирует `GEMINI.md`, `AGENTS.md` (в корне и подпапках), `.agents/rules/*.md`, устаревшие `.agents/workflows/*.md`, `CLAUDE.md`, `.claude/**`, `.cursorrules`, `.cursor/rules/**`, `.windsurfrules`, `CODEX.md`, `.remember/**` и секции для AI-агентов в `CONTRIBUTING.md`.
  2. **Шлюз бэкапа без потерь (Lossless Backup Gate)**: до изменения любого файла в проекте копирует все найденные оригиналы с сохранением относительных путей в `<appDataDir>/brain/<conversation-id>/scratch/rule-migration-backup/`.
  3. **Матрица 4 корзин (4-Bucket Triage Matrix)**:
     - *Корзина 1 (Дубликаты Универсального Ядра)* -> **Отбрасываются** (уже покрыты правилами `00..04` и `20..28`, мгновенно освобождая бюджет промпта).
     - *Корзина 2 (Поведенческие конфликты)* -> **Выносятся в `ask_question`** (например, небезопасные авто-коммиты или пропуск тестов).
     - *Корзина 3 (Идентичность и Red Lines)* -> **Сжимаются** в чистый plain-Markdown `GEMINI.md` (или общий `AGENTS.md` для мульти-инструментальных команд с Claude Code + Cursor + Antigravity) с сохранением/настройкой матрицы профилей `Роль -> Точная модель + Effort` (для `teamwork`/`swarm`) и блока `knowledge_refs`.
     - *Корзина 4 (Ops, подпроекты, знания и воркфлоу)* -> **Раскладываются** по `10-project-operations.md` (`model_decision`), `11-project-confidentiality.md` (`always_on`), опциональным `12-<subproject>.md` (`trigger: glob`, `globs: "**/<subdir>/**"`), базе `.agents/knowledge/*`, а устаревшие `.agents/workflows/*.md` конвертируются в `.agents/skills/<name>/SKILL.md`.
  4. **Единое подтверждение через `ask_question`**: согласовывает план триажа, режим коллаборации (Режим A / B / C / мульти-инструментальный `AGENTS.md`) и необходимость `11-project-confidentiality.md`.
  5. **Обязательный аудит без потерь через `code-critic`**: запускает субагента `code-critic` (`Model="pro"`, `Effort: High`), который сверяет сгенерированный адаптер с бэкапом в `scratch/rule-migration-backup/` и блокирует завершение, если был потерян **хотя бы один проектный инвариант, каноническая команда, регулярное выражение, маппинг неймспейсов или ссылка**.

### 1.3 Пауза, возобновление сессий и накопление опыта (`/kit-handoff` и `/learn`)

- **`/kit-handoff pause`**: проверяет список фоновых задач и субагентов без их прерывания, редактирует секреты (`sk-`, `ghp_`, `AKIA`, `npm_`, `xox`, `AIza`, PEM, Bearer-токены), гарантирует наличие `.agents/handoffs/` и `.agents/teamwork/` в `.gitignore` и записывает `.agents/handoffs/LATEST.md` (`<=10K` токенов). При продолжении длинной беседы рекомендует `/compact`.
- **`/kit-handoff resume`**: читает `LATEST.md` + `memories.md` и **сверяет их с живым `git status -s` и `git log --oneline -10`** (в корневом `.git` или по дочерним подрепозиториям `*/*/.git`). При любом расхождении побеждает реальное состояние Git.
- **`/kit-handoff postmortem`**: анализирует ошибки сессии, `BLOCK`-вердикты `code-critic` и срабатывания 3-Strike по логам диалога, записывает однострочные выводы в `FIFO`-секции `memories.md` (+ подробные разборы в `postmortems.md`) и рекомендует нативную команду **`/learn`**, когда урок заслуживает превращения в глобальное правило или скилл.

### 1.4 Чистая архитектура, безопасный рефакторинг God-файлов и практики 12 языков (`/kit-architecture`)

- **`/kit-architecture audit [путь]`**: количественно сканирует файлы `>400/600` LOC, классы `>300` LOC, функции `>50` LOC, вложенность `>3`, дублирующиеся блоки `>80%`, прямое создание клиентов БД/HTTP внутри бизнес-логики и повторяющиеся цепочки `if/else`/`switch`, отделяя **Основной продакшен-код** от прототипов в `scratch/`.
- **`/kit-architecture refactor <цель>`**: декомпозирует монолитные God-файлы на `600–5,000+` LOC безопасными, сохраняющими поведение шагами по **`<=200` LOC** с прогоном тестов до и после каждого шага, удалением устаревшего кода по принципу **Одна реализация на фичу** и отчётом `Added / Removed / Net LOC`.
- **`/kit-architecture patterns [задача]` и `/kit-architecture lang <стек>`**: подгружает по запросу справочники (`design-patterns-and-solid.md`, `language-best-practices.md`, `stack-deep-dives.md`) по выбору паттернов проектирования от реальной проблемы (SOLID, Composition over Inheritance, DI), базовым инженерным привычкам (`git log`, Search-Before-Implement, Fail-Fast) и глубоким таблицам Python/Rust/TS/React/Next/Go для **12 языковых экосистем** (`+ PHP, Ruby, Elixir/OTP, Swift/Dart, C/C++`).

### 1.5 Синергия со встроенными слэш-командами Antigravity

| Сценарий | Рекомендуемая команда |
|---|---|
| Согласование сложной архитектуры или неясных требований до написания кода (`>500` LOC) | `/kit-brainstorm`, `/plan` или `/grill-me` |
| Глубокий многосторонний анализ и строгая верификация нетривиальных задач | `/boost` |
| Координированная автономная работа команды агентов над крупным проектом | `/teamwork` или `/goal` |
| Инъекция калиброванных стартовых контрактов ролей для `/swarm`, `teamwork` и `invoke_subagent` | `/kit-roles` |
| Сжатие контекста длинной сессии (отлично работает в паре с `/kit-handoff pause`) | `/compact` |
| Закрепление важного исправления в виде переиспользуемого скилла или правила | `/learn` |

### 1.6 Обновление и миграция существующих установок (версии до v2.0 v1.x / v2.0–v3.1 -> v3.2.0)

#### Пошаговый маршрут миграции для пользователей версий до `v2.0` (`v1.x`)
В версиях до `v2.0` (`v1.x`) отсутствовал слой Python, плагин мог быть скопирован в каталог конфигурации вручную без симлинка, а хуки жизненного цикла `hooks.json` ещё не поддерживались. Следуйте проверенному 4-шаговому маршруту для безопасного перехода на `v3.2.0`:

1. **Получите актуальный релиз**:
   ```bash
   cd ~/Projects/gemini-mpm
   git pull --ff-only
   ```
2. **Запустите автоматическую миграцию**:
   ```bash
   ./install.sh --migrate --lang ru
   ```
   Флаг `--migrate` выполняет следующие действия:
   - Обнаруживает, если `~/.gemini/config/plugins/agy-mpm-core` является устаревшей реальной директорией (а не симлинком), и создаёт резервную копию с таймстампом (`.bak.<timestamp>`).
   - Создаёт чистый симлинк на выбранную редакцию репозитория (`ru/`).
   - Находит и пинит проверенный интерпретатор `Python >= 3.8` в файл `~/.gemini/config/agy-mpm-core.env` (либо создаёт изолированный `.venv` через `uv`, `virtualenv` или `venv`).
   - Прогоняет тестовый smoke-запуск `destructive-cmd-guard.py` **ДО** регистрации хуков в Antigravity, гарантируя отсутствие сбоев.
3. **Проверьте корректность окружения**:
   ```bash
   ./install.sh --doctor
   ```
4. **Просканируйте и обновите проектные адаптеры**:
   ```bash
   ./install.sh --check-projects ~/Projects/*
   ```
   Для каждого проекта, где утилита обнаружит устаревший адаптер или отсутствие записей в `.gitignore`, откройте репозиторий в Antigravity и выполните:
   ```text
   /kit-bootstrap --migrate
   ```

#### Справочная матрица обновления

| Уровень | Обновляется само после `git pull`? | Что нужно сделать пользователю / в проекте |
|---|---|---|
| **Глобальный плагин (`00..04`, `20..28`, `30`, `hooks.json`, `scripts/`, `agents/`, `/kit-*`)** | **Да** *(если подключён симлинком через `./install.sh`)* | Выполните `git pull --ff-only` в клоне `gemini-mpm` (или `./install.sh --force`, если копировали папку без симлинка; проверить: `./install.sh --status`, подтвердив `Hook Guard: ACTIVE` и запиненный Python). Для Режима D обновите скопированные плейбуки `90..92`. |
| **Хуки жизненного цикла `PreToolUse` и `Stop` (`hooks.json` -> `scripts/mpm-py`)** | **Сразу же** | **Активны сразу** через `./scripts/mpm-py` без изменения файлов репозитория и без конфликтов с проектными виртуальными окружениями (`Python >= 3.8` stdlib):<br>• `PreToolUse` (`destructive-cmd-guard.py`): автоматически перехватывает `run_command` во всех сессиях и дочерних субагентах; включает фиксы `v2.3.1` против ложных `parse_failure` (`#`, `\`, `<<EOF`, bash-массивы, безопасные glob `/tmp/prefix_*`), патчи `v2.11.1` для `${TMPDIR:-/tmp}` и паритета кавычек heredoc, а также `v2.12.1` (сохранение инлайн `VAR="$VAR"` + отслеживание литеральных подкаталогов `/tmp`).<br>• `Stop` (`swarm-stop-guard.py`, `v2.12.0`): страхует выходы `NO_TOOL_CALL` координатора `/swarm` от пропущенных вызовов `swarm(add)`/`swarm_wait` (`0` токенов на чистых ходах; fail-open на Q&A/итогах/воркерах). |
| **Уже настроенные проекты (`GEMINI.md`, `.gitignore`)** | **Нет** *(локальные файлы репозитория остаются на версии установки)* | Откройте проект и запустите **`/kit-bootstrap --migrate`** — сохранит бэкап в `scratch/`, добавит `.agents/teamwork/` в `.gitignore` и без потерь обновит `GEMINI.md`:<br>• **Ядро и безопасность (`v2.3–v2.6`)**: `PreToolUse` Deletion Shield и гард `shell_heredoc_write`, переносимый `mpm-py`, `mpm-git-guard` (`snapshot`/`audit`/`restore`), `Read-Once`, локальные коммиты `teamwork` без push, Contract-First `DISPATCH`, замороженные `acceptance_checks`, шлюз `T1` opt-in, `Zero-Fix-On-Audit`, фоновый `/kit-wiki-sync` (`04` §5), подсказки `Send Now` (`Alt+M`) / `/btw` / `Cmd+D` для Queue Mode, `Background Task Drain`, `T0 Circuit-Breaker`, `Deploy/Verify Runner` и запрет редиректов `code-critic` в репо.<br>• **Пайплайны, роли и вотчдог (`v2.7–v2.10`)**: облегчённый пайплайн прод-инцидентов (`Collector -> Validator/Analyst -> Strong Reviewer`), единая матрица `S1`/`S2` (`<frontier-model> (High)`), `/kit-orchestration` (Треки 4–6), отвод 1–3 файлов мимо `teamwork`, `/swarm` `open_board` echo + `swarm_pane`, `Wiki Analyst pro`, `/kit-roles` (`role_preset:` + `incident-verifier` и `security-auditor`), глубокие стековые пакеты `/kit-architecture`, единый сессионный `mpm-live-watch` (`--checkpoint`, `--after-epoch`, коды `10..20` вкл. скользящий `12` и `20: WRITE_REWRITE_LOOP`) + `JUSTIFICATION_CHECK` и ограниченный параллелизм `<=60%` CPU/RAM с квотой `1/K`.<br>• **Публичные поверхности, `/swarm`, уборка и Deep KB (`v2.11–v2.14.0`)**: авто-детект `external_surfaces:` и условная фаза `Post-APPROVE Public Surface Sync` (`Zero-Waste Skip Gate` -> `public-surface-sync.md`), `/swarm` `Stop`-хук + `tool-first` порядок `open_board` + эшелонированный `swarm_monitor` + ротация `>150K`, проактивная уборка субагентов после каждой волны / при `>=10–15` записях (кроме активного `Sentinel` в `teamwork`), вложенные листовые ссылки `conversation://`, а также **`v2.13.0 – v2.14.0` глубокий онбординг БЗ (`/kit-bootstrap --deep-kb` / `/kit-wiki-sync --init`)** (`Index Surveyor` -> `Code Researchers` + `UNRESOLVED_AMBIGUITIES` -> адаптивный шлюз владельца `Phase 2.5` [тихий пропуск `>=90%` / 1 пакетный чекпоинт `2–5` пунктов] -> `KB Editor` -> обязательная двухраундовая проверка `Fact Critic` + слепого `Cold-Start Reader` & `Assessor` -> пост-`APPROVE` `BRIEF.md` и `DEEP-DIVE.md`). |
| **Старые длинные чаты и ветки worktree** | Правила перечитываются на следующем ходе | В длинном старом чате выполните `/compact` (или откройте новый чат); в долгоживущие ветки `git worktree` подлейте `main` по готовности обновить `GEMINI.md`. |

---

## 2. Мотивация: почему монолитные файлы инструкций ломаются при масштабировании

Большинство AI-воркфлоу начинаются с одного файла `GEMINI.md` или `CLAUDE.md`, куда после каждого инцидента дописываются новые абзацы. В реальных многосервисных проектах монолитные файлы инструкций неизбежно деградируют по шести причинам:

| Проблема | Как это проявляется на практике |
|---|---|
| **1. Засорение контекстного окна** | Смешивание общих инженерных правил, гайдов по Python/TS/K8s, CI/CD-ранбуков и специфики БД в одном `15–50 KB` файле сжигает **`4,000–13,000+` токенов на каждом шаге** — даже для секундного вопроса о статусе. |
| **2. Размывание внимания в середине промпта** | Длинные прозаические абзацы и блоки `<example>` прячут критические запреты (`🔴`) в «слепой зоне» середины контекста, из-за чего модель пропускает проверки или теряет пункты составного запроса пользователя. |
| **3. Предвзятость самопроверки и эффект якорения** | Когда один и тот же агент проверяет собственный код (или ревьюер читает убедительные оправдания автора в описании изменений), он рационализирует баги вместо попытки их опровергнуть. |
| **4. Тавтологичные, нестабильные и пропущенные тесты** | Агенты регулярно пишут пустые проверки (`assert res is not None`), синхронизируют асинхронный код через `sleep(0.5)`, мокают саму тестируемую систему (SUT) или считают `"0 tests collected"` / `"N skipped"` успешным прогоном. |
| **5. Межсессионная амнезия и устаревшие handoff-заметки** | Архитектурные решения теряются между чатами, а непроверенные заметки прошлой сессии расходятся с реальным `git status`, создавая риск затереть незакоммиченный пользовательский WIP. |
| **6. Рассинхронизация копий и задвоение токенов** | Копирование `.agents/rules/` по 5–20 репозиториям ведёт к мгновенному устареванию правил, а в Antigravity копирование глобальных правил в проект **загружает оба файла одновременно**, незаметно удваивая расход токенов. |

---

## 3. Истоки и вдохновение (`bobmatnyc/claude-mpm`) — почему нужно `0` строк обёрток

`agy-mpm-kit` вдохновлён открытой экосистемой [**`bobmatnyc/claude-mpm`**](https://github.com/bobmatnyc/claude-mpm) Боба Мацуоки (`@bobmatnyc`), включая репозитории [**`claude-mpm-agents`**](https://github.com/bobmatnyc/claude-mpm-agents) и [**`claude-mpm-skills`**](https://github.com/bobmatnyc/claude-mpm-skills).

### Почему `claude-mpm` потребовалась Python CLI-обёртка — и почему в Antigravity она не нужна

В экосистеме Claude Code проект `claude-mpm` вырос в Python-фреймворк на ~250 файлов (Click, FastAPI, Socket.IO) вокруг бинарника `claude`, поскольку:
1. Плагины Claude Code загружались *после* формирования системного промпта и не могли инжектировать инструкции оркестратора до первого хода модели.
2. Из-за апстрим-бага маршрутизации поле `model:` во фронтматтере субагентов игнорировалось, требуя Python-хука `PreToolUse` (`model_tier_hook.py`).
3. Субагенты были одноразовыми вызовами без сохранения состояния (перезагрузка `~95K` токенов на каждую правку по линтеру/тестам), а для мониторинга требовался отдельный Socket.IO + Svelte веб-сервер.

**Google Antigravity решает оркестрацию, стейтфул-субагентов и слэш-UI нативно.** Вместо монолитной внешней Python CLI-обёртки и веб-сервера `agy-mpm-kit v3.2.0` опирается на нативные примитивы плагина плюс лёгкие zero-dependency хуки жизненного цикла (**`PreToolUse` Deletion Shield и гард `shell_heredoc_write`** `hooks.json` -> `scripts/mpm-py` -> `scripts/destructive-cmd-guard.py` и **`Stop` координаторский гард `/swarm`** -> `scripts/swarm-stop-guard.py`), git-хелпер (`scripts/mpm-git-guard.py`) и детерминированный бизнес-калькулятор (`scripts/business_calc.py`):

| Механизм | `claude-mpm` (`v6.5+`) | `agy-mpm-kit` в Google Antigravity (`v3.2.0`) |
|---|---|---|
| **Загрузка правил до хода и прогрессивное раскрытие** | Python CLI-обёртка сборки промпта + скрипт `build-agent.py` | Нативная загрузка `GEMINI.md` / `.agents/rules/*.md` / `rules/` плагина с триггерами `always_on`, `model_decision`, `glob`, `manual` и `@[label](path)` |
| **Маршрутизация моделей и песочниц субагентов** | Python-хук `PreToolUse` (`model_tier_hook.py`) | Нативный `invoke_subagent(Model="flash_lite"\|"flash"\|"pro"\|"inherit", Workspace="inherit"\|"branch"\|"share")` |
| **Доработка замечаний и UI мониторинга агентов** | Повторный холодный запуск + внешний Socket.IO/Svelte сервер | Тёплые субагенты с реактивным пробуждением через **`send_message(Recipient=conversationId)`** (0 токенов на перезагрузку!) + сессионный `mpm-live-watch.py v2.10.0` (`10..20`, `JUSTIFICATION_CHECK`) + нативный UI Subagents/Tasks |
| **Планирование, бизнес-аналитика и обучение** | Собственные CLI-команды и хуки | Нативные `/plan`, `/grill-me`, `/boost`, `/teamwork`, `/goal`, `/compact`, `/learn` + кросс-интерфейсные скиллы `/kit-bootstrap`, `/kit-brainstorm`, `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, `/kit-architecture`, `/kit-handoff`, `/kit-wiki-sync`, `/kit-orchestration` и `/kit-roles` |
| **PreToolUse Deletion Shield и защита файлов** | Внешняя CLI-обёртка и промпт-проверки | Нативный **`hooks.json` (`PreToolUse` -> `scripts/destructive-cmd-guard.py`)** с автопробросом в субагенты: жёсткий `deny` на `git clean`, `git reset --hard`, `git checkout --`, `git restore`, `rm -rf`; принудительный `force_ask` на `rm` вне `<scratch>/` и `/tmp/` |
| **Безопасность грязного Git-дерева и мультирепо** | Догма `ONE FILE PER COMMIT`, авто-коммит после каждой фазы и допущение корневого `.git` | **Усилено**: `scripts/mpm-git-guard.py` (`snapshot`, `audit`, `restore`, `secret-scan`), обязательный локальный коммит без push в ветку `teamwork/<slug>`, стейджинг строго по явным путям и проверка `<workspace>/.git` |

---

## 4. Тридцать три ключевые инновации `agy-mpm-kit`

### 1. Табличное Caveman-сжатие промптов и формат делегирования HSDF
Основано на эмпирических бенчмарках MPM, где перевод многословных инструкций (`47 KB` / `~12.7K` токенов) в плотные таблицы решений (`10.8 KB` / `~2.7K` токенов) сократил системный промпт на **`-77%`**, общий расход токенов сессии — на **`-47%`**, и **повысил соблюдение критериев качества на `+17%` (`3.75/5 -> 4.40/5`)**. Задачи субагентам передаются в формате **HSDF (Hybrid Structured Delegation Format)** (`tier`, `Effort`, `task`, `scope_allowlist`, `contracts`, `observable`, `return`, `context`), который никогда не сжимает точные пути к файлам, номера строк, имена инструментов и стектрейсы.

### 2. Двухуровневая архитектура (Универсальное Ядро vs Тонкий Проектный Адаптер)
Разделяет **Уровень 1 (глобальный плагин `agy-mpm-core`)** — побайтово идентичный для проектов на Python, TypeScript, Go, Rust, JVM/.NET, Frontend UI и Kubernetes — и **Уровень 2 (тонкий адаптер конкретного репозитория)**, создаваемый через `/kit-bootstrap`. Стартовый бюджет Уровня 1 удерживается на уровне **`~7.5K` токенов** (`~37.4%` от лимита Antigravity `defaultRulesBudget = 20,000`), правила `model_decision` (`02..04`, `30`) подгружают на старте только краткое описание, а предметные и языковые `glob`-правила (`20..28`) стоят **`0` токенов** в простое и подключаются только при работе с соответствующими файлами.

### 3. Контекстно-изолированный ревьюер `code-critic`
`agents/code-critic.md` задаёт специализированного субагента-проверяющего (Checker) с урезанной поверхностью инструментов `[read_file, run_command, manage_task, send_message]` (без `edit_file` и `write_file`). При вызове оркестратор **удаляет словесные оправдания автора кода (Maker)**, передавая только ТЗ, контракты, `git diff`, сырой вывод тестов и проверяемый рантайм-артефакт. `code-critic` публикует только находки с уверенностью **`>=80%`**, применяет ужесточённую матрицу вердиктов (**любой дефект `CRITICAL` или `HIGH` => обязательный `BLOCK`**) и автоматически включает **OWASP + multi-tenant аудит безопасности** при изменениях в auth/JWT, криптографии/секретах, SQL/NoSQL-запросах, запуске shell-процессов, путях/загрузке файлов, десериализации или изоляции тенантов.

### 4. 5-фазная систематическая отладка + предохранитель «3 попыток» (3-Strike Stop)
Правило `02-code-debug-and-critic.md` запрещает хаотичные патчи наугад и требует прохождения 5 последовательных фаз: **1. Детерминированное воспроизведение -> 2. Изоляция (`git bisect` / минимальный вход) -> 3. Трассировка первопричины назад по стеку -> 4. Исправление первопричины (запрет на маскирующие `try/catch`, `sleep` и слепые ретраи) -> 5. Регрессионный тест, падающий без фикса**. Если **3 попытки** исправить один и тот же баг/тест провалились, `00-core-guardrails.md` активирует **правило 3-Strike Stop**: остановить хождение по кругу, свести опровергнутые гипотезы, поставить под сомнение архитектурную предпосылку и эскалировать варианты пользователю.

### 5. Замкнутый 6-пунктный `Visible Self-Check` и предохранитель `3/3`
При подготовке метрик, отчётов по облачным расходам/утилизации, подсчётов и долей по БД, бенчмарков, разбора логов **или после завершения ЛЮБОГО мультиагентного флоу** (`teamwork`, `/swarm`, Mode 3) правила `03-analytical-forensics.md` и `01-orchestration.md` требуют обязательного блока **`### Visible Self-Check`** со статусами `PASS | N/A — <причина> | ACTION_REQUIRED | BLOCKED` по 6 инвариантам: (1) размерность и единицы измерения (`s` vs `ms`, `MiB` vs `GiB`, раздувание base64 `× 4/3`), (2) семантика агрегации временных рядов (взвешивание gauge-метрик по длительности вместо суммирования средних по окну / `avg_over_time`), (3) чистота знаменателя и учёт удалённых записей (`deleted: false`), (4) сравнение с контрольной когортой, (5) проверка реального артефакта вместо шаблона и (6) фальсификация одной гипотезы за раз. Чистые ответы выходят сразу (`0` лишних ходов); открытые пункты запускают замкнутый **Контур A** (инлайн-разбор с `T0` и `Zero-Fix-On-Audit`) или **Контур B** (параллельный веер ВСЕМ участвующим оркестраторам с отложенной уборкой), подкреплённый глобальным предохранителем `3/3` (`ask_question`) и детерминированным `Stop`-хуком (`stop_guard_checks.py`).

### 6. Инспектор качества тестов и 3-уровневая пирамида контрактов
Объединяет `00-core-guardrails.md` и `20-domain-tests-and-contracts.md` для защиты от бутафорских тестов:
- **Защита от тихого пропуска и чужого окружения**: `"0 tests collected"`, `"N skipped"` на целевом коде, пустой `stdout` или запуск вне реального окружения проекта (`uv`, `poetry`, `.venv`) немедленно **блокируют** приёмку.
- **Анти-тавтология и мысленная мутация**: запрет проверок вида `assert res is not None` / `toBeDefined()` и обязательный вопрос: *«если инвертировать целевой `if` или заменить `<` на `<=` в продакшен-коде, упадёт ли хотя бы один тест?»*
- **Детерминированный async и чистота прод-классов**: запрет фиксированных `sleep()` / `setTimeout()` в пользу поллинга условий с таймаутом (`waitFor`), запрет мокирования внутренних методов SUT и запрет тестовых методов `_for_testing()` в продакшен-классах.
- **3-уровневая пирамида контрактов**: (L1) юнит-тесты постусловий и границ, (L2) property-based тесты с кодированием предусловий прямо в генераторах (`hypothesis` / `fast-check`), (L3) негативные тесты нарушения предусловий.

### 7. Защита грязного Git-дерева и зонтичных мультирепо без корневого `.git`
Спроектировано для реальных рабочих пространств с незакоммиченным локальным WIP и папок с десятками микросервисов:
- **Защита WIP и секретов**: строгий запрет `git checkout <file>`, `git restore <file>`, `git reset --hard`, `git clean` на нетронутых файлах и запрет массового стейджинга (`git add .`, `git add -A`, `git commit -a`). Разрешён только пофайловый стейджинг целевых путей с проверкой `git status -s` и `git show --stat HEAD`, а любые совпадения с паттернами секретов (`sk-`, `ghp_`, `AKIA`, `npm_`, `xox`, `AIza`, PEM) останавливают коммит.
- **Проверка `<workspace>/.git`**: перед передачей `Workspace="share"` или `"branch"` в `invoke_subagent` проверяется наличие `<workspace>/.git`. В зонтичных мультирепо без корневого `.git` (где `.git` лежит внутри подпроектов `<subrepo>/.git`) агенты автоматически работают через `Workspace="inherit"` с непересекающимся владением подрепозиториями или через явный `git -C <subrepo> worktree add` — без падений worktree и без создания фиктивных `.git/info/exclude` в корне.

### 8. Типизированная `FIFO`-память `memories.md` (`<=4 KB`) + матрица хронологического приоритета
`04-memory-knowledge-adr.md` автоматически перехватывает постоянные указания пользователя (`"запомни"`, `"всегда"`, `"никогда"`, `"впредь"`) в виде однострочных датированных фактов (`- [YYYY-MM-DD] <факт>`) в 5 секциях с жёсткими квотами: `CRITICAL` (макс. `20`, без авто-вытеснения), `Environment` (`15`), `Decisions` (`20`), `Patterns` (`20`) и `Gotchas` (`15`) по дисциплине **FIFO (вытеснение самой старой записи сверху секции)** при общем лимите **`<=4 KB`**. Крупные разборы выносятся в `postmortems.md` под управлением **Матрицы хронологического авторитета (`00-INDEX.md`)** (при противоречии побеждает более свежая дата верификации + живой код), дополненной **3-критериальным фильтром ADR по Нейгарду** и связкой с `/learn`.

### 9. Очищенные от секретов 7-секционные слепки сессий (`LATEST.md`)
Команда `/kit-handoff pause` работает безопасно и не прерывает активных фоновых субагентов: она маскирует секреты в `<REDACTED:VAR_NAME>`, проверяет наличие `.agents/handoffs/` в `.gitignore` и сохраняет компактный 7-секционный слепок `.agents/handoffs/LATEST.md` (`<=10K` токенов). При вызове `/kit-handoff resume` агент **обязательно сверяет `LATEST.md` с живым выводом `git status -s` и `git log --oneline -10`**, отдавая безусловный приоритет реальному состоянию Git.

### 10. Чистая архитектура, защита от God-файлов, DRY, OOP/паттерны и языковые пакеты (`20..28` + `/kit-architecture`)
Предотвращает спагетти-код, размножение копипаста и монолитные файлы, чётко разделяя **Основной продакшен-код** (строгий режим по умолчанию) и **Одноразовые прототипы / `scratch/`** (допускается одиночный файл `<200–300` LOC без лишних абстракций со строгим запретом импорта в продакшен):
- **Жёсткие лимиты размера и сложности (`02` + `code-critic`)**: планирование декомпозиции файла на **`400` LOC** (жёсткий потолок **`600` LOC**), **`<=300` LOC** на класс (`<=200` LOC для UI-компонентов), **`<=30/50` LOC** на функцию, цикломатическая сложность **`<=10`** и глубина вложенности **`<=3`** за счёт ранних выходов (guard clauses).
- **Поиск перед созданием и DRY-дедупликация**: обязательный поиск существующих хелперов до написания нового кода, принцип **Одна реализация на фичу** (немедленное удаление устаревших параллельных веток) и вынос переиспользуемых функций/коллабораторов при совпадении **`2+` блоков на `>80%`** или **`>=30` LOC** (с защитой от ложного DRY между разными бизнес-доменами).
- **Практические OOP, SOLID и паттерны проектирования**: композиция вместо глубокого наследования (`глубина <=2`), Constructor Dependency Injection и таблица перевода запахов кода в паттерны (`3+` повторяющихся веток `if/else`/`switch` -> **Strategy / Реестр обработчиков**, утечка SQL/ORM в домен -> **Repository**, внешние API/SDK -> **Adapter / Anti-Corruption Layer**, сложная сборка объектов -> **Factory / Builder**, циклические зависимости -> **Domain Events**, каскадные отказы -> **Circuit Breaker**).
- **Языковые пакеты лучших практик без расхода токенов в простое**: `9` `glob`-правил (`20..28`: Тесты/Контракты, Python, TypeScript/Node.js, K8s/Infra, SQL/MongoDB, Go, Rust, Java/Kotlin/C# `.NET` и Frontend UI React/Next/Vue/Svelte) плюс скилл `/kit-architecture` со справочниками по **12 языковым экосистемам** (`+ PHP, Ruby, Elixir/OTP, Swift/Dart, C/C++`), глубокими таблицами решений `stack-deep-dives.md` (дерево DI/скрипт для Python, MSRV + 4-командная планка для Rust, TS/React/Next watch-mode и CWV, потребительские интерфейсы + `-race` для Go, базовые привычки инженера) и протоколом безопасного пошагового рефакторинга God-файлов чанками `<=200` LOC.

### 11. Асимметричная маршрутизация `Maker < Checker` (`T0..T3`), скоростная 5-ролевая матрица и динамическое повышение модели (`Promote-on-Review`)
Переопределяет встроенный дефолт Antigravity `Model="inherit"` (из-за которого даже тривиальные задачи уходят на максимальную модель и `Effort: High`) трёхуровневым протоколом оркестрации в `01-orchestration.md` и `agents/code-critic.md`:
- **3 режима исполнения**:
  1. **Режим 1 (`T0` Inline в Main Agent)**: чтение `<=3` файлов, Q&A по архитектуре, точечная правка `<20` LOC в 1 шаг без запуска фоновых агентов.
  2. **Режим 2 (Скоростная 5-ролевая матрица `Роль -> Модель + Effort` через `teamwork` и `swarm`)** *(Основной)*: устраняет задержки долгих прогонов, сохраняя бескомпромиссную приёмку. Оркестратор (`Sentinel`/координатор) и Разработчик/Тестировщик (`teamwork_worker`) работают на **`<fast-workhorse-model> (High)`** для мгновенной координации и быстрых тестов; Исследователь/Аналитик (`teamwork_explorer`) и Постановщик задания (`teamwork_interviewer`) — на **`<frontier-model> (Medium)`**; а все ревьюеры (`code-critic`, `teamwork_reviewer`, `teamwork_challenger`, `teamwork_victory_auditor`) — строго на **`<frontier-model> (High)`**. При ясности ТЗ `>=90%` используется быстрый старт `[skip-interview]`, а состояние изолируется в `.agents/teamwork/` (в `.gitignore`). В нативном `swarm` пиннинг выполняется через `swarm{action:"add", model:"<exact-model-id>"}`, а живое повышение модели на месте — через `swarm{action:"model"}`.
  3. **Режим 3 (Резервный грубый `invoke_subagent`)**: асимметричная связка Maker (`flash_lite`/`flash`) + Checker (`pro`/`inherit` High) по шкале `T1..T3`, когда точный пиннинг не требуется или `teamwork`/`swarm` недоступны.
- **Шлюзы Knowledge-First Boot (`knowledge_refs`), Cache-First (`🟡`), честные диапазонные ETA и `DELTA_CHECK`**: каждый субагент обязан на Шаге 0 прочитать `GEMINI.md`, `00-INDEX.md`, `memories.md` и целевые доки ДО любых слепых `find`/`grep` (запрет cold survey); если `>=75%` данных уже в кэше — обработка выполняется inline или лёгким хелпером `T1`; задачи `<=3` файлов решаются inline без запуска тяжёлых субагентов. На старте Wave 1, смене фаз, доработках и статус-запросах выводятся событийные диапазонные `ETA ~X–Y min | elapsed Xm | phase P/T | N active` (без 5-мин таймер-спама, в паре с опциональной локальной панелью `agy-mpm-landscape`), а повторные ревью после правок используют режим `DELTA_CHECK` / `SKIP` / `FULL_RESET`.
- **Повышение модели по ходу ревью шагов (`Promote-on-Review`)**: `code-critic` классифицирует доработку как `WARM_FIX` (локальная правка через тёплый `send_message`) либо `PROMOTE_MAKER` (повышение Разработчика от `<fast-workhorse-model> (High)` до `<frontier-model> (High)`: `iterN+1` в `teamwork`, `swarm{action:"model"}` в рое или свежий `invoke_subagent(Model="pro", Effort="High")` с отсечением ложных рассуждений автора).

### 12. Протокол чтения `Read-Once` и по референсам кода (Symbol-First & Grep-Before-Read)
Предотвращает засорение контекстного окна, перерасход токенов и задержки ходов от повторных перечитываний, бесцельного серфинга по нерелевантным файлам и слепого шагания мелкими кусками по большим модулям:
- **Калибровка области чтения по типу задачи (без «выстрелов в ногу»)**:
  * **Целевая разработка и багфиксы**: предписывает исследовать `scope_allowlist`, целевые тесты и **любые реальные референсы по коду** (`import`, базовые классы, интерфейсы, вызывающие и вызываемые методы, общие типы и конфиги) сквозь файлы на любую глубину цепочки вызовов, необходимую для корректности. Запрещает *только* чтение нереференсных файлов «на всякий случай» (соседние реализации, конфиги других сред, слепые дампы директорий), не имеющих кодовой связи или поискового хита.
  * **Общий анализ, аудит DRY и поиск похожих мест**: кросс-модульный `grep -rn` и чтение по кодовой базе **явно не ограничены** — агенты находят кандидатов через `00-INDEX.md` + `grep -rn`, после чего читают точно совпавшие диапазоны.
- **4 универсальных правила против лишних шагов (для всех агентов)**:
  1. **`Read-Once` (без повторов)**: никогда не перечитывать неизменённый диапазон `(file, lines)` дважды в одной сессии; сохранять контракты и выводы в рабочих заметках.
  2. **Без слепой нарезки по 100 строк**: небольшие и связные модули `<=600–800` строк брать за **1** вызов `read_file` (до максимума тула `800` строк), а не дробить на куски `1-100`, `101-200`, `201-350`.
  3. **`Grep-Before-Read` для крупных файлов (`>400` строк)**: сначала выполнить `grep -n` для определения точных номеров строк нужного символа/класса, затем взять **1** целевой блок вокруг хита (в том числе при переходе по `import` в другой крупный файл).
  4. **Передача якорей `read_anchors:` (`Explorer -> Developer`)**: артефакты `Explorer` и `Task Setter` (`handoff.md`, `DISPATCH.md`) передают точные якоря `file:start-end | символ | референсы` в формате HSDF, чтобы Разработчик сразу открывал нужные строки без повторного холодного поиска (сохраняя полное право дочитать найденные по коду ссылки).

### 13. Непрерывный mpm-live-watch, 600s аварийный предохранитель, Pre-Wave снимок и Scope-Escape Kill Switch (v1.8.0 / v2.4.1)
Защищает рабочее пространство разработчика от зависших субагентов, бесконечных циклов и скрытого дрейфа диффа при многошаговых прогонах:
- **Pre-Wave снимок безопасности (`Pre-Mutation Guard`)**: отдаёт предпочтение изолированному `Workspace="share"`, где при `kill` автоматически удаляется копия worktree. В общем `Workspace="inherit"` перед запуском пишущих субагентов фиксирует снимок рабочего дерева (`git status -s` + неразрушающий `git stash create` SHA, либо резервные копии в `<scratch>/pre-wave-backup/` для зонтичных репозиториев без корневого `.git`).
- **Непрерывный `mpm-live-watch`, аварийный 600s предохранитель и очередь рантайма (`v2.4.1` / `v2.5.1` / `v2.6.0` / `v2.10.0`)**: исключает слепые ожидания по 10–20 минут и холостые 3-минутные опросы, связывая фоновый монитор ОС `mpm-live-watch.py` (следит за транскриптами и деревом репозитория с расходом 0 токенов LLM, подхватывает внуков через `--follow-children` и вызывает `~1–2 с` `Reactive Wakeup` при кодах `10..20`, включая `18: ORPHANED_CHILD_TASKS`, гибридный `19: NO_WRITE_TILT` и `20: WRITE_REWRITE_LOOP`, см. §27) с единичным аварийным таймером `schedule(DurationSeconds=600, TimerCondition='any')` **строго внутри фоновых субагентов-оркестраторов** (`teamwork_orchestrator` / `Sentinel`). Корневой Main Agent **НИКОГДА** не ставит `schedule`-таймеры на себя при работе `teamwork`/`swarm`, исключая холостые пробуждения по таймеру (подробнее о поведении очереди рантайма и горячих клавишах `Send Now` см. §20). В `v2.6.0` дополнен обязательной очисткой фоновых задач перед сдачей (`Background Task Drain`, `manage_task(kill)`), пост-приёмочной уборкой субагентов оркестратором (`Subagent Reap`, `manage_subagents(kill)`) и хуком `PreToolUse` блокировки heredoc-записи в шелле (`shell_heredoc_write`).
- **3-точечный аудит живучести и тильта**: проверяется при любом срабатывании `mpm-live-watch`, смене фазы или аварийном 600s пробуждении (не полагаясь только на `progress.md` или `lastStepTime`): (1) Кома / Цикл ошибок (инспекция хвоста `transcript.jsonl` субагента и таблицы процессов; `>=3–4` мин простоя без CPU либо `>=2` одинаковых ошибок подряд -> мгновенный `kill` + респаун), (2) Ранний тильт (`>=10–15` шагов без прогресса, срыв `Read-Once`, осцилляция правок диффа или попытки ослабления тестов -> мгновенный `kill` + декомпозиция/промоут), и (3) Scope-Escape Kill Switch (любая неразрешённая правка вне `scope_allowlist` или несогласованная деструктивная команда влечёт мгновенный `kill` и точечный откат *только* изменённых нарушителем путей по pre-wave снимку, сохраняя чужой WIP в полной безопасности).

### 14. Безопасный ограниченный параллелизм `<= 60%` CPU & RAM для долгих батчей и тестов (v1.9.0 / v2.10.1)
Устраняет узкое место одноядерного исполнения и защищает систему/IDE/агентов от переподписания ресурсов в `20-domain-tests-and-contracts.md`, `21-domain-python.md`, `02-code-debug-and-critic.md` и `qa-user-tester.md`:
- **Жёсткий потолок CPU `<= 60%` и запрет голого `pytest -n auto`**:
  * Формула: `cpu_cap = max(1, math.floor((os.cpu_count() or 2) * 0.6))` (например, максимум `8` воркеров на 14-ядерной машине; `>=40%` всегда остаётся ОС, IDE и активным агентам).
  * Запрещены голый `pytest -n auto` и безлимитные флаги: только явный `pytest -n <N>` (`N <= cpu_cap` при наличии `pytest-xdist` в проектном venv, за исключением явно изолированных однопроцессных/monkey-patched сьютов), `vitest` / `jest --maxWorkers=60%` в JS/TS, `cargo test -j <cpu_cap>` в Rust и `go test -p <cpu_cap>` + `t.Parallel()` в Go.
- **Двойной лимит `CPU <= 60%` + `RAM <= 60%` в локальных скриптах**: для расчётных скриптов, симуляций и пакетной обработки длительностью `>15–30` секунд — распределение батчей по пулу процессов (`ProcessPoolExecutor` в Python, воркер-пулы в Node/Go/Rust): `workers = min(cpu_cap, len(batches), ram_cap)`, где `ram_cap = max(1, int((свободная_RAM * 0.6) / пик_воркера))`.
- **Квота при параллельных субагентах (`/swarm` / Wave 1)**: при одновременной работе `K` параллельных субагентов с тяжёлыми тестами/скриптами лимит делится на всех: `per_agent_cap = max(1, cpu_cap // active_heavy_workers)` (и пропорционально делится бюджет `60%` свободной RAM).
- **4 инварианта безопасности (`🔴`)**:
  1. *Непересекающееся состояние и детерминированная сборка*: только read-only входные срезы/пути, запись результатов строго в раздельные временные файлы/пути или возврат сериализуемых данных, детерминированная сортировка выходного массива по исходному порядку входа — без гонок в один общий SQLite или файл.
  2. *Защита `if __name__ == "__main__":` и `spawn`*: обязательная точка входа `if __name__ == "__main__":` и контекст `multiprocessing.get_context("spawn")` для Python при наличии потоков, async-циклов, пулов БД или C-расширений (полный запрет небезопасного `fork`).
  3. *Без вложенного переподписания CPU (пиннинг тредов)*: обязательное выставление `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1` для воркер-процессов, предотвращающее конкуренцию внутренних потоков библиотек за ядра.
  4. *Бюджет `<= 60%` RAM и лёгкие ссылки*: расчёт пула по формуле `ram_cap = max(1, int((свободная_RAM * 0.6) / пик_воркера))` и передача легковесных путей/индексов вместо копирования гигантских датасетов через IPC.

### 15. Нативный Deletion Shield (PreToolUse), `mpm-git-guard` и нулевой по токенам `mpm-live-watch` (v2.0.0 / v2.4.1)
Многоуровневая аппаратная защита от разрушительных команд, зацикливания субагентов и потери незакоммиченного WIP в многоагентных сессиях:
- **Встроенный хук Deletion Shield (`hooks.json` -> `destructive-cmd-guard.py`)**: перехватывает `run_command` до его выполнения:
  * **Жёсткий отказ (`"deny"`)**: `git clean` (кроме сухого прогона `-n`), `git reset --hard/--merge`, checkout рабочего дерева (`git checkout --`, `.`, `HEAD <path>`), откат рабочего дерева (`git restore` без `--staged`), катастрофический `rm` (`/`, `~`, `.`, `..`, `*`) и force-push в ветки `main`/`master`.
  * **Обязательный интерактивный запрос (`"force_ask"`)**: любое удаление файлов (`rm`, `rmdir`, `unlink`, `shred`, `find -delete`, удаление через инлайн-Python), если пути не разрешаются строго внутри `<artifactDir>/scratch` или системного `/tmp`.
  * Разделение составных шелл-команд по `;`, `&&`, `||`, `|`, `\n` вне кавычек предотвращает обход ограничений через цепочки. Автоматически наследуется дочерними субагентами.
- **Хелпер стандартной библиотеки `mpm-git-guard.py`**:
  * `snapshot`: архивирует неотслеживаемые (`git ls-files --others`) и изменённые отслеживаемые файлы в `pre-wave-backup.tar.gz`, сохраняя SHA `git stash create` и манифест перед рискованным делегированием (корректно работает в репо с 0 коммитов и пробелами в путях).
  * `audit`: выявляет удаление отслеживаемых файлов (`git diff --diff-filter=D`), пропажу неотслеживаемых файлов базового снимка или запрещённые команды в `transcript.jsonl`, завершаясь с кодом `2` при сбое.
  * `restore`: безопасно восстанавливает пропавшие файлы без перезаписи новой работы (`--only-missing`).
  * `secret-scan`: пре-коммит аудит по регулярным выражениям, блокирующий API-ключи, приватные ключи и bearer-токены.
- **Нулевой по токенам непрерывный монитор ОС `mpm-live-watch.py` (`v2.4.1`)**:
  * Работает как фоновый наблюдатель (`WaitMsBeforeAsync=500`, 0 LLM-токенов в штатном режиме) непрерывно на всю волну (`--max-runtime 0` без обрезки, завершается через `manage_task` при финише волны), опрашивая рост транскрипта и статус рабочего дерева Git каждые `1.5 с`.
  * Автоматически обнаруживает внуков-субагентов через `--follow-children` и `--parent-transcript`.
  * Мгновенно завершается со структурированным JSON-оповещением по полной шкале кодов `10..20`:
    - `10..15`: обнаружены удаления (`10`), опасные команды (`11`), скользящий цикл ошибок (`12`), тильт чтения (`13`), кома простоя (`14`), выход за границы скоупа (`15`).
    - `16: CHILD_FINISHED_SILENT`: ловит субагентов, завершивших работу без отправки итогового `send_message` (~15с после финиша).
    - `17: TOOL_WAIT_STALL`: ловит зависания субагентов на `tool_call` (~60с ожидания апрува, зависшего процесса или stdin).
    - `18..20`: оставленные дочерние задачи после `send_message` (`18: ORPHANED_CHILD_TASKS`), гибридный тильт без записи на диск (`19: NO_WRITE_TILT` с `--no-write-sec`/`--deliverable`) и циклическая перезапись файла через `write_file` при провале проверок (`20: WRITE_REWRITE_LOOP`, подробнее см. §27).
  * Вызывает **реактивное пробуждение (`Reactive Wakeup`) за `~1–2 с`** в оркестраторе, полностью исключая холостые 3-минутные циклы опроса при страховке единичным аварийным таймером `schedule(DurationSeconds=600)` *(в `v2.10.0` расширено до единого сессионного вотчдога с `--checkpoint`, кодами `10..20` и протокола `JUSTIFICATION_CHECK`, см. §27)*.
- **Обязательный цикл коммитов `teamwork` в локальную ветку (Zero Push)**: изоляция задач в ветке `teamwork/<slug>` или git worktree, аудит + проверка на секреты и коммит строго в локальную ветку без неожиданного push.

### 16. Contract-First DISPATCH, замороженные acceptance-чеки и Pre-Dispatch T3 Escalation (v2.1.0)
Устраняет потерю микро-требований ТЗ, несанкционированное ослабление тестов и лишние циклы мультиагентных делегирований:
- **Contract-First `DISPATCH` (`file_contracts:`)**: в мультиагентных контурах (`teamwork`, `swarm`) `Explorer` или `Task Setter` (`<frontier-model> (Medium)`) упаковывает многостраничные прозаические ТЗ в структурированные пофайловые контракты `file_contracts:` внутри `DISPATCH.md` / заданий HSDF. Каждая запись явно задаёт `touchpoints` (все смежные ветки и обработчики, например, и регистрацию, И удаление/очистку в затронутых файлах), `boundary_specs` (точные коды HTTP/ошибок, например `400` vs clamp, обработку `None`/`NaN`/пустого ввода) и `schema_keys` (точные ключи JSON, столбцы CSV/XLSX), не давая исполнителям Maker упустить скрытые требования.
- **Замороженный шлюз Stage 3.5 (`acceptance_checks:`)**: оркестраторы формируют неизменяемые проверочные команды и ассерты до старта воркеров (хранятся read-only или вне зоны записи воркера). Субагентам Maker категорически запрещено ослаблять, переписывать или обходить `acceptance_checks`.
- **Пре-хэндофф самоаудит против бутафории (Anti-Facade Self-Audit)**: перед передачей результата на проверку Checker исполнитель Maker проводит 3-точечный самоконтроль: (1) сверку `git status -s` с `baseline + scope_allowlist`, (2) проверку на бутафорию — отсутствие захардкоженных вердиктов и фейковых метрик в отчётах, и (3) дословное выполнение замороженных `acceptance_checks`.
- **Pre-Dispatch `T3` Escalation**: если `Explorer` или `Task Setter` выявляет `async locks / RwLock / shutdown coordination`, `auth/crypto/tenant boundaries` или миграции нескольких таблиц БД, первичный воркер запускается сразу на `<frontier-model> (High)`, исключая непродуктивный цикл `Iter1 -> BLOCK -> Iter2` на `<fast-workhorse-model>`.
- **Общий multi-agent scratch-путь**: совместные промежуточные артефакты и тестовые дампы сохраняются в `<appDataDir>/scratch/<slug>/` (а не в директориях родительского чата), предотвращая ошибки прав доступа дочерних агентов и обходные редиректы в шелле.
- **Строгий контроль Code Critic**: субагент `code-critic` классифицирует попытки ослабления приёмочных тестов, захардкоженные бутафорские метрики, пропущенные смежные точки сопряжения и сбои линтера/проверки типов как обязательные вердикты `HIGH`/`CRITICAL` `BLOCK`.

### 17. Шлюз Pre-Dispatch T1 Trivial Opt-In и Hard Veto (v2.2.0)
Максимизирует скорость исполнения и экономию токенов на строго нефункциональных изменениях при сохранении абсолютных гарантий верификации:
- **Строгий шлюз из 4 критериев Trivial Opt-In**: понижение `teamwork_worker` до `<fast-workhorse-model> (Low)` (`flash_lite Low` фоллбэк) и Ревьюеров до `<frontier-model> (Low)` разрешено **только** при одновременном выполнении всех 4 условий:
  1. *Скоуп*: строго неисполняемая документация, комментарии, тексты/копирайтинг, переводы или статические обновления версий/метаданных (`<= 3–5` файлов; однофайловые правки `<20` LOC идут напрямую в инлайн `T0`).
  2. *Ноль логики*: НОЛЬ изменений рантайм-логики, эндпоинтов API, сериализации/парсеров, SQL/запросов, конкурентности или состояния.
  3. *Ноль Hard Veto*: НОЛЬ точек сопряжения с критической инфраструктурой, безопасностью или данными.
  4. *Детерминированная приёмка*: проверка через автоматизированные детерминированные `acceptance_checks` (`json.load`, `wc -c`, `grep`, markdown-линтер).
- **Абсолютные Hard Veto (ЗАПРЕЩЕНО понижать Воркера или Ревьюера)**: любое касание манифестов K8s/Docker/Terraform/CI-CD, логики `auth`/JWT/RBAC/криптографии, `.env`/секретов, `hooks.json`/скриптов гардов, схем/миграций БД/ClickHouse или параметров торговых/финансовых рисков безусловно требует `<frontier-model> (High)`.
- **Автоэскалация Ревьюера**: любой Ревьюер, запущенный с пониженным усилием (`<frontier-model> (Low)`), при обнаружении ЛЮБЫХ изменений рантайм-логики, API или файлов Hard Veto в `git diff` ОБЯЗАН отклонить результат, выдать **`VERDICT: BLOCK`** и установить **`Rework Routing: PROMOTE_REVIEWER -> <frontier-model> (High)`** (вместе с `PROMOTE_MAKER`, если воркер также был понижен).

### 18. Запрет самоправки Главным Агентом и Оркестратором после ревью (Zero-Fix-On-Audit, v2.4.2)
Предотвращает сход с рельс, циклы ошибок сборки и обход верификации, когда агент рационализирует «мелкие исправления» и начинает править код своими руками:
- **Безусловный запрет самоправки (`Zero-Fix-On-Audit`, `🔴`)**: как только задача передана в контур исполнения субагентов (`Maker -> Checker`, `teamwork` или `swarm`), ни Main Agent (в главном чате), ни Оркестратор/Координатор **НЕ ИМЕЮТ ПРАВА** самостоятельно вносить правки в код, тесты или конфиги по замечаниям аудита `code-critic` (`BLOCK`/`WARN`).
- **Закрытие лазейки `T0` Inline**: эвристика `T0` (`<20` LOC) **строго запрещена** для исправления замечаний аудита — любые правки по итогам ревью обязаны выполняться субагентом и повторно проверяться. Единственное исключение — явный прямой запрос пользователя в чате на ручную правку.
- **Обязательное исполнение `Rework Routing`**:
  * `WARM_FIX` -> направляется исключительно текущему исполнителю (Maker) через `send_message` (без ручных правок Main Agent);
  * `PROMOTE_MAKER` -> запускается свежий повышенный Maker (+1/+2 уровня) с чистым пакетом (ТЗ, дифф, ошибка/таблица BLOCK без оправданий провалившегося агента); запрещено понижать до `WARM_FIX` или чинить руками;
  * `PROMOTE_REVIEWER` -> эскалация ревьюера до максимума при выходе за рамки `T1` / нарушении Hard Veto.
- **Обязательный повторный аудит**: ни одна задача не может быть сдана пользователю или закоммичена без повторного прогона `code-critic` до вердикта `APPROVE`.

### 19. Пост-задачный 3-агентный фоновый процесс обновления иерархической вики (`kit-wiki-sync`, v2.5.0)
Предотвращает устаревание архитектурных документов и рассинхронизацию базы знаний `.agents/knowledge/` с живым кодом:
- **Автоматический неблокирующий запуск**: сразу после успешной приёмки задачи (`Victory Audit PASS` или `code-critic APPROVE`) в репозитории с каталогом `.agents/knowledge/` Main Agent запускает фоновый воркфлоу `run_workflow` (`wiki_sync_workflow.py`, `WaitMsBeforeAsync=0`) по правилу `04` §5. Главный чат не блокируется фоновым скриптом, позволяя сразу продолжить диалог с пользователем.
- **Изолированный 3-агентный пайплайн (`Аналитик -> Редактор <-> Ревьюер`)**:
  1. *Wiki Analyst* (`pro`, `Effort: High` начиная с `v2.8.0`) — сопоставляет дифф и выводы задачи с `00-INDEX.md`, `memories.md` и статьями архитектуры, формируя структурированный `edit_plan` (или `needs_update: false` без ложных `NO_OP` на сложных изменениях архитектуры);
  2. *Wiki Editor* (`flash`, `Effort: Medium`; автоматический промоут до `pro` при ретрае) — вносит точечные изменения в документы, обновляет дату `Last Consolidated / Verified` и пополняет `memories.md` по 5 секциям (`FIFO`, `<=4 KB`);
  3. *Wiki Reviewer* (`pro`, `Effort: High`) — проверяет факты против кода и правил `04` в режиме Anti-Anchoring (без рассуждений Редактора); при вердикте `BLOCK` цикл перезапускает Редактора с точным перечнем замечаний (`findings`) до 3 раундов по правилу 3 попыток.
- **Строгие ограничения безопасности (`🔴`)**: воркфлоу затрагивает исключительно файлы документации `.agents/knowledge/` (запрещено менять код/тесты, делать `git commit`/`push` или удалять файлы через `rm`); при получении уведомления о завершении воркфлоу действует Anti-Loop Guard — повторный запуск `kit-wiki-sync` запрещён.

### 20. Честное описание очереди рантайма и рекомендации `Send Now` (v2.5.1)
Устраняет заблуждения относительно параллельности диалога и жизненного цикла ходов субагентов в Google Antigravity:
- **Жизненный цикл ходов рантайма и Queue Mode**: снятие таймеров `schedule(...)` и фоновых вотчдогов с корневого Main Agent гарантирует отсутствие холостых пробуждений по таймеру. Однако сам рантайм Antigravity удерживает ход диалога активным, пока выполняется дочерний `invoke_subagent`, пайплайн `teamwork` или фоновый недемонический процесс. По умолчанию Antigravity работает в режиме **Queue Mode**, ставя последующие реплики пользователя в очередь до завершения работы субагентов.
- **Практические рекомендации и обход очереди**:
  * **`Send Now` (`Alt+M`)**: нажимайте кнопку **`Send Now`** (или `Alt+M`) прямо на плашке сообщения в очереди, чтобы немедленно доставить реплику в активный ход.
  * **Настройка `Send Immediately`**: в меню `Settings > Conversations > Queued Messages` переключите поведение очереди на **`Send Immediately`**, чтобы новые сообщения пользователя обрабатывались параллельно без ожидания.
  * **Параллельные вопросы (`/btw <вопрос>`)**: используйте встроенную команду **`/btw`** для попутных вопросов или поиска по документации без прерывания выполняющейся мультиагентной задачи.
  * **Разделение экрана (Split View `Cmd+D` / `Cmd+Shift+D`)**: откройте независимую сессию диалога в соседней вкладке, чтобы параллельно работать с ассистентом, пока долгий фоновый процесс или кампания `teamwork` завершает прогон.
  * **Требование к версии Antigravity App**: обновите десктоп-клиент Antigravity до **`>= v2.36.0`** (где исправлены проблемы фокуса ввода и сброса черновика при нажатии `Send Now`).

### 21. Очистка фоновых задач (Task Drain), пост-приёмочная уборка (Subagent Reap), код 18 и гард heredoc (v2.6.0)
Устраняет зависание ходов диалога в состоянии `waiting_for_dependents` и предотвращает утечку ресурсов:
- **Очистка фоновых задач субагента (`Background Task Drain`, `🔴`)**: перед отправкой финального отчёта через `send_message` или передачей на ревью субагент обязан вызвать `manage_task(Action="list")` и немедленно выполнить `kill` для всех оставшихся недемонических фоновых задач (зависших тестов, линтеров, сборщиков). Забытые процессы блокируют завершение хода родителя и триггерят `18: ORPHANED_CHILD_TASKS`.
- **Пост-приёмочная уборка завершившихся воркеров (`Post-Acceptance Subagent Reap`, `🔴`)**: при вызове `manage_subagents(Action="list")`, если отчитавшийся ребёнок остался в статусе `waiting_for_dependents`, оркестратор немедленно выводит предупреждение и делает `kill`, принудительно гася процессы. После финального вердикта `APPROVE` (когда цикл `WARM_FIX` завершён) оркестратор выполняет `kill`/`kill_all` отработавших субагентов.
- **Код выхода `18: ORPHANED_CHILD_TASKS` в `mpm-live-watch.py`**: нулевой по токенам монитор ОС отслеживает наличие оставленных фоновых задач после отправки итогового сообщения и мгновенно возвращает код `18`, обеспечивая `~1–2 с` Reactive Wakeup.
- **Гард `shell_heredoc_write` в `PreToolUse`**: хук Deletion Shield блокирует попытки записи и перезаписи файлов через шелл-heredoc (`cat << 'EOF' > file`), требуя использовать нативные файловые инструменты платформы `write_file` и `edit_file`.

### 22. Пре-триаж сложности исследований (Pre-Execution Triage) и предохранитель T0 Circuit-Breaker (v2.6.1, 🔴)
Предотвращает ошибочную классификацию глубоких, многосоставных аналитических или форензик-исследований как «простой Q&A» главным агентом (Main Agent):
- **Шлюз предварительного триажа (Pre-Execution Complexity Triage, `🔴`)**: перед вызовом инструментов агент выполняет 1-шаговый триаж. Уровень `T0 Inline` строго ограничен простыми фактологическими вопросами, ответ на которые уже есть в базе знаний (`00-INDEX.md`, `memories.md`), либо извлекается за 1 волну `<=3` быстрых чтений без скриптов расчёта, запросов к кластеру/БД и трассировки кода в файлах `>400` LOC.
- **Маршрутизация многотрековых исследований и форензики**: запросы с `>=2` аналитическими вопросами/треками, валидацией статистических фильтров, запросами к кластеру/БД (`kubectl exec`, агрегации SQL/MongoDB) или аудитом подозрительного поведения в крупных модулях (`>400` LOC) немедленно направляются в **Режим 2 (`teamwork` / нативный `swarm`)**, а не на инлайн-исполнение в Main Agent.
- **Немедленный предохранитель эскалации (`T0 Circuit-Breaker`, `🔴`)**: если задача, начатая как `T0`, не закрывается за 1 волну `<=3` быстрых чтений и требует проверочных скриптов, запросов к кластеру/БД или `>1` раунда трассировки модулей `>400` LOC, Main Agent **немедленно прерывает инлайн-исполнение** и передаёт задачу в `teamwork` или `swarm` с независимым адверсарным Верификатором/Критиком.
- **Обязательная адверсарная верификация (`Верификатор / Критик`)**: аналитические выводы никогда не выдаются пользователю без независимого шага проверки ревьюером на `<frontier-model> (High)` для фальсификации оптимистичных выводов, проверки статистической строгости (размеры выборок, ошибка выжившего, взвешивание временных рядов) и прямого аудита сырых артефактов логов/скриптов (`Артефакт важнее абстракции`).

### 23. Наблюдение mpm-live-watch в Mode 3, делегирование деплоя, код 19 и запрет редиректов code-critic (v2.6.2, 🔴)
Расширяет надёжность автономного выполнения, защиту от зависания субагентов и чистоту репозитория:
- **Тихий вотчдог `mpm-live-watch` в Mode 3 (`🔴`)**: при прямом вызове субагента-исполнителя (Maker) через `invoke_subagent` Main Agent по-прежнему не выставляет `schedule`-таймеры, но запускает тихий фоновый процесс `mpm-live-watch.py` (`WaitMsBeforeAsync=500`, `--parent-transcript ... --follow-children`, коды `10..19`), мгновенно завершая его через `manage_task(kill)` по получении `send_message`.
- **Код выхода `19: NO_WRITE_TILT` в `mpm-live-watch.py`**: перехватывает тильт и потерю продуктивности субагентов, когда агент совершает `>=35` инструментальных ходов без единой модификации файлов на диске (бесконечный холостой серфинг по коду), вызывая быстрый `1–2 с` Reactive Wakeup для своевременного вмешательства оркестратора.
- **Делегирование пост-аудитного деплоя (`Deploy/Verify Runner`, `🟡`)**: долгие операции сборки и выкатки (`docker build`, Cloud Build, `kubectl rollout`, многоминутная живая верификация `>30–60 с`) после вердикта `APPROVE` делегируются выделенному субагенту (`Deploy/Verify Runner`) либо ведутся в `teamwork`, исключая 30-минутное блокирование корневого диалога Main Agent.
- **Запрет создания и редиректа файлов в репозиторий для `code-critic` (`🔴`)**: субагенту-ревьюеру категорически запрещено перенаправлять вывод команд в файлы рабочего дерева через shell (`git show ... > foo_HEAD.rs`, `>`, `tee` в репо запрещены). Разрешено использовать только вывод `git diff` в `stdout` или нативный инструмент `read_file` (`/tmp/` допускается лишь в исключительных случаях).

### 24. Облегчённый гайд по траблшутингу продакшн-инцидентов (Collector -> Validator/Analyst -> Strong Reviewer, v2.7.0, 🔴)
Обеспечивает строгое разделение между сбором наблюдаемых фактов рантайма, поиском первопричины и адверсарной верификацией при расследовании сбоев продакшена (`03` §5), предотвращая ковровое чтение кодовой базы и бесконечные циклы переисследования:
- **Облегчённый последовательный флоу**: отделяет диагностику живых инцидентов от тяжёлых R&D-исследований (`03` §4) и кодовой разработки (`01`/`02`), фиксируя факты в `<appDataDir>/scratch/<slug>/evidence.md`.
- **Этап 1: `Data Collector` (только сбор живых фактов, Read-Only)**: собирает логи подов, статус/рестарты K8s, строки БД и версии конфигов. Воркеру категорически **запрещено ковровое чтение исходников** (`read_file` допускается максимум для 1–2 точечных проверок схем, отсутствующих в `knowledge_refs`) и порождение собственных дочерних воркеров.
- **Этап 2: `Data Validator & Root-Cause Analyst` (`<frontier-model> (Medium)`)**:
  * **Шлюз A (Полнота и корректность данных)**: валидирует собранные логи/метрики на достаточность выборки; при нехватке данных возвращает Оркестратору структурированный список `missing_queries` для точечного перезапуска `Collector` (**максимум 2 итерации добора**; без спавна неконтролируемых внуков).
  * **Шлюз B (Поиск первопричины и плана)**: только после подтверждения полноты фактов переходит к коду, выполняя точечные чтения по протоколу `Grep-Before-Read` исключительно по зацепкам из `evidence.md` (стектрейсы, имена обработчиков, ключи) без слепого перебора файлов.
- **Этап 3: `Strong Reviewer / Verifier` (`<frontier-model> (High)`, контекстно-изолированный)**: получает только исходный запрос пользователя, факт-файл `evidence.md`, процитированные строки кода и итоговый отчёт/план Аналитика (без его черновых догадок и отброшенных гипотез); проверяет точность фактов, альтернативные причины и инварианты продакшена, вынося вердикт `APPROVE` или `BLOCK` (правки кода после утверждения отчёта идут уже в стандартный цикл `Maker -> Code Critic`, а выкатки инфры и миграции БД — в Треки 4 и 5 `kit-orchestration`).

### 25. Скилл `kit-orchestration` (Треки 4–6), матрица риска `S1`/`S2`, отвод 1–3 файлов и эхо `Swarm UI` (`v2.8.0`, `🔴`)
Переносит развёрнутые плейбуки из всегда загруженных правил в скилл прогрессивного раскрытия, усиливает защиту чувствительных задач и устраняет слепые зоны `/swarm` и `teamwork`:
- **Сжатие правил ниже лимита `24,000 B` (Progressive Disclosure)**: тяжёлые регламенты Треков 4–6, `teamwork` и `/swarm` вынесены из `01-orchestration.md` в скилл [`skills/kit-orchestration/`](ru/skills/kit-orchestration/SKILL.md), сократив размер `ru/rules/01` (`23.8 KB -> 15.7 KB`), `ru/rules/02` (`23.0 KB -> 16.7 KB`) и `ru/rules/03` (`20.1 KB -> 13.3 KB`) далеко от жёсткого потолка Antigravity в `24,000` байт.
- **3 новых дискретных трека (`Треки 4–6` в `kit-orchestration`)**:
  1. *Трек 4 (Деплой и инфра-роллаут)*: **`Pre-Flight Checker`** (`<frontier-model> (High)`) валидирует красные линии, снимает живой снимок реплик/тегов и фиксирует `rollback_cmd` в `rollout_plan.md` -> **Шлюз подтверждения Prod** -> **`Deploy Runner`** (`<fast-workhorse-model> (High)`, строгий запрет импровизации: стоп и эскалация в `<frontier-model> (High)` при любом сбое) -> **`Post-Deploy Verifier`** (`<frontier-model> (High)`).
  2. *Трек 5 (Данные, схемы и стейтфул-миграции)*: **`Impact & Invariant Analyst`** -> **`Migration Maker + Dry-Run`** (строго на `<frontier-model> (High)`, **без лазейки для `workhorse` на неэфемерные бэкфиллы!** + пред-мутационный снимок/бэкап + подтверждение Prod) -> **`DBA / Parity Critic`** (`<frontier-model> (High)`, блокировки, откат, `tenantId`, паритет `Batch == Streaming`, защита от lookahead-подглядывания, `s` vs `ms`).
  3. *Трек 6 (Глубокая кросс-репо / транскрипт-форензика)*: **`Index Surveyor`** (`<fast-workhorse-model> (High)`, строго `rg`/`grep`/`find` без полного `read_file` многомегабайтных логов + обязательная редакция секретов и ПДн -> `search_targets.json`) -> **`Partitioned Analysts`** (`<frontier-model> (Medium)`) -> **`Synthesizer & Verifier`** (`<frontier-model> (High)`).
- **Унифицированная матрица чувствительных доменов `S1` + эскалатор `S2` (`02` §4, `🔴`)**: 6 доменов `S1` (конкурентность/локи, auth/крипто/тенанты, финансовая/торговая риск-математика и lookahead-проверки, DDL/бэкфиллы/K8s, внешние необратимые побочные эффекты вроде SMTP/Mailgun/биржевых ордеров, мета-гарды/хуки) безусловно требуют **`<frontier-model> (High)`** без понижения в `T1`/`T2`; односторонний эскалатор `S2` поднимает минимум при совпадении ключевых слов, но **никогда** не разрешает понижать обработчики до `T1` при нуле совпадений (защита от багов пропуска).
- **Лимиты запросов и редакция секретов в `Data Collector` (`03` §5, `🔴`)**: Этап 1 траблшутинга прод-инцидентов обязан ставить `LIMIT` (`<=50–200` строк) и узкое временное окно на все запросы БД/логов, а также редактировать секреты/ПДн до записи в `evidence.md`.
- **Отвод 1–3 файлов от `teamwork` + обязательный `Echo open_board` в `/swarm` (`🔴`)**: встроенный граф `TypeName="teamwork"` жёстко фиксирован платформой (доступен только `[skip-interview]`), поэтому детерминированные правки 1–3 файлов направляются в Режим 3 `invoke_subagent` или `/swarm`. В активном `/swarm` координатор обязан загрузить `swarm_pane` (`plan.json`) и выводить точный `open_board` **отдельной строкой** при запуске Wave 1, каждом переходе фаз и статус-ответах.
- **Усиление `Wiki Analyst` (`flash -> pro`)**: фоновый воркфлоу `kit-wiki-sync` использует `pro` для `Wiki Analyst`, предотвращая ложные `NO_OP` после сложных архитектурных изменений.

### 26. Библиотека пре-тюнинга ролей (`/kit-roles`), агенты с маской инструментов и глубокие стековые/PM/QA-пакеты (`v2.9.0`, `🔴`)
Устраняет холодный дрейф типовых субагентов во всех 3 движках и переносит глубокие инженерные, продуктовые, защитные и UX-эвристики в режим по требованию без нагрузки на 24-килобайтный бюджет правил:
- **Двухуровневая архитектура пре-тюнинга с учётом движков (`/kit-roles`)**:
  * *Уровень 1 — 15 переносимых пресетов ролей (`skills/kit-roles/references/*.md`)*: поскольку `teamwork` и нативный `/swarm` не принимают `TypeName`, `agents/*.md` и `define_subagent`, оркестраторы внедряют компактный стартовый контракт `role_preset:` (`Архетип и уровень`, `Якоря первого шага`, `Границы допустимого`, `Чек-лист эвристик`, `Планка качества`, `Формат вывода`) во **все 3 движка** (`DISPATCH.md`, `swarm{add}` `brief` и HSDF-промпты `invoke_subagent`).
  * *Уровень 2 — Встроенные агенты с маской инструментов и рецепты `define_subagent`*: к `code-critic.md` добавлены **3 read-only проверяющих** — [`ru/agents/incident-verifier.md`](ru/agents/incident-verifier.md) (`5.8 KB`, верификатор инцидентов Этапа 3 / Трека 6), [`ru/agents/security-auditor.md`](ru/agents/security-auditor.md) (`5.6 KB`, аудитор OWASP/STRIDE/изоляции тенантов/цепочки поставок) и [`ru/agents/business-critic.md`](ru/agents/business-critic.md) (`11.4 KB`, 5-шлюзовый ревьюер рынка/стратегии/финансов), каждый с жёстким набором `[read_file, run_command, manage_task, send_message]` без `edit_file`/`write_file` и с запретом записи в репозиторий — плюс рецепты `define_subagent(..., EnableSubagentTools=false)` для `incident-collector`, `index-surveyor`, `deploy-runner` и `spec-architect`.
- **15 калиброванных пресетов ролей**: `spec-architect`, `code-researcher`, `incident-collector`, `incident-verifier`, `infra-deployer`, `deploy-verifier`, `dba-parity-critic`, `security-auditor`, `qa-user-tester`, `#10` `public-surface-sync` (`v2.11.0`, см. §28), `#11` `market-researcher`, `#12` `finance-modeler`, `#13` `business-critic` (`v3.1.0`, см. §32), а также `#14` `gtm-growth-strategist` и `#15` `client-success-lead` (`v3.2.0`, см. §33).
- **Глубокие стековые пакеты (`skills/kit-architecture/references/stack-deep-dives.md`)**: объединяют базовые инженерные привычки (`git log --oneline -5`, отчёт Search-Before-Implement, Enum/константы вместо магических строк, Fail-Fast валидация на входе с сохранением порогов `02` §1.3 `400/600` LOC), Python (дерево DI/SOA vs лёгкий скрипт `<200` LOC, `asyncio`-таймауты, Pydantic v2), Rust (MSRV по самой требовательной транзитивной зависимости, `tokio`, 4-командная планка `cargo check && cargo clippy --all-targets -- -D warnings && cargo test && cargo fmt --check`), TypeScript/React/Next (ноль `any`, Zod/TypeBox/Valibot, защита от watch-режима, хуки/CWV), Go (потребительские интерфейсы 1–3 методов, `context.Context`, `go test -race`) и безопасный пошаговый рефакторинг (`<=200` LOC + `git` пре-чекпоинт + дельта `Added/Removed/Net` LOC).

### 27. Единый сессионный вотчдог `mpm-live-watch v2.10.0`, коды `10..20`, безопасный `mktemp -d` и протокол `JUSTIFICATION_CHECK` (`v2.10.0 / v2.11.1 / v2.12.1`, `🔴`)
Закрывает слепые зоны реальных многоминутных циклов перезаписи и дрейфа субагентов, устраняет ложные срабатывания парсера и предотвращает потерю наблюдателей после компактации контекста:
- **7 инженерных исправлений в модульных скриптах (`mpm-live-watch.py`, `watch_helpers.py`, `guard_common.py`, `shell_tokens.py`, `tmpdir_guard.py`, `mktemp_guard.py`, `shell_guard.py`, `destructive-cmd-guard.py` — строго `<550` LOC на модуль)**:
  1. **Единый декодер `_decode_arg`**: `transcript.jsonl` сериализует аргументы тулов как JSON-строки (`'"kill"'`, `'["uuid"]'`, `'"/path"'`, `'"cmd"'`). Декодер корректно распаковывает `manage_task` (`Action`, `TaskId`), `manage_subagents` (`Action`, `ConversationIds`), `read_file`/`write_file`/`edit_file` (`Path`) и `run_command` (`CommandLine`), возвращая реальную обработку `manage_task(kill)` и корректный разбор команд.
  2. **UUID-изоляция `18: ORPHANED_CHILD_TASKS` и вывод убитых детей**: вместо хрупкой FIFO-очереди применяются 3 ортогональных инварианта — разбор собственного `conv_id` из пути транскрипта (отсев чужих `<uuid>/task-...`), проверка `status in (None, "RUNNING")` с якорем начала строки и фильтрация заголовков `GENERIC` (`"Showing lines "`, `"Partial read ("`, `"Command exited with code"`, `"Command output:"`). Дополнительно родительский вотчдог (`is_parent=True`) декодирует `manage_subagents(kill)` и выводит убитых воркеров из памяти и чекпоинта.
  3. **Новый код `20: WRITE_REWRITE_LOOP` (`write_file` vs `edit_file`)**: отлавливает зацикливание, когда агент `>=3` раз перезаписывает целиком один и тот же путь через `write_file` в скользящем окне (`--rewrite-window 12` ходов / `900s`) в паре с `>=2` сбоями пост-проверок (`ruff`/`mypy`/`pytest`/`cargo` `exit != 0`) или осцилляцией размера на диске (**никогда не наказывая** нормальные инкрементальные правки `edit_file` в цикле TDD и измеряя размер файла по диску/выводу `wc -l`, а не по обрезанному `2,072 B` `Content` в `transcript.jsonl`).
  4. **Скользящий `12: ERROR_LOOP` сквозь границы ходов**: классифицирует `status == "ERROR"`, `ERROR_SUBSTRINGS` и `GENERIC` `Command exited with code [1-9]` в нормализованный `error_class` (`SyntaxError`, `mypy:<file>`, `ruff:<code>`, `pytest:fail`, `cargo:err`, `exit:<code>:<sig>`), обновляя счётчик **только** на результатах тулов (не сбрасывая на `PLANNER_RESPONSE`, `SYSTEM_MESSAGE` и `update_focus`). Скользящее окно (`--error-window 10`, `--same-error-cap 3`, `--any-error-cap 4`) ловит `>=3` однотипных сбоя даже между чтениями.
  5. **Гибридный `19: NO_WRITE_TILT`, флаг `--deliverable` и чекпоинт `--checkpoint` / `--after-epoch`**: сочетает лимит ходов без записи и настенное время (`--no-write-sec`: `900s` для Maker или `480s` / `18` ходов с `--deliverable <path>` для `Collector`/`Analyst` вместо ослепления `--read-tilt 999`) при `--min-no-write-turns 8`. Чекпоинт `--checkpoint <watch-state.json>` сохраняет смещения байт детей, `last_extend_epoch`, `extension_count` и список завершённых детей, а `--after-epoch <ts>` гарантирует, что после `EXTEND` счётчики сбрасываются от момента продления без повторного реплея старых строк транскрипта.
  6. **Безопасная внутрикомандная очистка `mktemp -d` (`11: DANGEROUS_COMMAND`)**: `CommandLine` декодируется через `_decode_arg` **до** вызова общего `parse_shell_statements` (`shell_guard.py` + `shell_tokens.py` + `tmpdir_guard.py` + `mktemp_guard.py` + `guard_common.py`), а строгий разбор разрешает `rm -rf "$VAR"` / `"$VAR/..."`, только если `VAR` ранее в той же цепочке привязана к `$(mktemp -d ...)` в безопасном `/tmp`/`scratch` без последующего переприсваивания, `-p <repo>`/`TMPDIR=<repo>`, `..` и `${VAR:-/}` (сохраняя `force_ask` на `rm -rf $TMPDIR/*`). Усилено в `v2.11.1` (резолвинг `${TMPDIR:-/tmp}` и паритет кавычек heredoc) и в `v2.12.1` (сохранение непостоянных инлайн-самоприсваиваний `VAR="$VAR"` и отслеживание литеральных подкаталогов системного `/tmp` с блокировкой удаления корня temp).
  7. **Устойчивость к несогласованности контрактов**: в `02` / `swarm-and-teamwork.md` закреплено, что любой условно допустимый вспомогательный модуль из текста задачи обязан явно включаться в `scope_allowlist`.
- **Двунаправленный протокол верификации дрейфа (`JUSTIFICATION_CHECK`)**:
  * **Жёсткие коды (`10, 11, 14, 15, 16, 17, 18`)**: аудит последних 5 строк транскрипта -> немедленный `manage_subagents(kill)` и `mpm-git-guard.py restore`.
  * **Мягкие коды (`12, 13, 19, 20`)**: оркестратор отправляет 1-ходовой `send_message` **`JUSTIFICATION_CHECK`** (требует ответ `<=5` строк с остатком до цели/шлюзов, обоснованием доп. файлов/перезаписей `write_file` или пробелом в `scope_allowlist` и жёстким ETA `<=8` ходов / `<=6` мин — **0 новых чтений/правок/команд**). Оценив ответ и 5 шагов: **`EXTEND`** (строго 1 раз на воркера: обновить `scope_allowlist` + перезапустить `--checkpoint <state.json> --after-epoch <now> --no-write-turns +10 --no-write-sec +480`) ИЛИ **`HALT`** (вода, повтор провала, уже найденный ответ или 2-й алерт -> `kill` + чистый `PROMOTE_MAKER` / перенарезка).
- **Единый сессионный вотчдог и гейт `manage_task(list)` в Mode 3**:
  * Вместе с первым `invoke_subagent` запускается **один** сессионный наблюдатель `--parent-transcript <self.jsonl> --follow-children --checkpoint <scratch>/watch-state.json` (ловит и будущих повышенных Maker), а перед сном после каждого спавна/промоута в Mode 3 оркестратор обязан проверить его наличие через `manage_task(list)` *(усилено в `v4.0.0` AST-гардом инлайн-Python и порогом `--max-errors 3`; сейчас покрыто **`232+` проходящими Python-тестами** в `tests/`)*.

### 28. Условная синхронная фаза `Post-APPROVE Public Surface Sync` и `Zero-Waste Skip Gate` (`v2.11.0`, `🟡`)
Устраняет расхождение между принятым кодом и публичными API-спеками, CLI-справкой, онбордингом и локалями (в том числе оставленными нетронутыми парными поверхностями), не тратя ни одного лишнего токена на чисто внутренних задачах:
- **Пресет #10 [`public-surface-sync.md`](ru/skills/kit-roles/references/public-surface-sync.md) + поле `external_surfaces:` в `/kit-bootstrap`**: шаблон `GEMINI.md` автоматически получает поле `external_surfaces:` (`api: <openapi/swagger/proto/gateway-доки> | user_docs: <CLI help/онбординг/i18n/README>` либо `none` при авто-детекте).
- **Шлюз мгновенного пропуска (`Zero-Waste Skip Gate`, `🔴`)**: срабатывает **до** запуска субагента (`0` субагентов, `0` лишних токенов), если в `GEMINI.md` задано `external_surfaces: none`, в проекте нет публичных API/доков либо принятый `git diff` чисто внутренний.
- **Синхронное выполнение строго после `code-critic APPROVE`**:
  * На базовом ревью кода `code-critic` не блокирует из-за отложенной внешней документации (если ТЗ не требовало обновить её в Wave 1).
  * При срабатывании воркер (`<fast-workhorse-model> (High)`, эскалация на `<frontier-model> (High)` при `S1` смене публичных контрактов/auth) правит **только** модули `external_surfaces:` (проверяя нетронутые парные поверхности), не меняет бизнес-логику ядра, гоняет проверки схем/линта и проходит мини-аудит `code-critic` **до** финального локального коммита.
- **Отличие от асинхронного `/kit-wiki-sync`**: `Post-APPROVE Public Surface Sync` выполняется **синхронно до коммита** и синхронизирует внешние артефакты (`external_surfaces:`), тогда как `/kit-wiki-sync` запускается **асинхронно после приёмки/коммита** (`WaitMsBeforeAsync=0`) и обновляет внутреннюю базу знаний `.agents/knowledge/`.

### 29. Детерминированный `Stop`-хук координатора `/swarm`, порядок `Tool-First open_board`, ротация контекста и проактивная уборка (`v2.12.0 – v2.12.2`)
Устраняет молчаливые зависания координатора `/swarm` из-за пропущенных вызовов `swarm(add)`/`swarm_wait` в длинном контексте или после компактации при нулевых затратах токенов на чистых ходах:
- **Детерминированный `Stop`-хук `/swarm` и `Visible Self-Check` (`hooks.json` -> `scripts/swarm-stop-guard.py` + `scripts/stop_guard_checks.py`)**: срабатывает при `terminationReason == "NO_TOOL_CALL"`, когда `fullyIdle == true` и `continuationActive == false`. Разбирает `.system_generated/swarm/{swarm,members}.json` и выделяет последний объединённый логический ход из `transcript_full.jsonl` (с фоллбэком на `transcriptPath`), строго ограничивая проверки затыков `/swarm` координатором (`swarm_id == conversationId` или участник `coordinator` — никогда не срабатывает в диалогах воркеров), принуждая к закрывающему разбору/делегированию/эскалации при незакрытых пунктах `ACTION_REQUIRED`/`BLOCKED` в `Visible Self-Check` (`max_retries=1`), отлавливая не-`/swarm` `dangling_question` и безопасно пропуская чистые ходы, Q&A, итоги или повреждённый JSON.
- **Исключения без ложных срабатываний на Q&A и итоги**: перед поиском `?` вырезает fenced/inline блоки кода, markdown-ссылки (`[...](...)`) и URL `sidecar://`/`http(s)://`/`file://` (чтобы `?auto_open=false` в `open_board` не маскировал реальный затык), распознаёт явные RU/EN фразы уточнения (`Подскажите`, `Уточните`, `Выберите`, `Подтвердите`, `Please confirm`, `Which option`, `Should I proceed`, `Let me know`) даже при `!` в конце, и всегда пропускает чистые финальные итоги `open_board` и подтверждения фоновых воркфлоу.
- **Ветвление по состоянию воркеров и приоритет (`last_launch_pos > last_done_pos`)**:
  * **Ветка A (`0` активных не-monitor/не-narrator воркеров)**: возвращает `{"decision": "continue", "reason": ...}`, если выполнено `0` тулов делегирования/ожидания и очищенный текст содержит активную фразу запуска/передачи *после* любых ретроспективных маркеров завершения (`last_launch_pos > last_done_pos`).
  * **Ветка B (`>0` активных воркеров)**: возвращает `{"decision": "continue", "reason": ...}`, если вызывался `read_board` без `swarm_wait`/тулов делегирования, а очищенный текст выражает продолжающееся ожидание (`переходим к ...`, `ждём завершения ...`, `moving to next wave`, `waiting on ...`), заставляя координатора взвести `swarm_wait`.
- **Усиление правил (`01-orchestration.md` + `kit-orchestration`)**: закрепляет порядок **Tool-First `open_board`** (`swarm(add)`/`swarm(model)`/`post_message` + `swarm_wait` в молчаливом шаге тулов ДО текста запуска + `open_board`), описывает нативный `swarm_monitor` как дополнительный эшелон защиты активных волн (с учётом окна засыпания `~15m`) и задаёт `🟡` порог ротации и эскалации `/swarm` (`>150K` токенов контекста, `~250–300` шагов или после компактации -> `/kit-handoff pause` + новый чат или `/compact` + координатор `<frontier-model> (High)`).
- **Проактивная по-волновая уборка субагентов и вложенная видимость в `teamwork` (`v2.12.2`)**: устраняет обрезку `<CONTEXT_SUMMARY>` и UI-списка Subagents в Antigravity около `~20` записей и непрозрачность тишины `Sentinel` в `waiting_for_dependents` за счёт немедленной уборки отработавших не-rework субагентов через `manage_subagents(kill)` сразу после каждой волны/шлюза (и до `PROMOTE_MAKER`, плюс зачистки старых `idle`/`unspecified` при достижении `>= 10–15` записей), оставляя в живых ТОЛЬКО активных `running` воркеров или паузу под `WARM_FIX` и **никогда** не убивая активный `Sentinel` в `teamwork` с работающими внуками. Требует от `Sentinel`/`teamwork_orchestrator` выводить прямые ссылки `[Role](conversation://<child-id>)` на активных листовых воркеров/`code-critic`, предписывает при статус-запросах во время тишины `Sentinel` в `waiting_for_dependents` инспектировать транскрипты потомков (`[Leaf Role](conversation://<id>)` + таймстамп последнего шага) и рекомендует нативный `/swarm` (`open_board`), когда важна живая UI-видимость параллельных воркеров.

### 30. Глубокий первичный онбординг БЗ и обязательная двухраундовая проверка (`/kit-bootstrap --deep-kb` и `/kit-wiki-sync --init`) (`v2.13.0 – v2.14.0`)
Решает проблему холодного онбординга крупных существующих кодовых баз с нулевой предыдущей документацией или памятью ИИ с помощью структурированного мультиагентного пайплайна, **адаптивного шлюза подтверждения с владельцем домена**, **обязательного двухраундового шлюза проверки фактов и слепого понимания** и **пост-`APPROVE` человекочитаемых документов**:
- **Фазы 0–2 — Обзор и ограниченный анализ срезов**:
  1. *Фаза 0 (Каркас и Git-топология)*: разворачивает `--full`/`--migrate` при отсутствии и фиксирует `.git`-топологию (`mpm-git-guard snapshot` или `Workspace="share"` vs `"inherit"` в зонтичных мультирепо).
  2. *Фаза 1 (`Index Surveyor`, `flash High`)*: выполняет строго ограниченное обнаружение через `rg`/манифесты (без многомегабайтных чтений) и формирует очищенный от секретов `kb_map.json` с `3–8` непересекающимися срезами подсистем.
  3. *Фаза 2 (Параллельные `Code Researchers`, `<=60%` CPU/RAM)*: анализирует срезы (`S1`-критичные срезы залочены на `pro High`) по `Read-Once` без прерываний пользователя во время скана, логируя неразрешимые вопросы в `## UNRESOLVED_AMBIGUITIES` (`DEAD_VS_LIVE`, `UNDOCUMENTED_WHY`, `EXTERNAL_CONTRACT`, `OWNERSHIP_BOUNDARY`) внутри `slice_<k>.md` с последующей по-волновой уборкой воркеров.
- **Фаза 2.5 — Адаптивный шлюз подтверждения с владельцем домена (`v2.14.0`)**:
  * Дедуплицирует `## UNRESOLVED_AMBIGUITIES` по всем срезам Волны 1 до записи `KB Editor`: **тихо пропускает (`0` вопросов)** при общей уверенности `>= 90%` либо выводит **1 пакетный чекпоинт подтверждения (`2–5` пунктов)** при пробелах `< 90%`.
  * Подтверждённые ответы помечаются в `.agents/knowledge/` тегом **`[Verified by Owner YYYY-MM-DD]`** (учитываются в Раунде 1, если не противоречат живому коду; в Раунде 2 допустимо `<=1` уточняющее обращение при отсутствии внешнего контекста).
- **Фазы 3–4 — Иерархический синтез и обязательная двухраундовая проверка (`Zero-Fix-On-Audit`, `🔴`)**:
  1. *Фаза 3 (`KB Editor`)*: синтезирует `.agents/knowledge/{architecture/,services/,00-INDEX.md,memories.md}` (`<24 KB` на файл, 5-секционная FIFO-память `memories.md <=4 KB`, матрица хронологического авторитета) и очищает `GEMINI.md` (`0` YAML-фронтматтера, `0` дублирования правил ядра).
  2. *Раунд 1 (`Fact Critic`, `code-critic` `pro High` против живого кода)*: непредвзятая проверка цитированных путей, символов, портов, команд, арбитраж `[Verified by Owner]`, 100% покрытие срезов, лимиты `<24 KB`/`<=4 KB` и `secret-scan`. Любой `BLOCK` возвращается строго в `KB Editor` (`pro High`) до `APPROVE`.
  3. *Раунд 2 (`Cold-Start Reader` + `Comprehension Assessor`)*: запускает **строго завязанного вслепую `Cold-Start Reader` (`flash Medium`)**, читающего ТОЛЬКО `GEMINI.md`/правила/БЗ (без доступа к коду, тестам, инфре, `git log` и `<scratch>/`), для ответа на 5 сквозных вопросов. `Comprehension Assessor` (`code-critic` `pro High`) оценивает соблюдение «слепоты» и точность ментальной модели против живого кода; при `BLOCK` (`UNDERSTANDING_GAP`) заражённый Reader немедленно убивается, уточнения (`+ <=1` опциональное уточнение у владельца) идут в `KB Editor` (`pro High`) -> Раунд 1 дельта-аудит -> **новый чистый Reader**, пока **оба раунда не выдадут `APPROVE`**.
- **Фаза 5 — Два пост-`APPROVE` человекочитаемых документа (`v2.14.0`)**:
  * **Жёсткий шлюз**: запускается строго **ПОСЛЕ получения `APPROVE` от ОБОИХ раундов (1 и 2)** через `KB Editor` (`Zero-Fix-On-Audit`), создавая два итоговых документа со штампом `> Generated from verified KB: YYYY-MM-DD`, регистрацией в `00-INDEX.md` и лимитом **`<24,000 B`** каждый:
    - **`.agents/knowledge/BRIEF.md`** *(Executive & Architecture Brief)*: суть домена, карта подсистем (live vs legacy), основной стек и паттерны, главные Red Lines и канонические команды запуска/тестов/деплоя.
    - **`.agents/knowledge/DEEP-DIVE.md`** *(Послойный системный гайд)*: типы сервисов и точки входа, слой данных/состояния, внешние интеграции, сквозные E2E-потоки и эксплуатационные нюансы.
  * Финальный отчёт пользователю **начинается со ссылок на `BRIEF.md`, `DEEP-DIVE.md` и `00-INDEX.md`**, а не со свалки сырых файлов БЗ. *(См. [§1.1](#11-глубокий-онбординг-проекта-и-верифицированная-база-знаний-kit-bootstrap---deep-kb--kit-wiki-sync---init) с визуальной диаграммой пайплайна и конкретными примерами.)*

### 31. Органический `/kit-brainstorm` (авто-триггер), шлюз визуальной критики, `Goldfish Pass` для доков, пре-чек зависимостей, `Hypothesis Ledger` и `Pre-Push Changelog Gate` (`v3.0.0`)
Расширяет предкодовое проектирование, UI/UX-верификацию, аудит публичной документации, контракты API/цепочки поставок, релизную дисциплину и анти-цикличную форензику исключительно нативными примитивами Antigravity:
1. **Органическая авто-активация `/kit-brainstorm` и 4-этапная генерация (`rules/00`, `rules/01`, `spec-architect`, `skills/kit-brainstorm/SKILL.md`)**: автоматически запускает `/kit-brainstorm` через `Organic Ideation Gate` при архитектурной неопределённости, конкурирующих вариантах или уверенности `<90%` (в дополнение к ручному вызову). **Фаза 1 (*Elephant* — дивергенция)** формирует `>=3` принципиально различных варианта (Консервативный / Сбалансированный / Смелый) + матрицу компромиссов с учётом ограничений `S1`/`S2` -> **Фаза 2 (*Goldfish* — свежий взгляд)** запускает изолированного от истории диалога критика (`research` / `code-critic`) на поиск слепых пятен, пропущенных состояний и YAGNI (с опциональным интерактивным прототипом **`generative_ui`**) -> **Фаза 3 (Адаптивный шлюз владельца)** пропускается молча при `>=90%` ясности для обратимых решений или выводит один пакетный `ask_question` (`2–4` пункта) -> **Фаза 4 (Конвергенция)** оформляет **3-Gate Nygard ADR**, **интерактивный макет `generative_ui`** или **Contract-First HSDF/`DISPATCH`-бриф** (`Zero Premature Implementation`).
2. **Шлюз визуального и дизайн-критики (`rules/28-domain-frontend-ui.md` + `skills/kit-roles/references/qa-user-tester.md`)**: обязывает реализовать и проверить **4 состояния UI** (`empty`, `loading`, `error`, `overflow`/длинные строки), вписывание на **3 вьюпортах** (`document.documentElement.scrollWidth <= window.innerWidth` для Desktop `1920x1080`, Tablet `768x1024`, Mobile `375x667`), контрастность WCAG (`>=4.5:1` основной текст, `>=3:1` крупный текст и элементы), видимый `:focus-visible`, чёткую иерархию главной CTA, отсутствие `CLS`-скачков, первичное прототипирование через **`generative_ui`** и живую проверку встроенным субагентом **`browser`** с доказательствами в `BROWSER_HOST_FACTS` (без внешнего SaaS).
3. **Свежий взгляд на документацию (`Goldfish Pass` в `skills/kit-roles/references/public-surface-sync.md`)**: после синхронизации `api:`, `user_docs:`, `README` или CLI `--help` запускает аудит с нулевым предварительным контекстом, доказывающий, что внешний пользователь сможет выполнить (1) аутентификацию/права, (2) настройку/переменные окружения, (3) точные команды/запросы/флаги и (4) обработку ошибок и восстановление, опираясь **только** на обновлённую документацию.
4. **Матрица негативных API-контрактов и пре-чек цепочки поставок (`rules/20` + `rules/02` + `security-auditor`)**:
   - *Матрица негативных API-контрактов (`rules/20`)*: каждый HTTP/RPC-обработчик обязан проверять детерминированный отказ при `0` частичных мутациях состояния для `400`/`422` (невалидный ввод), `401`/`403` (аутентификация/права/IDOR), `404` (отсутствие/soft-delete), `409` (повтор `Idempotency-Key`/устаревший ETag) и `408`/`429`/`504` (таймаут/rate-limit).
   - *Пре-чек зависимостей, lockfile и негативных контрактов (`rules/02` §2.1 #5 + `agents/security-auditor.md` + `references/security-auditor.md`)*: до передачи Checker требуются паритет версий/хешей в lockfile, проверка на typosquatting/slopsquatting, аудит хуков установки (`preinstall`/`postinstall`/`setup.py` `cmdclass`/`build.rs`), запрет прямого импорта транзитивных внутренностей и CVE-аудит (`pip-audit` / `npm audit` / `cargo audit` / `govulncheck`).
5. **Журнал гипотез и матрица сравнения (`rules/03` §6 + `incident-verifier`)**: для `>=2` кандидатов обязательна доказательная матрица сравнения (`Option / Candidate | Criteria | Raw Evidence Source | Confidence`), сквозной **Hypothesis Ledger** (`CONFIRMED | FALSIFIED | INCONCLUSIVE`) и **`🔴` правило невоскрешения (`Non-Resurrection Rule`)**, контролируемое `incident-verifier`: запрещено возвращать `FALSIFIED`-гипотезу без новых опровергающих данных.
6. **`Pre-Push Changelog Gate` (`rules/00`)**: детерминированный предпушевый контроль релизной документации — каждый минорный (`MINOR`, `x.Y.0`) или мажорный (`MAJOR`, `X.0.0`) релиз обязан обновить секции Changelog в `README.md`, `README.ru.md` и `ru/README.md` (единичные багфиксы и `PATCH`-релизы `x.y.Z` при `Z > 0` исключаются).

### 32. Набор для исследования рынка, стратегии и детерминированного финмоделирования (`v3.1.0`)
Расширяет `agy-mpm-kit` за пределы разработки ПО на доказательные исследования рынка, бизнес-планирование и `S1`-усиленное финансовое моделирование с **`0` стартовых токенов тела правила** (`rules/30` использует `trigger: model_decision`):
1. **Протокол бизнес-строгости ([`ru/rules/30-domain-business-rigor.md`](ru/rules/30-domain-business-rigor.md), `trigger: model_decision`, `8,424 B` RU / `4,838 B` EN)**: закрепляет теги провенанса `[VERIFIED]` / `[ESTIMATED]` / `[ASSUMED]` (`UNKNOWN — requires validation` при отсутствии опоры), пометку устаревших данных (`>12 мес.` SaaS, `>24 мес.` макро), запрет воскрешения `FALSIFIED` в `Hypothesis Ledger` (`03` §6), редакцию ПДн и `.agents/rules/11-*`, дисклеймер `NON-BINDING PROPOSAL` для цен/SLA и обязательную эскалацию `S1` `<frontier-model> (High)`.
2. **Детерминированный финкалькулятор CLI ([`scripts/business_calc.py`](scripts/business_calc.py), `379` LOC на чистом Python >=3.8 stdlib)**: полностью исключает расчёты в уме по трём подкомандам (`unit-economics` с **GM-скорректированной окупаемостью CAC** `CAC / (ARPU × GM)`, защитой `churn=0` через `ltv_horizon_months`, сложным годовым оттоком и 5-строчной матрицей чувствительности; `runway-pnl` на 1..36 месяцев для сценариев `bear`/`base`/`bull` с `break_even_month`, `runway_months`, `peak_funding_need` и `NDR`; `tam-sam-som` воронка снизу вверх + проверка расхождения `>25%` с top-down), отклоняя `NaN`/`Infinity` и нулевые знаменатели структурированным JSON-выводом ошибок.
3. **Скиллы по требованию (`/kit-research` и `/kit-strategy`)**:
   - [`ru/skills/kit-research/SKILL.md`](ru/skills/kit-research/SKILL.md) (`10,986 B` RU / `6,521 B` EN): авто-активируемый или ручной 5-фазный воркфлоу исследования рынка, конкурентов, цен и VoC с опциональными мостами без затрат (`Tavily`, `Firecrawl`, `Semrush`, `Notion`).
   - [`ru/skills/kit-strategy/SKILL.md`](ru/skills/kit-strategy/SKILL.md) (`10,226 B` RU / `6,589 B` EN): авто-активируемый или ручной Lean/BMC Canvas, JTBD, GTM/тарифы, OKR/North Star/AARRR, Pre-Mortem и `S1` 3-сценарное моделирование с опциональными мостами (`Stripe`, `Google Sheets`, `Looker`, `Databricks`).
4. **Агент `business-critic` с маской тулов и `15` пресетов ролей**: добавляет read-only [`ru/agents/business-critic.md`](ru/agents/business-critic.md) (`11,416 B` RU / `7,038 B` EN, `[read_file, run_command, manage_task, send_message]`, ноль `edit_file`/`write_file`, фильтр `>=80%`, независимая перепроверка `business_calc.py`) и пресеты `market-researcher.md`, `finance-modeler.md`, `business-critic.md`, а в `v3.2.0` — `gtm-growth-strategist.md` и `client-success-lead.md` (`15` пресетов в `/kit-roles`).

### 33. GTM (`/kit-gtm`), Клиентский успех и QBR (`/kit-clients`), Трек 7 и бизнес-`--deep-kb` (`v3.2.0`)
Замыкает полный коммерческий цикл от привлечения и воронки продаж до удержания аккаунтов, мультитрековой бизнес-оркестрации и онбординга бизнес-репозиториев с **`0` лишних токенов на старте**:
1. **Выход на рынок и воронка (`/kit-gtm`: [`ru/skills/kit-gtm/SKILL.md`](ru/skills/kit-gtm/SKILL.md), `11,892 B` RU / `7,150 B` EN + [`launch-and-channels.md`](ru/skills/kit-gtm/references/launch-and-channels.md))**: авто-активируемый или ручной 4-фазный GTM-воркфлоу: ICP/Anti-ICP и пирамида сообщений, скоринг каналов `ICE`/`RICE` с `Kill Thresholds`, детерминированный расчёт через `business_calc.py` (`unit-economics` с разделением blended и fully-loaded paid CAC + `tam-sam-som`), квалификация `MEDDPICC`/`BANT` (`Lead -> MQL -> SQL -> Closed-Won`), 4-недельный план запуска, редакция ПДн, пометки `NON-BINDING PROPOSAL` и обязательный шлюз `business-critic` + опциональные нулевые мосты (`Zoho CRM`, `Bigin`, `HubSpot`, `Canva`, `Google Docs`, `Google Sheets`).
2. **Клиентский успех, QBR и удержание (`/kit-clients`: [`ru/skills/kit-clients/SKILL.md`](ru/skills/kit-clients/SKILL.md), `11,919 B` RU / `7,357 B` EN + [`retention-and-qbr.md`](ru/skills/kit-clients/references/retention-and-qbr.md))**: авто-активируемый или ручной 4-фазный жизненный цикл клиента: онбординг 30/60/90 с `TTFV`, `Account Health Score` (`Green`/`Yellow`/`Red`), `business_calc.py` `runway-pnl` (`NDR` с раздельным учётом валового оттока и expansion), `Save-Play`, QBR с календарём `T-90`/`T-60`/`T-30`, `Scope-Guard` (`IN-SCOPE` vs платный `Change Order`), строгая защита ПДн/`.agents/rules/11-*` и обязательный шлюз `business-critic` + опциональные нулевые мосты (`Zoho CRM`, `Bigin`, `Atlassian Teamwork Graph CLI`, `Any.do`, `Google Docs`, `Google Sheets`).
3. **Трек 7 и 2 новых пресета `/kit-roles` ([`ru/skills/kit-orchestration/references/track-7-business.md`](ru/skills/kit-orchestration/references/track-7-business.md), `9,650 B` RU / `6,152 B` EN)**: объединяет `/kit-research -> /kit-strategy -> /kit-gtm -> /kit-clients` через `Wave 0` (единицы, конфиденциальность), `Wave 1` (параллельные специалисты с `S1`-блокировкой `<frontier-model> (High)` на `finance-modeler`, прайсинг и SLA) и `Wave 2` (`business-critic` `Zero-Fix-On-Audit`) плюс пресеты `gtm-growth-strategist.md` и `client-success-lead.md` (`15` пресетов в `/kit-roles`).
4. **Бизнес- и гибридный `--deep-kb` ([`ru/skills/kit-bootstrap/SKILL.md`](ru/skills/kit-bootstrap/SKILL.md))**: классифицирует `workspace_profile: code | hybrid | business-repo` по бизнес-/финансовым/GTM/клиентским корням, адаптирует срезы `--deep-kb` (`market-icp`, `pricing-unit-economics`, `gtm-funnel`, `client-ops-sla`) и дополняет Раунд 1 `Fact Critic` обязательной проверкой `mpm-py business_calc.py` / `business-critic` для `hybrid` и `business-repo`.

---

## 5. Диаграмма архитектуры и бюджет токенов

```mermaid
flowchart TD
    subgraph Tier1["Уровень 1: Глобальный плагин agy-mpm-core (~7.5K EN / ~9.3K RU стартовых токенов)"]
        A00["00-core-guardrails.md (always_on: приоритеты, верификация, Git/WIP, 3-Strike)"]
        A01["01-orchestration.md (always_on: 3 режима, отвод 1-3 ф., role_preset, Echo open_board, уборка Reap, mpm-live-watch 10..20, JUSTIFICATION_CHECK, 600s)"]
        M02["02-code-debug-and-critic.md (model_decision: Чистая арх., DRY, OOP/паттерны, 5 фаз, S1/S2 матрица)"]
        M03["03-analytical-forensics.md (model_decision: Visible Self-Check, T0 Breaker, Collector LIMIT/PII)"]
        M04["04-memory-knowledge-adr.md (model_decision: FIFO memories.md, 00-INDEX, ADR, Wiki Sync)"]
        M30["30-domain-business-rigor.md (model_decision: Провенанс, business_calc, ПДн/SLA, business-critic)"]
        G20["20..28-domain-*.md (glob: Тесты, Py, TS, K8s, БД, Go, Rust, JVM/.NET, UI - 0 ток. в простое)"]
        SK["Слэш-скиллы (11): /kit-brainstorm, /kit-bootstrap, /kit-research, /kit-strategy, /kit-gtm, /kit-clients, /kit-architecture, /kit-orchestration, /kit-roles, /kit-handoff, /kit-wiki-sync"]
        CC["Read-only субагенты (4): code-critic, incident-verifier, security-auditor, business-critic (0 записи в репо, фильтр >=80%)"]
    end

    subgraph Tier2["Уровень 2: Тонкий проектный адаптер репозитория (~0.5K-0.9K стартовых токенов)"]
        GM["GEMINI.md или AGENTS.md (Plain MD: карта репо, канонические команды, 3-5 Red Lines)"]
        R10["10-project-operations.md (model_decision: CI/CD, деплой, секреты, телеметрия)"]
        R11["11-project-confidentiality.md (Опциональный always_on: защита тенантов/облака/PII)"]
        KB[".agents/knowledge/ (memories.md <=4KB, 00-INDEX.md, active-tasks.md, postmortems.md)"]
        HO[".agents/handoffs/ и .agents/teamwork/ (В .gitignore: LATEST.md слепок + итерации)"]
    end

    subgraph Exec["Асимметричное исполнение и контур Promote-on-Review"]
        MA["Main Agent (T0 Inline <=3 файла / <20 LOC или неблокирующий оркестратор)"]
        MK["Субагент Maker (По умолчанию T1 flash_lite / T2 flash + шлюз Stage 3.5 lint/test)"]
        CR["Субагент Checker: code-critic (Всегда T3 pro High — аудит diff и рантайма без нарратива автора)"]
    end

    Tier1 --> MA
    Tier2 --> MA
    SK -. "Генерирует, аудирует и сверяет с Git" .-> Tier2
    MA -- "1. invoke_subagent (T1/T2 Maker)" --> MK
    MK -- "2. Сырой вывод тестов + Diff" --> MA
    MA -- "3. invoke_subagent (T3 Critic, без нарратива Maker)" --> CR
    CR -- "4. send_message (VERDICT + WARM_FIX | PROMOTE_MAKER)" --> MA
    MA -- "5a. Тёплый send_message (WARM_FIX) / 5b. Повышение +1/+2 уровня invoke_subagent (PROMOTE_MAKER)" --> MK
```

### Полная таблица файлов и бюджета токенов

Каждый файл правил в обеих редакциях (`EN` и `RU`) держится существенно ниже жёсткого лимита Antigravity (`24,000` байт на файл — не более `~22.4 KB` даже на кириллице в `RU`), а тяжёлые плейбуки и пресеты ролей вынесены в слэш-скиллы прогрессивного раскрытия (`0` токенов тела до вызова):

| Слой | Файл | Триггер | Размер на диске (RU) | Бюджет загрузки |
|---|---|---|---|---|
| **Ядро (Ур. 1)** | `rules/00-core-guardrails.md` | `always_on` | `13,253 B` (`13.3 KB`) | Загружен на старте |
| **Ядро (Ур. 1)** | `rules/01-orchestration.md` | `always_on` | `22,376 B` (`22.4 KB`) | Загружен на старте *(сжато с `23.8 KB`!)* |
| **Ядро (Ур. 1)** | `rules/02-code-debug-and-critic.md` | `model_decision` | `20,186 B` (`20.2 KB`) | Описание на старте, тело по задаче *(сжато с `23.0 KB`!)* |
| **Ядро (Ур. 1)** | `rules/03-analytical-forensics.md` | `model_decision` | `16,241 B` (`16.2 KB`) | Описание на старте, тело по задаче *(сжато с `20.1 KB`!)* |
| **Ядро (Ур. 1)** | `rules/04-memory-knowledge-adr.md` | `model_decision` | `12,725 B` (`12.7 KB`) | Описание на старте, тело по задаче |
| **Бизнес (Ур. 1)** | `rules/30-domain-business-rigor.md` | `model_decision` | `8,424 B` (`8.4 KB`) | Описание на старте (`0` тела на старте) |
| **Домены (Ур. 1)** | `rules/20-domain-tests-and-contracts.md` | `glob` *(тестовые файлы)* | `11,415 B` (`11.4 KB`) | **`0`** в простое |
| **Домены (Ур. 1)** | `rules/21-domain-python.md` | `glob` (`*.py`, `pyproject.toml`) | `5,986 B` (`6.0 KB`) | **`0`** в простое |
| **Домены (Ур. 1)** | `rules/22-domain-typescript-node.md` | `glob` (`*.ts`, `*.tsx`, `*.js`) | `4,723 B` (`4.7 KB`) | **`0`** в простое |
| **Домены (Ур. 1)** | `rules/23-domain-k8s-and-infra.md` | `glob` (`*.yaml`, `Dockerfile`, `*.tf`, `*.sh`) | `3,752 B` (`3.8 KB`) | **`0`** в простое |
| **Домены (Ур. 1)** | `rules/24-domain-sql-mongo-migrations.md` | `glob` (`migrations/**`, `*.sql`, `*schema*`) | `4,058 B` (`4.1 KB`) | **`0`** в простое |
| **Домены (Ур. 1)** | `rules/25-domain-go.md` | `glob` (`*.go`, `go.mod`, `go.sum`) | `7,288 B` (`7.3 KB`) | **`0`** в простое |
| **Домены (Ур. 1)** | `rules/26-domain-rust.md` | `glob` (`*.rs`, `Cargo.toml`) | `6,353 B` (`6.4 KB`) | **`0`** в простое |
| **Домены (Ур. 1)** | `rules/27-domain-jvm-and-dotnet.md` | `glob` (`*.java`, `*.kt`, `*.cs`, `pom.xml`, `*.csproj`) | `6,573 B` (`6.6 KB`) | **`0`** в простое |
| **Домены (Ур. 1)** | `rules/28-domain-frontend-ui.md` | `glob` (`*.tsx`, `*.jsx`, `*.vue`, `*.svelte`, `*.css`) | `9,725 B` (`9.7 KB`) | **`0`** в простое |
| **Скиллы (Ур. 1)** | `skills/kit-orchestration/SKILL.md` (+ 3 справочника) | `/kit-orchestration` / по требованию | `14,472 B` (`14.5 KB`) | Только метаданные на старте |
| **Скиллы (Ур. 1)** | `skills/kit-clients/SKILL.md` (+ 1 справочник) | `/kit-clients` / по требованию | `11,919 B` (`11.9 KB`) | Только метаданные на старте |
| **Скиллы (Ур. 1)** | `skills/kit-gtm/SKILL.md` (+ 1 справочник) | `/kit-gtm` / по требованию | `11,892 B` (`11.9 KB`) | Только метаданные на старте |
| **Скиллы (Ур. 1)** | `skills/kit-research/SKILL.md` (+ 1 справочник) | `/kit-research` / по требованию | `10,986 B` (`11.0 KB`) | Только метаданные на старте |
| **Скиллы (Ур. 1)** | `skills/kit-roles/SKILL.md` (+ 15 пресетов ролей) | `/kit-roles` / по требованию | `17,854 B` (`17.9 KB`) | Только метаданные на старте |
| **Скиллы (Ур. 1)** | `skills/kit-strategy/SKILL.md` (+ 1 справочник) | `/kit-strategy` / по требованию | `10,226 B` (`10.2 KB`) | Только метаданные на старте |
| **Скиллы (Ур. 1)** | `skills/kit-architecture/SKILL.md` (+ 4 справочника) | Слэш `/kit-architecture` | `10,679 B` (`10.7 KB`) | Только метаданные на старте |
| **Скиллы (Ур. 1)** | `skills/kit-bootstrap/SKILL.md` (+ 8 шаблонов и 1 гайд) | Слэш `/kit-bootstrap` | `46,557 B` (`46.6 KB`) | Только метаданные на старте |
| **Скиллы (Ур. 1)** | `skills/kit-brainstorm/SKILL.md` | Слэш `/kit-brainstorm` | `12,623 B` (`12.6 KB`) | Только метаданные на старте |
| **Скиллы (Ур. 1)** | `skills/kit-handoff/SKILL.md` (+ 1 шаблон) | Слэш `/kit-handoff` | `7,098 B` (`7.1 KB`) | Только метаданные на старте |
| **Скиллы (Ур. 1)** | `skills/kit-wiki-sync/SKILL.md` | Слэш `/kit-wiki-sync` | `10,258 B` (`10.3 KB`) | Только метаданные на старте |
| **Агент (Ур. 1)** | `agents/business-critic.md` | Субагент `business-critic` | `11,416 B` (`11.4 KB`) | Описание в реестре субагентов |
| **Агент (Ур. 1)** | `agents/code-critic.md` | Субагент `code-critic` | `19,004 B` (`19.0 KB`) | Описание в реестре субагентов |
| **Агент (Ур. 1)** | `agents/incident-verifier.md` | Субагент `incident-verifier` | `5,755 B` (`5.8 KB`) | Описание в реестре субагентов |
| **Агент (Ур. 1)** | `agents/security-auditor.md` | Субагент `security-auditor` | `5,559 B` (`5.6 KB`) | Описание в реестре субагентов |
| **Фоллбэк (Ур. 1)** | `extras/manual-rules-fallback/90..92` | `manual` (`@90...`, `@91...`, `@92...`) | `25,234 B` *(3 файла: `14,292 + 4,167 + 6,775`)* | **`0`** в простое |
| **Адаптер (Ур. 2)** | `<repo>/GEMINI.md` *(или `AGENTS.md`)* | Plain MD (`always_on`) | `~1.8–3.8 KB` | Загружен на старте |
| **Адаптер (Ур. 2)** | `.agents/rules/10-project-operations.md` | `model_decision` *(`--full`)* | `~2.0–5.0 KB` | Описание на старте, тело по задаче |
| **Адаптер (Ур. 2)** | `.agents/rules/11-project-confidentiality.md` | `always_on` *(опционально)* | `~1.1–1.5 KB` | Загружен на старте *(опц.)* |
| **Знания (Ур. 2)** | `.agents/knowledge/*` и `handoffs/LATEST.md` | Чтение по запросу | `<=4 KB` (`memories.md`) | **`0`** в простое |

---

## 6. Нативная двуязычность (`EN` в корне vs `RU` в `./ru/`)

Репозиторий `agy-mpm-kit` содержит две полностью автономные редакции плагина:
- **Английская редакция (`/` — корень репозитория)** — правила (`00..04`, `20..28`, `30`), скиллы (`/kit-brainstorm`, `/kit-bootstrap`, `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients`, `/kit-architecture`, `/kit-orchestration`, `/kit-roles`, `/kit-handoff`, `/kit-wiki-sync`), read-only агенты (`code-critic`, `incident-verifier`, `security-auditor`, `business-critic`) и шаблоны проектного адаптера на английском языке.
- **Русская редакция (`./ru/` — каталог `ru`)** — 100% нативная русская версия всех правил, скиллов, read-only проверяющих агентов, manual-плейбуков и шаблонов `/kit-bootstrap` + `/kit-handoff` (`GEMINI.md`, `memories.md`, `00-INDEX.md`, `LATEST.md`).

Поскольку слот плагина `~/.gemini/config/plugins/agy-mpm-core` представляет собой **один симлинк**, указывающий *либо* на `<repo>` (`EN`), *либо* на `<repo>/ru` (`RU`), **две редакции никогда не загружаются одновременно** — задвоение правил полностью исключено.

| Критерий | Редакция `EN` (`--lang en`, по умолчанию) | Редакция `RU` (`--lang ru`, `./ru/`) |
|---|---|---|
| **Стартовый расход токенов** | **`~7.5K` стартовых токенов Ур. 1** (на ~35–40% компактнее в BPE-токенизаторах LLM) | **`~9.3K–9.7K` стартовых токенов Ур. 1** (кириллическая токенизация; всё ещё уверенно ниже бюджета `20K`) |
| **Язык общения в чате** | Агент свободно отвечает **на русском, английском или любом языке** вашего запроса | Агент отвечает на русском с русскими заголовками отчётов и самопроверок |
| **Шаблоны адаптера (`/kit-bootstrap`)** | Генерирует `GEMINI.md`, `memories.md`, `00-INDEX.md`, `LATEST.md` **на английском** | Генерирует `GEMINI.md`, `memories.md`, `00-INDEX.md`, `LATEST.md` **на русском** |
| **Когда выбирать** | Максимальная экономия контекста, международные/OSS-репозитории, смешанные проекты | Русскоязычные команды, предпочитающие вести проектную базу знаний и память на русском |

### Переключение одной командой (`install.sh`)

```bash
./install.sh --lang en      # Направить ~/.gemini/config/plugins/agy-mpm-core -> <repo>
./install.sh --lang ru      # Направить ~/.gemini/config/plugins/agy-mpm-core -> <repo>/ru
./install.sh --status       # Проверить текущий симлинк, версию и активную редакцию
./install.sh --uninstall    # Безопасно удалить симлинк (не трогает реальные директории)
```

<details>
<summary><strong>Ручная установка через <code>ln -s</code> (без <code>install.sh</code>)</strong></summary>

```bash
mkdir -p ~/.gemini/config/plugins
rm -f ~/.gemini/config/plugins/agy-mpm-core

# Английская редакция:
ln -s ~/Projects/gemini-mpm ~/.gemini/config/plugins/agy-mpm-core

# ИЛИ русская редакция:
ln -s ~/Projects/gemini-mpm/ru ~/.gemini/config/plugins/agy-mpm-core
```
</details>

---

## 7. Четыре топологии установки и мультипроектной работы (гид по `realpath`)

> [!CAUTION]
> **Критический инвариант Antigravity: дедупликация только по `realpath` и суммирование правил**
> Antigravity дедуплицирует файлы правил **строго по физическому пути на диске (`realpath`)**, а не по хешу содержимого, при этом правила глобального и проектного уровней **суммируются**.
> **НИКОГДА не копируйте (`cp`) файлы Универсального Ядра (`00..04`, `20..28`) в `<repo>/.agents/rules/`, пока включён глобальный плагин `agy-mpm-core`!** Два физических файла имеют разные `realpath` и будут загружены в промпт **дважды**, удваивая расход токенов.

Выберите схему под модель совместной работы в конкретном проекте:

### Режим A (Рекомендуемый для личных и мультипроектных рабочих мест): Глобальный локальный плагин + Тонкий адаптер
Установите `agy-mpm-core` один раз глобально через `./install.sh --lang en` (или `--lang ru`). Внутри каждого рабочего репозитория храните **только** проектный адаптер Уровня 2 (`GEMINI.md`, опциональные `10-*`/`11-*`, `.agents/knowledge/`).
- **Отключение/включение в 1 клик**: управляйте плагином на лету без перезапуска IDE через `/plugin` или ссылку `customization://agy-mpm-core` (ссылка всегда строится по имени директории `agy-mpm-core`; никогда не редактируйте `~/.gemini/config/config.json` вручную).
- **Работа внутри подпроектов мультирепо**: так как плагин глобальный (`isGlobal: true`), правила ядра продолжают работать даже при открытии отдельного подрепозитория (`<umbrella>/<service>/`), где обход `.agents/` вверх по дереву останавливается на `<service>/.git`.

### Режим B (Командный репозиторий в Git)
Когда команде нужно закоммитить весь набор правил, скиллов и `code-critic` прямо в `<team-repo>/.agents/{rules,skills,agents}/`, чтобы он работал у коллег сразу после `git clone` без установки плагина:
1. Закоммитьте правила, скиллы и `code-critic.md` в `<team-repo>/.agents/`.
2. На своей машине **отключите глобальный плагин `agy-mpm-core` в 1 клик** через `/plugin` (`customization://agy-mpm-core`) на время работы с `<team-repo>` *(либо создайте в `<team-repo>/.agents/rules/` локальные симлинки `ln -s` на `~/Projects/gemini-mpm/rules/` — одинаковый `realpath` гарантирует однократную загрузку)*.

### Режим C (Персональный «невидимый» оверлей поверх чужого/командного репо через `.git/info/exclude`)
Когда вы работаете в корпоративном или open-source репозитории и **не хотите** добавлять `GEMINI.md` и `.agents/` в коммиты и pull request'ы команды:
1. Оставьте глобальный плагин `agy-mpm-core` включённым.
2. Запустите `/kit-bootstrap` и выберите режим **`Personal overlay on shared repo`**.
3. Скилл пропишет `GEMINI.md`, `AGENTS.md` и `.agents/` в локальный `<repo>/.git/info/exclude` (**строго если `<repo>/.git` существует как реальная Git-директория**; в корне зонтичного мультирепо без `.git` файлы адаптера и так находятся вне Git дочерних подпроектов, поэтому фиктивный `.git/info/exclude` никогда не создаётся). Итог: **нулевой след в `git status` и PR команды**.

### Режим D (Чистый фоллбэк на правилах без `skills/` для IDE и App)
Если окружение разрешает использовать только `.agents/rules/*.md` без каталога `skills/`:
1. Скопируйте или подключите симлинком `extras/manual-rules-fallback/90-playbook-bootstrap.md`, `91-playbook-handoff.md` и `92-playbook-architecture.md` (`trigger: manual`, `0` токенов в простое) в `.agents/rules/`.
2. Вызывайте их в чате **Antigravity IDE** или **Antigravity 2.0 App** через `@90-playbook-bootstrap.md`, `@91-playbook-handoff.md` и `@92-playbook-architecture.md`.
3. *Ограничение платформы*: **`agy` CLI не поддерживает `@`-упоминания правил** — для работы в терминальном `agy` CLI используйте режимы A–C со скиллами (`skills/`).

| Топология | Где лежит Ядро (Ур. 1) | Где лежит Адаптер (Ур. 2) | Защита от задвоения токенов | Поддержка `agy` CLI |
|---|---|---|---|---|
| **Режим A: Глобальный плагин** *(Рекомендуется)* | Симлинк `~/.gemini/config/plugins/agy-mpm-core` | `<repo>/GEMINI.md` + `.agents/{rules/10-*,knowledge}` | Единственная физическая копия ядра | Да (`/kit-*`) |
| **Режим B: Командный репо в Git** | `<team-repo>/.agents/{rules,skills,agents}` | `<team-repo>/GEMINI.md` + `.agents/{rules/10-*,knowledge}` | Выключение `agy-mpm-core` в `/plugin` (или `ln -s` с единым `realpath`) | Да (`/kit-*`) |
| **Режим C: Невидимый оверлей** | Симлинк `~/.gemini/config/plugins/agy-mpm-core` | Локальные `GEMINI.md` + `.agents/` в `.git/info/exclude` | Единственная копия ядра + локальный exclude | Да (`/kit-*`) |
| **Режим D: Фоллбэк без скиллов** | `rules/` + `90..92-playbook-*.md` (`manual`) | `<repo>/GEMINI.md` + `.agents/knowledge/` | Единый каталог правил | Только IDE и App (`@90...`) |

### Python-окружение, менеджеры пакетов и виртуальные среды (`v2.3.0`)

В `agy-mpm-kit v2.3.0` реализована отказоустойчивая архитектура исполнения Python, рассчитанная на надёжную работу в любых системных конфигурациях, с произвольными менеджерами виртуальных окружений и при запуске графического интерфейса IDE из macOS Dock или Application Launcher с урезанным системным `$PATH`.

#### Требования и 0 зависимостей в рантайме
- **`Python >= 3.8` (только стандартная библиотека)**: Все хуки безопасности, инструменты аудита и непрерывные мониторы (`scripts/destructive-cmd-guard.py`, `scripts/swarm-stop-guard.py`, `scripts/shell_guard.py`, `scripts/shell_tokens.py`, `scripts/tmpdir_guard.py`, `scripts/mktemp_guard.py`, `scripts/guard_common.py`, `scripts/mpm-git-guard.py`, `scripts/mpm-live-watch.py`, `scripts/watch_helpers.py`, а также `scripts/wiki_sync_workflow.py` для воркфлоу — каждый `<550` LOC) реализованы строго на базе стандартной библиотеки Python (`os`, `sys`, `json`, `subprocess`, `re`, `tarfile`, `time`, `pathlib`).
- **0 внешних зависимостей PyPI в рантайме**: Для работы плагина не требуется выполнять `pip install` или устанавливать внешние пакеты. Опциональные зависимости для разработки (`pytest>=7`, `ruff>=0.4`) вынесены в `pyproject.toml` в секцию `[project.optional-dependencies] dev`.

#### Принцип работы `scripts/mpm-py` и пиннинга интерпретатора
Antigravity запускает хуки жизненного цикла `PreToolUse` и `Stop`, зарегистрированные в `hooks.json`. При запуске IDE или 2.0 App из графической оболочки (macOS Dock, Finder, системное меню Linux) процесс не наследует переменные из профилей оболочки (`.zshrc`, `.bashrc`) и стартует с минимальным `$PATH`. Чтобы исключить сбои запуска без изменения отслеживаемых файлов репозитория, `hooks.json` направляет вызовы через `./scripts/mpm-py`.

Скрипт `scripts/mpm-py` автоматически разрешает интерпретатор `Python >= 3.8` по приоритетной цепочке фоллбэков:
1. **`$AGY_MPM_PYTHON`**: Прямое переопределение через переменную окружения шелла.
2. **Файл пиннинга (`~/.gemini/config/agy-mpm-core.env`)**: Автоматически создаётся скриптом `./install.sh` при установке или переключении языковой редакции. Фиксирует абсолютный проверенный путь к бинарнику Python для всех последующих сессий.
3. **Локальный venv кита (`<kit-root>/.venv/bin/python`)**: Используется при создании изолированного окружения внутри каталога самого плагина.
4. **Активное виртуальное окружение**: Учитывает активный `$VIRTUAL_ENV/bin/python` или `$CONDA_PREFIX/bin/python`.
5. **Поиск по системе и тулчейнам**: Проверяет `$PATH` (`python3`, `python`), Homebrew (`/opt/homebrew/bin/python3`, `/usr/local/bin/python3`), системный Python (`/usr/bin/python3`), а также популярные шимы (`$HOME/.pyenv/shims/python3`, `$HOME/.asdf/shims/python3`, `~/.local/share/uv/python/*/bin/python3`, `~/.local/share/mise/installs/python/*/bin/python3` или `uv python find '>=3.8'`).

#### Поддержка менеджеров пакетов и сред

Скрипт `install.sh` поддерживает любые менеджеры пакетов и виртуальных сред:

| Среда / Инструмент | Команда установки | Как это работает |
|---|---|---|
| **Системный / Homebrew** | `./install.sh --lang ru` | Автоматически находит и пинит системный или Homebrew `python3 >= 3.8`. |
| **`virtualenv` / stdlib `venv`** | `./install.sh --lang ru --venv=stdlib`<br>*(или `virtualenv .venv && ./install.sh --lang ru --python .venv/bin/python`)* | Создаёт изолированный `.venv` внутри каталога плагина и пинит его в `agy-mpm-core.env`. |
| **`uv`** | `./install.sh --lang ru --venv=uv`<br>*(или `uv venv && ./install.sh --lang ru --venv=uv`)* | Быстрое создание `.venv` через `uv`. Поддерживает автоскачивание сред (`uv python install 3.12`). |
| **`poetry` / `pdm` / `hatch`** | `./install.sh --lang ru --python "$(poetry run which python)"` | Пинит исполняемый файл из окружения Poetry, PDM или Hatch. |
| **`conda` / `mamba`** | `./install.sh --lang ru --python "$CONDA_PREFIX/bin/python"` | Пинит интерпретатор активной среды Conda или Mamba в файл окружения. |
| **`pyenv` / `mise` / `asdf`** | `./install.sh --lang ru --python "$(pyenv which python3)"` | Находит и напрямую пинит бинарник выбранной версии Python. |

#### Совместимость с `.venv` рабочих проектов
Ключевой архитектурный инвариант `v2.3.0` — **полное разделение сред**:
- **Хуки и гарды плагина**: Всегда запускаются через `scripts/mpm-py`, используя запиненный интерпретатор из `agy-mpm-core.env` (или `.venv` плагина).
- **Проектные репозитории и тесты**: Агенты Antigravity, выполняющие проверочные команды проекта (`pytest`, `npm test`, `cargo test`, `go test`), запускают их в рабочем окружении целевого проекта.
- **Ноль конфликтов**: Активация любого виртуального окружения или другой версии Python в целевом проекте никогда не ломает гарды и хуки глобального плагина.

#### Диагностика здоровья: `--doctor` и `--status`
- **`./install.sh --status`**: Выводит топологию установки, активную редакцию (`EN` или `RU`), запиненный Python и статус регистрации хуков `hooks.json`.
- **`./install.sh --doctor`**: Запускает полную 5-этапную диагностику: проверяет статус установки и валидность пина `agy-mpm-core.env`, доступные менеджеры окружений Python (`uv`, `virtualenv`, `poetry`, `conda`, `pyenv`, stdlib `venv`), источник резолва Python, живой smoke-тест хука `destructive-cmd-guard.py` и сьют юнит-тестов (`tests/test_guards.py`; всего **`232+` Python-тестов** в `tests/`, плюс тесты канала обратной связи и `scanner.test.mjs` при наличии Node.js) *(для проверки готовности проектных адаптеров используйте `--check-projects <dir...>`)*.
- **`agy plugin validate . --strict` и `agy plugin validate ru --strict`**: Проверяют оба манифеста `plugin.json` на соответствие схеме Marketplace (`$schema`, `license`, `keywords`, описание `<=450` символов, `3` `suggestedPrompts`, `assets/logo.svg`), скиллы, агенты и `hooks.json` с `0` ошибок и `0` предупреждений (`[ok]`).

---

## 8. Полная карта репозитория (`/` EN и `/ru` RU)

```text
gemini-mpm/
├── .github/
│   └── ISSUE_TEMPLATE/
│       └── bug_report.yml                          # Структурированный шаблон публичного GitHub Issue Form для /kit-bugreport
├── pyproject.toml                                  # Метаданные пакета Python (Python >=3.8, опциональные dev-зависимости)
├── plugin.json                                     # Манифест EN-плагина (agy-mpm-core v4.4.1; проходит agy plugin validate . --strict)
├── hooks.json                                      # Хуки PreToolUse Deletion Shield и Stop /swarm (через ./scripts/mpm-py)
├── install.sh                                      # Установщик и переключатель (--lang, --python, --venv, --no-pin, --no-landscape, --status, --doctor, --migrate, --check-projects, --uninstall, --force)
├── LICENSE                                         # Лицензия MIT + атрибуция концепций claude-mpm
├── README.md                                       # Флагманская документация на английском языке
├── README.ru.md                                    # Флагманская документация на русском языке (100% паритет)
├── assets/{logo.svg,social-preview.png,demo-pretooluse-guard.gif,demo-orchestration-cycle.png}  # Иконка 256x256, обложка и живые демо
├── scripts/                                        # Чистые модули стандартной библиотеки Python 3 (<550 LOC) и мониторы ОС
│   ├── mpm-py                                      # Отказоустойчивая обёртка Python (авто-пиннинг Python >=3.8)
│   ├── guard_common.py                             # Общие регулярные выражения, разбор porcelain Git и проверки секретов
│   ├── shell_tokens.py                             # Quote-aware лексер шелла, разбор операторов/heredoc и редиректов
│   ├── tmpdir_guard.py                             # Листовой модуль резолвинга TMPDIR, валидации mktemp -d и безопасных подкаталогов /tmp (v2.12.1)
│   ├── mktemp_guard.py                             # Трекер состояния mktemp -d, изоляция веток/пайпов TMPDIR и инлайн VAR="$VAR" (v2.12.1)
│   ├── shell_scan_ops.py                           # Линейный рекурсивный сканер шелл-подстановок и heredoc
│   ├── shell_subst_guard.py                        # Рекурсивный анализатор подстановок команд и неэкранированных heredoc
│   ├── shell_guard.py                              # Разбор шелл-выражений и безопасная внутрикомандная очистка mktemp -d
│   ├── python_inline_guard.py                      # AST-проверка безопасности инлайн-Python (-c и heredoc)
│   ├── watch_helpers.py                            # Декодер _decode_arg, классификатор exit 12 (--max-errors 3) и персистентные чекпоинты
│   ├── watch_transcript_io.py                      # Построчные смещения JSONL, чтение transcript_full.jsonl и фильтры шума
│   ├── destructive-cmd-guard.py                    # Скрипт хука PreToolUse (жёсткий отказ destructive git/rm, AST-Python, force-ask, безопасный mktemp -d)
│   ├── stop_guard_checks.py                        # Анализаторы Visible Self-Check и dangling_question для Stop-хука
│   ├── swarm-stop-guard.py                         # Скрипт хука Stop (/swarm зависания координатора, Visible Self-Check, dangling_question)
│   ├── mpm-git-guard.py                            # CLI-хелпер: snapshot, audit, restore, secret-scan, review-trailer, review-config, review-log
│   ├── mpm-live-watch.py                           # Нулевой по токенам сессионный вотчдог ОС (коды 10..20, --checkpoint/--after-epoch, --deliverable)
│   ├── wiki_sync_workflow.py                       # Фоновый 3-агентный воркфлоу kit-wiki-sync (Wiki Analyst pro)
│   ├── mpm-bugreport.py                            # 2-шаговый упаковщик обезличенных баг-репортов (предпросмотр -> безопасная анонимная отправка / GitHub / буфер)
│   └── business_calc.py                            # Детерминированный бизнес/фин-калькулятор CLI (379 LOC: unit-economics, runway-pnl, tam-sam-som)
├── tests/                                          # Комплексный набор тестов (unittest, 232+ Python-тестов)
│   ├── test_bugreport.py                           # Тесты редакции, валидации черновика, предпросмотра, CLI-доставки и контракта Worker
│   ├── test_guards.py                              # Ядро тестов хуков, stop-гарда, mktemp, git-guard, live-watch, business_calc и контрактов правил
│   ├── test_guard_fp_fixes.py                      # Регрессионные тесты AST инлайн-Python и ложных срабатываний шелла
│   ├── test_live_watch_noise.py                    # Тесты снижения шума вотчдога (--max-errors 3) и read_file промахов
│   └── test_self_check_guard.py                    # Тесты замкнутого цикла Visible Self-Check и Stop-хука
├── rules/                                          # ПЛОСКИЙ каталог 1 уровня (Antigravity сканирует ровно 1 уровень!)
│   ├── 00-core-guardrails.md                       # always_on: уровни критичности, item-by-item, верификация, Git/WIP, deletion shield, 3-strike
│   ├── 01-orchestration.md                         # always_on: T0..T3 Maker<Checker, role_preset, отвод 1-3 ф., Echo open_board, mpm-live-watch (10..20), JUSTIFICATION_CHECK, 600s, Pre-Wave
│   ├── 02-code-debug-and-critic.md                 # model_decision: чистая арх., LOC/DRY, OOP, HSDF, пре-чек зависимостей/API, S1/S2, Шлюз 6
│   ├── 03-analytical-forensics.md                  # model_decision: 6-пунктный Visible Self-Check, T0 Breaker, Collector, Hypothesis Ledger
│   ├── 04-memory-knowledge-adr.md                  # model_decision: FIFO memories.md (<=4KB), матрица 00-INDEX, 3-критериальные ADR, kit-wiki-sync
│   ├── 20-domain-tests-and-contracts.md            # glob: анти-тавтология, мысленная мутация, 3 уровня и негативные API-контракты, параллелизм <=60% CPU/RAM
│   ├── 21-domain-python.md                         # glob: uv/ruff/mypy, Protocol/DI, spawn/ProcessPoolExecutor, чистота импорта, async таймауты
│   ├── 22-domain-typescript-node.md                # glob: сужение unknown, discriminated unions, interface DI, запрет barrel-циклов
│   ├── 23-domain-k8s-and-infra.md                  # glob: защита динамических spec.replicas, якорные regex образов, безопасность shell
│   ├── 24-domain-sql-mongo-migrations.md           # glob: типы ID/таймстампов, формы ответов драйверов, фильтры deleted/tenant, ESR
│   ├── 25-domain-go.md                             # glob: consumer interfaces, жизненный цикл context/errgroup, ошибки %w, -race
│   ├── 26-domain-rust.md                           # glob: заимствование вместо .clone(), enum ADT/трейты, дисциплина Result, clippy
│   ├── 27-domain-jvm-and-dotnet.md                 # glob: конструкторный DI, неизменяемые records, sealed-иерархии, защита от N+1/ORM
│   ├── 28-domain-frontend-ui.md                    # glob: компоненты <=150-200 LOC, вычисляемый стейт, a11y и шлюз визуальной критики
│   └── 30-domain-business-rigor.md                 # model_decision: теги провенанса, business_calc.py, Hypothesis Ledger, ПДн/SLA, business-critic
├── skills/                                         # Кросс-интерфейсные слэш-скиллы (12 скиллов: IDE, Antigravity 2.0 App и agy CLI)
│   ├── kit-architecture/
│   │   ├── SKILL.md                                # /kit-architecture [audit | refactor | patterns | lang]
│   │   └── references/                             # SOLID/паттерны, рефакторинг <=200 LOC, 12 стеков и stack-deep-dives.md
│   ├── kit-bootstrap/
│   │   ├── SKILL.md                                # /kit-bootstrap [--lite | --full | --migrate | --deep-kb] (вкл. workspace_profile business/hybrid)
│   │   ├── references/deep-kb-onboarding.md        # Гайд глубокого онбординга БЗ (Шлюз владельца, Fact Critic + Cold-Start, BRIEF/DEEP-DIVE)
│   │   └── resources/                              # Шаблоны GEMINI.{lite,full}.md, 10/11 правил и базы знаний knowledge/*
│   ├── kit-brainstorm/
│   │   └── SKILL.md                                # /kit-brainstorm (Elephant Diverge -> Goldfish Fresh-Eyes -> Шлюз -> ADR/HSDF)
│   ├── kit-bugreport/
│   │   └── SKILL.md                                # /kit-bugreport (2-шаговый очищенный предпросмотр -> безопасная анонимная отправка / GitHub Issue / буфер)
│   ├── kit-clients/
│   │   ├── SKILL.md                                # /kit-clients (онбординг 30/60/90 с TTFV, Account Health, Save-Play, QBR, NDR, Scope-Guard)
│   │   └── references/retention-and-qbr.md         # Шаблоны 30/60/90, Green/Yellow/Red Health, Save-Play, QBR и Change Order
│   ├── kit-gtm/
│   │   ├── SKILL.md                                # /kit-gtm (ICP/Anti-ICP, эксперименты ICE/RICE, воронка MEDDPICC/BANT, CAC payback, запуск)
│   │   └── references/launch-and-channels.md       # Матрица ICP, пирамида сообщений, ICE/RICE, MEDDPICC/BANT и чеклист 4 недель
│   ├── kit-handoff/
│   │   ├── SKILL.md                                # /kit-handoff [pause | resume | postmortem]
│   │   └── resources/LATEST.template.md            # 7-секционный шаблон слепка сессии с очисткой секретов (<=10K токенов)
│   ├── kit-orchestration/
│   │   ├── SKILL.md                                # /kit-orchestration (7 дискретных треков, маршрутизация 1-3 ф., S1/S2, /kit-roles)
│   │   └── references/                             # Плейбуки Треков 4-7 (Деплой, Миграции/Бэкфиллы, Форензика, Бизнес-кампании) и /swarm/teamwork
│   ├── kit-research/
│   │   ├── SKILL.md                                # /kit-research (5-фазное исследование рынка, конкурентов, цен и VoC)
│   │   └── references/competitive-and-voc.md       # Шаблоны разбора цен конкурентов и кластеризации VoC
│   ├── kit-roles/
│   │   ├── SKILL.md                                # /kit-roles (стартовые контракты role_preset: для 3 движков + рецепты define_subagent)
│   │   └── references/                             # 15 пресетов (вкл. market-researcher, finance-modeler, business-critic, gtm-growth-strategist, client-success-lead)
│   ├── kit-strategy/
│   │   ├── SKILL.md                                # /kit-strategy (Lean/JTBD/GTM/OKR/AARRR/Pre-Mortem + S1 3-сценарная финмодель)
│   │   └── references/unit-economics-and-pnl.md    # Схемы JSON и канонические формулы для scripts/business_calc.py
│   └── kit-wiki-sync/
│       └── SKILL.md                                # /kit-wiki-sync (фоновая 3-агентная синхронизация + алиас --init)
├── agents/
│   ├── business-critic.md                          # Контекстно-изолированный 5-шлюзовый Checker стратегии/рынка/финансов (read-only)
│   ├── code-critic.md                              # Контекстно-изолированный Checker (без edit_file и write_file)
│   ├── incident-verifier.md                        # Контекстно-изолированный верификатор Этапа 3 / Трека 6 (read-only + Hypothesis Ledger)
│   └── security-auditor.md                         # Контекстно-изолированный аудитор OWASP/STRIDE/тенантов/секретов/цепочки поставок (read-only)
├── companions/
│   ├── bugreport-worker/                           # Опциональный self-hosted приёмник для безопасного анонимного приёма баг-репортов (ноль зашитых секретов)
│   └── landscape/                                  # Встроенный read-only UI-сайдкар agy-mpm-landscape (0 внешних npm-зависимостей; авто-симлинк без --no-landscape)
├── extras/
│   └── manual-rules-fallback/                      # Опциональный фоллбэк без скиллов (trigger: manual, @упоминания в IDE/App)
│       ├── 90-playbook-bootstrap.md
│       ├── 91-playbook-handoff.md
│       └── 92-playbook-architecture.md
└── ru/                                             # Полная автономная русская редакция плагина (--lang ru)
    ├── README.md                                   # Краткий старт и гид по Python-рантайму русской редакции
    ├── plugin.json                                 # Манифест RU-плагина (agy-mpm-core-ru v4.4.1; проходит agy plugin validate ru --strict)
    ├── hooks.json                                  # Хуки PreToolUse Deletion Shield (--lang ru) и Stop /swarm (swarm-stop-guard.py)
    ├── scripts -> ../scripts                       # Симлинк на общие скрипты (чистый Python stdlib и mpm-py)
    ├── assets/logo.svg
    ├── rules/{00..04,20..28,30}-*.md               # Нативные ядро, языковые и бизнес-правила на русском (15 правил, <24,000 B)
    ├── skills/{kit-architecture,kit-bootstrap,kit-brainstorm,kit-bugreport,kit-clients,kit-gtm,kit-handoff,kit-orchestration,kit-research,kit-roles,kit-strategy,kit-wiki-sync}/ # Нативные русские скиллы, пресеты ролей, гайды и шаблоны
    ├── agents/{business-critic,code-critic,incident-verifier,security-auditor}.md # Нативные русские read-only проверяющие агенты
    └── extras/manual-rules-fallback/{90..92}-*.md  # Нативные русские manual-плейбуки
```

---

## 9. Кастомизация и расширение набора

1. **Добавление собственных доменных пакетов (`29-domain-<stack>.md`)**:
   Размещайте новые файлы правил непосредственно в `rules/` (и `ru/rules/` при поддержке двуязычия) без вложенных подпапок — Antigravity сканирует `rules/`, `skills/` и `agents/` **строго на 1 уровень в глубину**.
   ```yaml
   ---
   trigger: glob
   globs: "**/*.rb, **/Gemfile, **/Rakefile"
   description: "Правила разработки на Ruby & Rails: вынос логики в service/query-объекты, неизменяемые DTO через Data.define и защита от N+1 через strict_loading."
   ---
   ```
   *Требования к фронтматтеру*: всегда используйте множественное число `globs:` в виде единой строки в кавычках через запятую с префиксом `**/` и **развёрнутыми расширениями (без фигурных скобок `{a,b}`)**.
2. **Чистота корневых `GEMINI.md` / `AGENTS.md`**:
   Корневые файлы `GEMINI.md` и `AGENTS.md` по умолчанию являются `always_on` и **не должны** содержать YAML-фронтматтер `---`. Выносите операционные инструкции и CI/CD в `.agents/rules/10-project-operations.md` (`trigger: model_decision`), чтобы не нагружать обычные кодовые задачи.
3. **Соблюдение жёстких лимитов размера**:
   Держите размер каждого отдельного файла правил строго `<24,000` байт (лимит проверяется *после* раскрытия любых `@[label](path)` включений), а суммарный объём `always_on` правил — значительно ниже лимита `defaultRulesBudget` (`20,000` токенов).

---

## 10. История изменений (Changelog)

> **Политика Changelog**: в истории изменений фиксируются только **MAJOR (`X.0.0`)** и **MINOR (`x.Y.0`)** вехи по реальным git-тегам. Единичные багфиксы и **PATCH-релизы (`x.y.Z`, `Z > 0`)** в список не включаются.

### `v4.4.0` — Проектный opt-in для трейлеров и локальный журнал аудита (`review-config`, `review-log`)
- **Проектный opt-in (`scripts/mpm-git-guard.py review-config`)**: читает и атомарно сохраняет `.agents/mpm-config.json` (`review_trailers_in_commit: null | true | false`, состояния `unset | on | off`), сохраняя прочие ключи объекта, отвергая битый JSON/не-bool/выход через симлинк и выводя `audit_gitignored` + `gitignore_hint` без молчаливой правки `.gitignore`.
- **Всегда включённый локальный лог (`scripts/mpm-git-guard.py review-log`)**: дописывает однострочные записи только ревьюера в `.agents/audit/review-log.jsonl` (в `.gitignore`) независимо от флага трейлеров и поддерживает поиск `--query` (`--commit` префикс, нормализованный `--role`, `--limit`, от новых к старым, явный счётчик `corrupt_lines`). Переиспользует белый список ролей, дедупликацию и проверку секретов без метаданных maker/воркера.
- **Правило одного вопроса и тесты (`rules/00`, `rules/02` EN + RU, `tests/test_review_trailer.py`, `tests/test_guards.py`)**: при `unset` один раз спрашивает пользователя до первого коммита/PR/мерджа и сохраняет выбор, всегда ведя локальный лог; добавлены модульные тесты, проверки симлинков, фильтров и контрактов байт-лимитов.

### `v4.3.0` — Трейлеры аудита только ревьюера (`mpm-git-guard.py review-trailer`)
- **Pure-stdlib подкоманда `review-trailer` (`scripts/mpm-git-guard.py`)**: валидирует и выводит очищенные RFC-822/Git-трейлеры только ревьюера (`Reviewed-By-Model: <role> | <model> (<effort>)`, `Review-Verdict: APPROVE`, опционально `Review-Round: <N>`) в форматах `text` или `json` (`trailers` + `git_args`), с жёстким белым списком ролей ревьюера, дедупликацией, проверкой управляющих символов/`|`/длины, `--round` (`1..99`) и сканированием `SECRET_PATTERNS`.
- **Правило только ревьюера (`rules/00-core-guardrails.md`, `rules/02-code-debug-and-critic.md`, EN + RU)**: закрепляет добавление трейлеров одобрившего ревьюера в санкционированные коммиты, PR и мерджи после `APPROVE` при строгом запрете любых метаданных или нарратива maker/исполнителя/воркера/оркестратора (в Mode 3 указывается фактический алиас + заголовок effort без выдумывания имён).
- **Тесты и сквозная проверка (`tests/test_review_trailer.py`, `tests/test_guards.py`)**: добавлены модульные тесты, сквозная проверка `git commit --trailer` и контракты EN+RU с лимитами байт (`TestV430ReviewTrailersContract`).

### `v4.2.0` — Упаковщик безопасных анонимных баг-репортов (`/kit-bugreport`)
- **Скилл и проактивное предложение с уведомлением о приватности (`skills/kit-bugreport/SKILL.md`, `rules/00-core-guardrails.md`, EN + RU)**: вызывается вручную через `/kit-bugreport` или проактивно только при подтверждённой первопричине внутри самого `gemini-mpm` (никогда для кода проекта пользователя), с явным предупреждением о редакции/анонимизации секретов, путей, имён проектов/клиентов, email, телефонов, IP, непубличных URL и сырых файлов и обязательном предпросмотре перед отправкой.
- **2-шаговый упаковщик с подтверждением (`scripts/mpm-bugreport.py`)**: очищает минимальный структурный JSON в полный Markdown-предпросмотр (с оговоркой об остаточном риске) и блокирует внешнюю отправку, вызов `gh` и копирование в буфер без флага `--confirmed` после ревью пользователя. Поддерживает безопасную, шифрованную, анонимную отправку (`--send-worker --confirmed` через `AGY_MPM_BUGREPORT_URL`), предзаполненный публичный URL GitHub Issue (`--github-url`), `gh issue create` (`--gh-issue --confirmed`) и локальный файл / буфер обмена (`--copy --confirmed`).
- **Безопасный приём и шаблон публичного Issue (`companions/bugreport-worker/`, `.github/ISSUE_TEMPLATE/bug_report.yml`)**: добавлен опциональный self-hosted приёмник проверенных обезличенных отчётов — ноль зашитых секретов — и структурированный шаблон формы GitHub Issue.

### `v4.1.0` — Встроенный компаньон `agy-mpm-landscape` и автоустановка
- **Встроенный UI-сайдкар без внешних зависимостей ([`companions/landscape/`](companions/landscape/))**: поставляется read-only боковая панель `agy-mpm-landscape` (Node.js ESM + `sidecar_sdk`, ноль внешних npm-зависимостей), отслеживающая транскрипты `brain/` и деревья субагентов `.system_generated/swarm/` с самокалибрующимися диапазонными ETA по волнам и нулевым расходом токенов в чате.
- **Единый установщик (`install.sh`)**: автоматически создаёт симлинки для **обоих** плагинов — `agy-mpm-core` и `agy-mpm-landscape` (`~/.gemini/config/plugins/agy-mpm-landscape`), добавляет опцию `--no-landscape`, расширяет `--status` / `--doctor` (прогоняет `node --test` при наличии Node.js) / `--uninstall`, мягко предупреждает без сбоя ядра при отсутствии Node.js и напоминает о разовом перезапуске Antigravity App при первом включении UI-плагина.

### `v4.0.0` — Замкнутый цикл `Visible Self-Check`, веер по оркестраторам, честные ETA и AST-усиленные гарды
- **Замкнутая ответственность исполнения (`rules/03` §2.1, `rules/01`, `skills/kit-orchestration`, `scripts/stop_guard_checks.py`, EN + RU)**: переводит `Visible Self-Check` из пассивного футера отчёта в обязательный замыкающий шлюз на аналитических/бизнес-отчётах **и после завершения ЛЮБОГО мультиагентного флоу** (`teamwork`, `/swarm`, Mode 3). Чистые ответы (`PASS | N/A — <причина>`) выходят без лишних ходов (`0` токенов); открытые пункты `ACTION_REQUIRED` / `BLOCKED` направляются в **Контур A** (инлайн-разбор с `T0` и `Zero-Fix-On-Audit`) или **Контур B** (параллельный веер **ВСЕМ** участвующим оркестраторам с отложенной уборкой), опираясь на глобальный предохранитель `3/3` (`self-check-state.json` -> `ask_question`) и детерминированный `Stop`-хук (`макс. 1` повтор на ход). *(Включает веху `v3.4.0`, вышедшую ранее в ту же ночь.)*
- **Безотходные дельта-перепроверки (`DELTA_CHECK` / `SKIP` / `FULL_RESET`, `rules/01`, EN + RU)**: после доработок ревьюеры получают только `prev_findings` + `rework_diff` (`DELTA_CHECK`, с расширением по реальным ссылкам кода) либо `SKIP` при незатронутой зоне критика, оставляя `FULL_RESET` только для переписывания архитектуры/контрактов или повторных провалов `S1`.
- **Честные диапазонные ETA без таймер-спама (`rules/01`, `skills/kit-orchestration/references/swarm-and-teamwork.md`, EN + RU)**: стандартизует событийный вывод `ETA ~X–Y min | elapsed Xm | phase P/T | N active` строго на старте Wave 1, переходах фаз, доработках и статус-запросах — с динамическим расширением диапазона и честным `ETA: stalled / paused` при нулевом 5-мин спаме в чате (сочетается с опциональной локальной боковой панелью `agy-mpm-landscape` с 0 токенов).
- **AST-усиленные гарды и снижение шума вотчдога (`213` тестов)**: добавлены AST-проверка инлайн-Python (`scripts/python_inline_guard.py`), рекурсивный аудит шелла/heredoc без ложных срабатываний (`shell_guard.py`, `shell_tokens.py`, `mktemp_guard.py`, `tmpdir_guard.py` — раскрутка `trap EXIT`, литеральные scratch-переменные, backtick-квотинг) и очистка шума `mpm-live-watch.py` (`--max-errors 3` по умолчанию, `watch_helpers.py`, `watch_transcript_io.py`, `test_guard_fp_fixes.py`, `test_live_watch_noise.py`, `test_self_check_guard.py`).

### `v3.4.0` — Замкнутый цикл `Visible Self-Check`, веер по оркестраторам и усиленные гарды
- **Замкнутый протокол `Visible Self-Check` (`rules/03` §2.1, `rules/01`, `skills/kit-orchestration`, EN + RU)**: явные статусы по каждому пункту (`PASS | N/A — <причина> | ACTION_REQUIRED | BLOCKED`) на аналитических/бизнес-отчётах **и после завершения ЛЮБОГО мультиагентного флоу** (`teamwork`, `/swarm`, `Mode 3`). Чистые ответы выходят сразу (`0` лишних ходов); открытые пункты запускают глобальный `Cycle k/3` (`self-check-state.json`): **Контур A** инлайн (`T0 Circuit-Breaker` + `Zero-Fix-On-Audit`) или **Контур B** параллельным веером **ВСЕМ** участвующим оркестраторам (`send_message` / `post_message` + `swarm_wait`, отложенная уборка оркестраторов, локи `S1`/`S2`). На `3/3` цикл останавливается с эскалацией через `ask_question`.
- **Детерминированный `Stop`-хук (`scripts/swarm-stop-guard.py`, `scripts/stop_guard_checks.py`)**: требует закрывающий разбор, делегирование или эскалацию, пока остаются пункты `ACTION_REQUIRED`/`BLOCKED` (макс. 1 повтор на ход, `0` токенов на чистых ответах).
- **Усиления гардов, вотчдога и повторного ревью (`98110d5`)**: AST-проверка инлайн-Python (`python_inline_guard.py`), снижение шума вотчдога (`mpm-live-watch.py`, `watch_helpers.py`, `watch_transcript_io.py`) и режим повторного ревью `DELTA_CHECK` / `SKIP` / `FULL_RESET` (`rules/01`).

### `v3.3.0` — Шлюз живых источников (Live Source & Freshness Gate), `--greenfield` и усиленные гарды шелла/`Stop`/вотчдога
- **Шлюз живых источников (`rules/{00,02,30}`, `agents/{code-critic,business-critic}`, `kit-roles`, `kit-research`, `kit-brainstorm`)**: запрет опираться на память обучения и старые вендорные копии для внешних API, версий SDK, цен, статистики и состояния продуктов. Добавлены `external_contracts_verified` (`[Verified Live YYYY-MM-DD]`) в HSDF / `spec-architect` / `code-critic` (`HIGH` `BLOCK` для непроверенных `S1` внешних API), сигнал `LIVE_CHECK_REQUIRED` для офлайн-субагентов `TypeName="research"`, 3-уровневая матрица свежести (`<=3m` API/SDK/цены/фичи, `<=6–12m` бенчмарки/регуляторика, `<=24m` макро) и обязательная проверка эволюции продукта/changelog (`v1→v2`, закрытия, ребрендинги) в EN и RU.
- **Режим `/kit-bootstrap --greenfield` и маршрутизация `TypeName="self"`**: пустые папки без `.git` и файлов инструкций авто-переключаются в `--greenfield` (при приоритете `--migrate`), направляя веб-исследования в сетевых субагентов `TypeName="self"` вместо офлайн-`TypeName="research"` и запрещая тег `[VERIFIED]` по сырым сниппетам.
- **Усиление `Stop`-хука, вотчдога и парсера шелла (`178` тестов)**: добавлены non-`/swarm` гарды `dangling_question` (`stop_guard_checks.py`, линейные regex) и `raw_dump`/post-alert; построчные смещения JSONL, дочитывание `transcript_full.jsonl` до `exit 11` и пред-проверка завершённых детей (`watch_transcript_io.py`); атомарный разбор вложенных `$(...)`/`${...}` в двойных кавычках (`shell_tokens.py`) и линейная рекурсивная проверка подстановок и unquoted heredoc (`shell_scan_ops.py`, `shell_subst_guard.py`).

### `v3.2.0` — Go-To-Market, Клиентский успех, оркестрация Трека 7 и бизнес-`--deep-kb`
- **Скиллы `/kit-gtm` и `/kit-clients` (`skills/kit-{gtm,clients}/`)**: авто-активируемые и ручные 4-фазные коммерческие воркфлоу — `/kit-gtm` (ICP/Anti-ICP, пирамида сообщений, эксперименты `ICE`/`RICE`, GM-окупаемость CAC в `business_calc.py`, воронка `MEDDPICC`/`BANT`, 4-недельный запуск + опциональные мосты Zoho CRM/Bigin/HubSpot/Canva/Docs/Sheets) и `/kit-clients` (онбординг 30/60/90 с `TTFV`, `Account Health Score` `Green`/`Yellow`/`Red`, `Save-Play`, QBR, `Scope-Guard`/Change Order, расчёт `NDR` через `business_calc.py`, защита `.agents/rules/11-*` и ПДн + опциональные мосты Zoho CRM/Bigin/Atlassian/Any.do/Docs/Sheets) со шлюзом `business-critic` (`VERDICT: APPROVE`).
- **Оркестрация Трека 7 (`skills/kit-orchestration/references/track-7-business.md`)**: сквозной бизнес-конвейер `/kit-research -> /kit-strategy -> /kit-gtm -> /kit-clients` через `Wave 0` (единицы, конфиденциальность), `Wave 1` (`S1` `<frontier-model> (High)` на `finance-modeler`, прайсинге и SLA) и `Wave 2` (`business-critic` `Zero-Fix-On-Audit`).
- **`15` пресетов `/kit-roles` и бизнес-`--deep-kb`**: добавлены пресеты `gtm-growth-strategist.md` и `client-success-lead.md` (`15` пресетов в `/kit-roles`), а `/kit-bootstrap --deep-kb` получил классификацию `workspace_profile: code | hybrid | business-repo` с опциональной сверкой `business_calc.py` / `business-critic`.

### `v3.1.0` — Набор для исследования рынка, стратегии и детерминированного финмоделирования
- **Протокол бизнес-строгости (`rules/30-domain-business-rigor.md`, `trigger: model_decision`, `0` стартовых токенов тела)**: закрепляет теги `[VERIFIED]` / `[ESTIMATED]` / `[ASSUMED]` (`UNKNOWN` при отсутствии опоры), пометку устаревших данных, правило невоскрешения `Hypothesis Ledger`, редакцию `.agents/rules/11-*` / ПДн, `NON-BINDING PROPOSAL` и эскалацию `S1` `<frontier-model> (High)`.
- **Детерминированный финкалькулятор (`scripts/business_calc.py`, `379` LOC stdlib Python >=3.8)**: подкоманды `unit-economics` (GM-скорректированный CAC payback, защита `churn=0`, 5-строчная матрица чувствительности), `runway-pnl` (`bear`/`base`/`bull` на 1..36 мес., `break_even_month`, `runway_months`, `peak_funding_need`, `NDR`) и `tam-sam-som` (bottom-up + проверка расхождения `>25%`), с отклонением `NaN` и нулевых знаменателей.
- **Скиллы `/kit-research` и `/kit-strategy` (`skills/kit-{research,strategy}/`)**: авто-активируемые и ручные воркфлоу для 5-фазного исследования рынка/конкурентов/VoC и планирования Lean/JTBD/GTM/OKR/AARRR/Pre-Mortem + 3-сценарного моделирования, с опциональными мостами без затрат (`Tavily`, `Firecrawl`, `Semrush`, `Notion`, `Stripe`, `Google Sheets`, `Looker`, `Databricks`).
- **Агент `business-critic` и `13` пресетов `/kit-roles`**: read-only `agents/business-critic.md` (`[read_file, run_command, manage_task, send_message]`, ноль `edit_file`/`write_file`, порог `>=80%`) и 3 новых пресета ролей (`market-researcher.md`, `finance-modeler.md`, `business-critic.md`).

### `v3.0.0` — Органическое проектирование и сквозная верификация цикла
- **Органический `/kit-brainstorm` (`Organic Ideation Gate`)**: авто-триггер 4-фазной генерации (`Elephant` `>=3` варианта -> свежий взгляд `Goldfish` -> Адаптивный шлюз владельца -> `3-Gate Nygard ADR` / `generative_ui` / `HSDF`) в `rules/00`, `rules/01`, `spec-architect` и `skills/kit-brainstorm/SKILL.md`.
- **Шлюз визуальной и дизайн-критики (`rules/28`, `qa-user-tester`)**: обязательная проверка 4 состояний UI (`empty`, `loading`, `error`, `overflow`), 3 вьюпортов (`1920x1080`, `768x1024`, `375x667`), контраста WCAG, `CLS`, прототипов `generative_ui` и живой проверки через `browser` с подтверждением в `BROWSER_HOST_FACTS`.
- **Свежий взгляд `Goldfish Pass` (`public-surface-sync`)**: аудит обновлённых поверхностей `api:`, `user_docs:`, `README` и `--help` с позиции внешнего пользователя без скрытого контекста.
- **Матрица негативных API-контрактов, пре-чек зависимостей и `Hypothesis Ledger` (`rules/20`, `rules/02`, `rules/03`, `security-auditor`, `incident-verifier`)**: детерминированные отказы `400/422/401/403/404/409/408/429/504`, контроль lockfile/typosquatting/install-хуков/CVE, доказательная матрица сравнения и правило невоскрешения `FALSIFIED`-гипотез.
- **`Pre-Push Changelog Gate` (`rules/00`)**: обязательная проверка перед push, гарантирующая обновление секций Changelog в `README.md`, `README.ru.md` и `ru/README.md` для каждого `MINOR` и `MAJOR` (`patch == 0`) релиза.

### `v2.14.0` — Адаптивный шлюз владельца и финальные синтез-артефакты БЗ
- **Адаптивный шлюз подтверждения (`Phase 2.5`)**: тихий пропуск при уверенности `>=90%` или один пакетный чекпоинт `ask_question` (`2–5` пунктов) со штампом `[Verified by Owner YYYY-MM-DD]`.
- **Пост-`APPROVE` артефакты синтеза**: генерация `.agents/knowledge/BRIEF.md` и `DEEP-DIVE.md` строго на основе верифицированных файлов БЗ.
- **Проверка понимания с нуля (`Cold-Start`)**: сопряжение Раунда 1 (`Fact Critic`) со слепым Раундом 2 (`Cold-Start Reader` + `Comprehension Assessor`).

### `v2.13.0` — Глубокий онбординг БЗ (`--deep-kb` / `--init`)
- **Мультиагентный пайплайн первичной БЗ**: `Index Surveyor` -> параллельные `Code Researchers` (`<=60%` CPU/RAM) -> `KB Editor` для репозиториев с нулевой документацией.
- **Двухраундовая верификация**: разделение проверки фактов против живого кода (Раунд 1) и слепой оценки полноты/понятности (Раунд 2) при `Zero-Fix-On-Audit`.
- **Структурированный учёт неясностей**: классификация `DEAD_VS_LIVE`, `UNDOCUMENTED_WHY`, `EXTERNAL_CONTRACT` и `OWNERSHIP_BOUNDARY` в `UNRESOLVED_AMBIGUITIES`.

### `v2.12.0` — Stop-хук координатора `/swarm` и усиление оркестрации
- **Детерминированный `Stop`-хук `/swarm` (`swarm-stop-guard.py`)**: предотвращает молчаливые зависания `NO_TOOL_CALL` координатора при 0 лишних токенах и безопасном пропуске Q&A/итогов/воркеров.
- **`Tool-first` `open_board` и ротация контекста**: строгий порядок вызовов инструментов `/swarm` до вывода `open_board` и ротация/эскалация координатора свыше `~150K` токенов.
- **Защита и проактивная уборка**: интеграция `swarm_monitor` и правила очистки субагентов после волн и при `>=10–15` записях.

### `v2.11.0` — Пост-`APPROVE` синхронизация публичных поверхностей и Zero-Waste Gate
- **Условная фаза `Post-APPROVE Public Surface Sync`**: обновление `external_surfaces:` (`api:`, `user_docs:`, `--help`) пресетом `#10` (`public-surface-sync`) с мини-ревью `code-critic` до коммита.
- **Шлюз нулевых потерь (`Level A / Level B`)**: пропуск с `0` токенов при `external_surfaces: none` или сугубо внутреннем диффе.
- **Авто-детект при онбординге**: автоматическое заполнение `external_surfaces:` в ходе `/kit-bootstrap`.

### `v2.10.0` — Усиление вотчдога, quote-aware парсер шелла и двунаправленный протокол дрейфа
- **Персистентный сессионный `mpm-live-watch.py` (`10..20`)**: добавлены `--checkpoint`, `--after-epoch`, скользящий `12: ERROR_LOOP`, гибридный `19: NO_WRITE_TILT` (`--deliverable`) и `20: WRITE_REWRITE_LOOP`.
- **Quote-aware лексер шелла (`shell_tokens.py`)**: точный разбор команд, heredoc и редиректов для `PreToolUse`-гарда.
- **Двунаправленный `JUSTIFICATION_CHECK`**: замена слепого завершения при мягком дрейфе на 1-ходовую проверку доказательств (`1x EXTEND` или `kill` + `PROMOTE_MAKER`).

<details>
<summary>Более ранние минорные и мажорные релизы (v2.0.0 – v2.9.0)</summary>

- **`v2.9.0`**: библиотека пресетов ролей `/kit-roles` (`role_preset:` для 3 движков), изолированные `agents/{code-critic,incident-verifier,security-auditor}.md` и стековые гайды `/kit-architecture`.
- **`v2.8.0`**: единая матрица чувствительных доменов `S1`/`S2` (`<frontier-model> (High)`), `/kit-orchestration` (Треки 4–6), `Wiki Analyst pro` и эхо `open_board` в `/swarm`.
- **`v2.7.0`**: облегчённый пайплайн траблшутинга прод-инцидентов (`Collector -> Validator/Analyst -> Strong Reviewer`).
- **`v2.6.0`**: `Background Task Drain`, пост-приёмочная уборка субагентов, `exit 18` для осиротевших задач и защита `shell_heredoc_write`.
- **`v2.5.0`**: фоновая 3-агентная синхронизация БЗ (`run_workflow` в `wiki_sync_workflow.py`).
- **`v2.4.0`**: непрерывный `mpm-live-watch` без поллинга (коды `16`/`17`, `--follow-children`) и `600s` предохранитель.
- **`v2.3.0`**: переносимая обёртка `mpm-py` (`uv`/`virtualenv`/`conda`/`pyenv`), флаги `--doctor`/`--migrate` и гайд миграции с `v1.x`.
- **`v2.2.0`**: предварительный `T1`-фильтр тривиальных задач, жёсткие вето и `PROMOTE_REVIEWER`.
- **`v2.1.0`**: `Contract-First DISPATCH`, замороженные `acceptance_checks` и предварительная эскалация `T3`.
- **`v2.0.0`**: `PreToolUse` Deletion Shield (`hooks.json`), `mpm-git-guard.py`, непрерывный ОС-вотчдог и локальные коммиты `teamwork`.

</details>

---

## 11. Благодарности, атрибуция и лицензия MIT

### Источники идей и благодарности
- **[Bob Matsuoka (`@bobmatnyc`)](https://github.com/bobmatnyc)** и контрибьюторы проектов [**`claude-mpm`**](https://github.com/bobmatnyc/claude-mpm), [**`claude-mpm-agents`**](https://github.com/bobmatnyc/claude-mpm-agents) и [**`claude-mpm-skills`**](https://github.com/bobmatnyc/claude-mpm-skills) — за разработку концепций табличного Caveman-сжатия промптов, структурированного формата делегирования HSDF, 5-фазной систематической отладки, контекстно-изолированного ревью `code-critic` с порогом уверенности, инспекции анти-тавтологичности тестов, типизированной ограниченной памяти и 7-секционных слепков передачи сессий.
- **Michael Nygard** — за формат легковесных архитектурных записей (ADR), дополненный здесь 3-критериальным входным фильтром.
- **Bertrand Meyer** — за принципы Design by Contract (предусловия, постусловия, инварианты), лежащие в основе 3-уровневой пирамиды контрактного тестирования.

### Лицензия
Распространяется под лицензией [MIT License](LICENSE). Copyright (c) 2026 Contributors.
