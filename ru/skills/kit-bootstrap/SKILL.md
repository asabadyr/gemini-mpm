---
name: kit-bootstrap
description: "Инициализация, обновление или миграция Проектного Адаптера Antigravity (--lite для библиотек и CLI, --full для продакшен-платформ и мультисервисов, --migrate для миграции правил без потерь из других агентов, --deep-kb для мультиагентного глубокого онбординга БЗ с адаптивным шлюзом владельца Phase 2.5, двухраундовой проверкой фактов и Cold-Start понимания, а также артефактами BRIEF.md + DEEP-DIVE.md) путём сканирования стека, унаследованных правил и истории Git."
---

# `/kit-bootstrap` — Генератор и мигратор Проектного Адаптера (`--lite` | `--full` | `--migrate` | `--deep-kb`)

Разворачивает, аккуратно объединяет или мигрирует без потерь тонкий **Проектный Адаптер Уровня 2** (`GEMINI.md` или `AGENTS.md`, `.agents/rules/10-*`, `.agents/knowledge/*`) за ~90 секунд, оставляя **Универсальное Ядро Уровня 1** внутри глобального плагина `agy-mpm-core-ru` (`agy-mpm-core`).

## Режимы работы и авто-переключение
- **`--lite`**: Отдельная библиотека, CLI-утилита, набор скриптов или небольшой сервис (`<5` модулей, без кластерных/облачных ловушек деплоя).
- **`--full`**: Продакшен-сервис, монорепо/мультирепо, инфраструктура K8s/облака или закрытый клиентский/мульти-тенантный контур.
- **`--migrate`**: Исчерпывающее обнаружение, триаж и консолидация без потерь уже существующих правил и файлов инструкций любых ИИ-агентов.
- **`--deep-kb`**: Мультиагентный глубокий онбординг базы знаний (алиас `/kit-wiki-sync --init`) для крупных существующих кодовых, гибридных (`hybrid`) и бизнес-репозиториев (`business-repo`) с нулевой предыдущей документацией/памятью ИИ. Сначала разворачивает каркас `--full`/`--migrate`, если его нет, а затем запускает [`./references/deep-kb-onboarding.md`](./references/deep-kb-onboarding.md) (`Index Surveyor` с детектом `workspace_profile` -> параллельные `Code`/`Business Researchers` с логом `UNRESOLVED_AMBIGUITIES` -> **Phase 2.5 Адаптивный шлюз владельца** [тихий пропуск при уверенности `>=90%`; иначе 1 сгруппированное подтверждение `<90%`, тег `[Verified by Owner YYYY-MM-DD]`] -> `KB Editor` -> **Раунд 1 Fact Critic / `business-critic`** + **Раунд 2 слепой Cold-Start Reader & Comprehension Assessor** -> **пост-`APPROVE` `.agents/knowledge/BRIEF.md` + `DEEP-DIVE.md`**).
- **Защитное авто-переключение**: Если при сканировании обнаружены любые существующие файлы инструкций или правил (`GEMINI.md`, `CLAUDE.md`, `.cursorrules`, `.agents/rules/*.md` и др.), `/kit-bootstrap` **автоматически повышает режим до `--migrate`**, предотвращая случайную перезапись или задвоение правил!

---

## Обязательные правила безопасности и анти-дублирования (`🔴`)
1. **Нулевое дублирование правил (инвариант `realpath`)**: Antigravity дедуплицирует правила по `realpath`, глобальные и проектные правила суммируются. **НИКОГДА** не копируйте файлы ядра (`00..04`, `20..28`) в `<workspace>/.agents/rules/`, пока активен плагин `agy-mpm-core-ru` (`agy-mpm-core`). В командных репо создавайте симлинки `ln -s` или отключайте плагин.
2. **Шлюз резервного копирования без потерь (Lossless Backup Gate)**: До создания или изменения любых файлов адаптера скопируйте каждый обнаруженный файл инструкций с сохранением относительных путей в `<appDataDir>/brain/<conversation-id>/scratch/rule-migration-backup/`.
3. **Неприкосновенность грязного рабочего дерева**: Проверяйте `git status -s` строго в режиме чтения; никогда не откатывайте и не индексируйте существующие изменения пользователя.

---

## Шаг 1: Быстрое Read-Only сканирование проекта и правил

### 1. Проверка Git-топологии
- Проверьте, существует ли корневой `<workspace>/.git` (`Single/Monorepo Git Root`) или же репозитории `.git` лежат в дочерних подкаталогах `<workspace>/*/.git` (`Multi-Repo Non-Git Umbrella` — критично для протокола субагентов `Workspace: inherit`!).

### 2. Сканирование стека, тулчейна и публичных поверхностей
- Проверьте маркерные файлы: `package.json` + lock-файл, `tsconfig.json`, `pyproject.toml` / `uv.lock`, `go.mod`, `Cargo.toml`, `Makefile` / `.mise.toml` / `Taskfile.yml`, `Dockerfile` / `docker-compose.yml`, манифесты Kubernetes YAML / Helm / Terraform `.tf` и конфиги CI (`.github/workflows/`, `.gitlab-ci.yml`, `bitbucket-pipelines.yml` и т.д.).
- **Авто-детект профиля рабочего пространства (`workspace_profile: code | hybrid | business-repo`)**: проверьте наличие бизнес-/GTM-/клиентских директорий (`pitch/`, `financials/`, `pricing/`, `gtm/`, `sales/`, `customers/`, `proposals/`, `qbr*`, `sla*`, `clients/`, `finance/`) и табличных моделей (`.csv`, `.xlsx`). Классифицируйте пространство как `code` (только код/инфра), `hybrid` (код + бизнес-/финансовые/GTM-артефакты) или `business-repo` (бизнес-, стратегический или клиентский репозиторий без прод-кода) для маршрутизации срезов и шлюзов `--deep-kb`.
- **Авто-детект `external_surfaces:` (`v2.11.0`)**: просканируйте репозиторий на наличие публичных API-контрактов (`openapi.*`, `swagger.*`, `*.proto`, GraphQL-схемы, gateway-доки) и пользовательской документации/поверхностей (CLI `--help`/man, `docs/user*`, гайды онбординга, `locales/`/`i18n/`, внешние UI-справки). Если найдены — подготовьте значение `api: <пути> | user_docs: <пути>` для плейсхолдера `{{EXTERNAL_SURFACES}}`; если публичных API/доков нет — задайте `none` (активирует мгновенный `Zero-Waste Skip Gate`).
- Выполните `git log --oneline -20` (в корневом `.git` или в 2–3 основных подрепозиториях) для определения конвенций веток и релизов.

### 3. Исчерпывающий поиск существующих правил всех агентов
Просканируйте рабочее пространство на наличие всех файлов инструкций ИИ-ассистентов:
- **Antigravity / Gemini**: `GEMINI.md`, `AGENTS.md` (в корне и подкаталогах), `.agents/rules/*.md`, устаревшие `.agents/workflows/*.md`.
- **Claude Code**: `CLAUDE.md`, `.claude/**`.
- **Cursor**: `.cursorrules`, `.cursor/rules/**`.
- **Windsurf / Codeium**: `.windsurfrules`.
- **OpenAI / Codex и другие агенты**: `CODEX.md`, `.remember/**`.
- **Общая документация**: разделы с правилами для ИИ/агентов в `CONTRIBUTING.md`.

### 4. Выбор режима
- Если пользователь явно указал `--migrate` ИЛИ на Шаге 1.3 найден хотя бы один файл правил, переходите в режим **`--migrate`**.
- Иначе выберите `--lite` (компактная библиотека/утилита) или `--full` (многомодульный проект, кластер или облачный деплой).

---

## Шаг 2: Бэкап без потерь и матрица триажа на 4 корзины

В режиме `--migrate` (а также при обновлении существующего адаптера):

### 1. Резервная копия без потерь
Скопируйте все обнаруженные файлы инструкций один в один с сохранением относительных путей в:
`<appDataDir>/brain/<conversation-id>/scratch/rule-migration-backup/`
*(например: `scratch/rule-migration-backup/GEMINI.md`, `scratch/rule-migration-backup/.cursor/rules/api.md`).*

### 2. Матрица триажа на 4 корзины
Распределите найденные правила по 4 корзинам и подготовьте сводку для пользователя:

| Корзина | Тип содержимого | Действие при миграции | Целевое назначение |
|---|---|---|---|
| **Корзина 1: Дубликаты Универсального Ядра** | Общие запреты, правила clean-code/LOC/DRY/OOP, правило 3 попыток, покрытие item-by-item, защита грязного Git WIP, паттерны секретов, лестница Maker-Checker, анти-тавтология тестов | **ОПУСТИТЬ / УДАЛИТЬ ДУБЛЬ** (уже активны глобально из `agy-mpm-core-ru` `00..04`, `20..28`) ради экономии токенов промпта | Не включаются в адаптер репозитория |
| **Корзина 2: Поведенческие конфликты** | Правила, противоречащие базовой безопасности (авто-коммиты без стейджинга, обход верификации, затирание чужого WIP, требование мокать сам SUT) | **ПОДСВЕТИТЬ И РАЗРЕШИТЬ** через вопрос пользователю (по умолчанию сохранять безопасное поведение ядра с учётом реальной специфики репо) | Согласованное правило в адаптере |
| **Корзина 3: Постоянная идентичность и Red Lines** | Назначение проекта, карта директорий/подпроектов, поле `external_surfaces:` (`api: ... \| user_docs: ...` или `none`), канонические команды (`install`, `lint`, `typecheck`, `test`, `build`), топ 3–5 жёстких `🔴` запретов, скоростная 5-ролевая матрица профилей `Роль -> Точная модель + Effort` (`teamwork`/`swarm` + `Promote-on-Review`), единая матрица чувствительных доменов `S1` и эскалатор `S2` (`frontier High` без даунгрейда на бэкфиллы), отвод детерминированных правок 1–3 файлов мимо `teamwork`, предпочтение `/swarm` + `open_board` при важности живой UI-видимости воркеров, скилл `kit-orchestration` (Треки 4–6), пре-триаж ролей `/kit-roles` (`role_preset:` для всех 3 движков, вкл. `public-surface-sync.md` + read-only агенты `code-critic`, `incident-verifier`, `security-auditor`), пре-триаж сложности (`T0 Simple Q&A` vs `teamwork`/`swarm` Research/Audit и `T0 Circuit-Breaker`), пайплайн прод-инцидентов (`03` §5: `Collector` с `LIMIT`/редакцией секретов -> `Validator/Analyst` -> `Strong Reviewer`), Tool-First `open_board` + `swarm_pane` + `Stop`-хук `swarm-stop-guard.py` + `swarm_monitor` (`~15m` засыпание) + ротация/эскалация координатора `>150K` в `/swarm`, `Zero-Fix-On-Audit`, условная синхронная фаза `Post-APPROVE Public Surface Sync` (`Zero-Waste Skip Gate`), прозрачность по вехам и вложенные ссылки `[Role](conversation://<child-id>)` на листья `teamwork` (проверка транскриптов потомков на статус-запросах вместо трактовки тишины `Sentinel` в `waiting_for_dependents` как зависания), единый сессионный `mpm-live-watch v2.10.0` (`--parent-transcript --follow-children --checkpoint`, коды `10..20` вкл. `WRITE_REWRITE_LOOP 20`, скользящий `ERROR_LOOP 12`, гибридный `NO_WRITE_TILT 19` с `--no-write-sec`/`--deliverable`, UUID-изоляция `18`, безопасный `mktemp -d`, проверка `manage_task(list)` в Mode 3 и двунаправленный `JUSTIFICATION_CHECK` -> `1x EXTEND`/`--after-epoch` или `HALT`) + `600s` предохранитель в оркестраторах при 0 `schedule` на Main Agent (`Send Now`/`Alt+M`, `Send Immediately`, `/btw`, `Cmd+D`), `Task Drain`, проактивная по-волновая и при `>=10–15` записях уборка `manage_subagents(kill)` (оставлять лишь `running` / `WARM_FIX`, никогда не убивать активный `Sentinel` в `teamwork` пока работают внуки), `Deploy/Verify Runner`, запрет записи в репо для read-only проверяющих, гард `shell_heredoc_write` (`PreToolUse`), Pre-Wave снимок и Kill Switch, безопасный ограниченный параллелизм `<=60%` CPU/RAM (`v2.10.1`, запрет голого `pytest -n auto`, квота `1/K` на субагента), `Read-Once` & `read_anchors`, фоновый `kit-wiki-sync` (`Wiki Analyst pro`) после `APPROVE` | **ПЕРЕНЕСТИ И СЖАТЬ** в тонкий постоянно активный файл инструкций | `<workspace>/GEMINI.md` (или `<workspace>/AGENTS.md`) без YAML-фронтматтера (`~1.8–3.8 KB`) |
| **Корзина 4: Ops, подпроекты, база знаний и воркфлоу** | Пайплайны CI/CD, выкатка в K8s/облако, маппинг namespace, скрипты секретов, ловушки БД, специфика подпапок, конфиденциальность, архитектурные знания | **РАЗДЕЛИТЬ И СТРУКТУРИРОВАТЬ** по специализированным правилам, базе знаний и современным скиллам | `.agents/rules/10-project-operations.md` (`model_decision`), опциональный `11-project-confidentiality.md` (`always_on`), опциональный `12-<subproject>.md` (`trigger: glob` + `globs: "**/<subdir>/**"`), `.agents/knowledge/{00-INDEX,memories,active-tasks,postmortems}.md`; конвертировать `.agents/workflows/*.md` в `.agents/skills/<name>/SKILL.md` |

---

## Шаг 3: Единое подтверждение через `ask_question`

Покажите структурированную сводку сканирования и вызовите `ask_question` **ровно один раз** перед записью файлов в рабочее пространство:

1. **Профиль адаптера и план миграции**:
   - Для `--migrate`: список найденных файлов, отброшенные дубликаты Корзины 1, разрешённые конфликты Корзины 2 и структура файлов Корзин 3 и 4.
   - Для чистых `--lite` / `--full`: Git-топология, распознанный стек, канонические команды и предлагаемые красные линии (`Red Lines`).
2. **Режим совместной работы с репозиторием**:
   - `(Recommended) Соло / Antigravity-репозиторий`: Закоммитить тонкий Проектный Адаптер прямо в Git проекта.
   - `Персональный оверлей поверх общего репозитория`: Добавить `GEMINI.md` и `.agents/` в `.git/info/exclude` ТОЛЬКО если `<workspace>/.git` существует как реальная Git-директория (в зонтичных мультирепо без `.git` не создавать) для нулевого следа в командном Git.
   - `Мульти-инструментальная команда (Claude + Cursor + Antigravity)`: Создать единый корневой `AGENTS.md` + `.agents/rules/10-*` и компактные указатели для остальных инструментов.
   - `Командный репозиторий с уже существующими .agents/rules/`: Предупредить о суммировании правил по `realpath`; рекомендовать оставить правила репозитория и отключить глобальный плагин `[agy-mpm-core](customization://agy-mpm-core)` для этого проекта, никогда не копируя файлы ядра.
3. **Включить ли `11-project-confidentiality.md`?**: (`always_on` правила неразглашения для закрытых, клиентских и облачных проектов).
4. **Матрица `Роль -> Точная модель + Effort` и контроль вотчдога**: Подтвердите сохранение или настройку скоростной 5-ролевой матрицы (`Оркестратор`, `Исследователь/Аналитик`, `Разработчик/Тестировщик`, `Ревьюеры всех видов`, `Постановщик задания`) для `teamwork`/`swarm`, блокировки чувствительных доменов `S1`/`S2` на `<frontier-model> (High)` (`02` §4), маршрутизации Треков 4–6 в `/kit-orchestration`, отвода детерминированных правок 1–3 файлов мимо `teamwork` (`Mode 3` / `/swarm`), предпочтения `/swarm` + `open_board` при важности живой UI-видимости воркеров, порядка Tool-First `/swarm` `open_board` (`swarm add/model/post_message` + `swarm_wait` ДО текста запуска + `open_board`) + `swarm_pane` + `Stop`-хука `swarm-stop-guard.py` + `swarm_monitor` (`~15m` засыпание) + ротации `/swarm` (`~150K` токенов / `~250–300` шагов / после компакции -> `/kit-handoff pause` или `/compact` + координатор `pro High`), пре-триажа сложности и `T0 Circuit-Breaker`, единого персистентного `mpm-live-watch` (`--checkpoint --follow-children`, коды `10..20` вкл. скользящий `ERROR_LOOP 12`, гибридный `NO_WRITE_TILT 19` `--no-write-sec`/`--deliverable`, `WRITE_REWRITE_LOOP 20`) + проверки `manage_task(list)` до сна + протокола `JUSTIFICATION_CHECK` + `600s` предохранителя строго в фоновых оркестраторах (0 таймеров на Main Agent; Queue Mode -> `Send Now` `Alt+M`, `Send Immediately`, `/btw`, `Cmd+D`), `Task Drain`, проактивной по-волновой и при `>=10–15` записях уборки `manage_subagents(kill)` (кроме активного `Sentinel` в `teamwork`), запрета записи в репо для `code-critic`, веховых и вложенных листовых ссылок `conversation://<id>` и pre-wave снимка при настройке мультиагентных воркфлоу.

Дождитесь ответа пользователя перед созданием или правкой файлов проекта.

---

## Шаг 4: Генерация и заполнение Проектного Адаптера

Прочитайте шаблоны из `./resources/` и запишите конкретные значения проекта (не оставляйте ни одного незаполненного плейсхолдера `{{...}}` или `<...>`!):

### A. Базовые файлы адаптера
1. **`<workspace>/GEMINI.md`** (из [`./resources/GEMINI.lite.md`](./resources/GEMINI.lite.md) или [`./resources/GEMINI.full.md`](./resources/GEMINI.full.md), либо `<workspace>/AGENTS.md` для мульти-инструментальных команд):
   - **Строго чистый Markdown — БЕЗ YAML-фронтматтера** (никакого блока `---` в начале файла).
   - Target `~1.8–3.8 KB`: описание проекта + пометка о связке с `agy-mpm-core-ru`, топ 3–5 `🔴` запретов проекта, таблица директорий/подпроектов, канонические команды, заполненный плейсхолдер `{{EXTERNAL_SURFACES}}` (`external_surfaces: api: ... | user_docs: ...` или `none` с Шага 1.2), блок ссылок `.agents/knowledge/` с подсказкой Knowledge-First Subagent Boot (`knowledge_refs`, `role_preset:` из `/kit-roles`, `read_anchors`, протокол `Read-Once` и свобода чтения по референсам кода), условная синхронная фаза `Post-APPROVE Public Surface Sync` (`Zero-Waste Skip Gate` -> `public-surface-sync.md`), обязательный фоновый 3-агентный воркфлоу синхронизации вики `kit-wiki-sync` после `APPROVE`/`PASS` (`04` §5, `Wiki Analyst pro`) и скоростная 5-ролевая матрица профилей `Роль -> Точная модель + Effort` (для `teamwork` / `swarm`, с единой матрицей `S1`/`S2` на `frontier High`, отводом 1–3 файлов мимо `teamwork`, предпочтением `/swarm` + `open_board` для живой UI-видимости, скиллом `kit-orchestration` для Треков 4–6, порядком Tool-First `open_board`, `swarm_pane`, `Stop`-гардом `swarm-stop-guard.py`, `swarm_monitor` defense-in-depth с оговоркой о `~15m` засыпании и ротацией/эскалацией координатора `>150K` в `/swarm`, пре-триажем сложности и `T0 Circuit-Breaker`, пайплайном прод-инцидентов `03` §5 с `LIMIT` и редакцией секретов в `Data Collector`, `Promote-on-Review`, `Zero-Fix-On-Audit` `🔴`, прозрачностью по вехам и вложенными листовыми ссылками `conversation://<id>`, единым сессионным `mpm-live-watch v2.10.0` с `--checkpoint`, кодами `10..20` [`WRITE_REWRITE_LOOP`, скользящий `ERROR_LOOP`, гибридный `NO_WRITE_TILT` с `--deliverable`, UUID-изоляция `18`, безопасный `mktemp -d`], проверкой `manage_task(list)` в Mode 3 и протоколом `JUSTIFICATION_CHECK` + 600s предохранитель в оркестраторах при 0 `schedule` на Main Agent с советами `Send Now`/`Alt+M`/`Send Immediately`/`/btw`/`Cmd+D`, `Task Drain`, проактивной по-волновой и при `>=10–15` записях уборкой субагентов [кроме активного `Sentinel`], `Deploy/Verify Runner`, запретом записи в репо для read-only проверяющих `code-critic`/`incident-verifier`/`security-auditor`, `shell_heredoc_write`, безопасным параллелизмом `<=60%` CPU/RAM (`v2.10.1`, запрет голого `pytest -n auto`) и Pre-Wave снимком в режимах `--full` и `--migrate`).
2. **`<workspace>/.agents/knowledge/memories.md`** (из [`./resources/memories.template.md`](./resources/memories.template.md)):
   - Заполните 3–5 проверенными фактами с Шага 1 (топология, тест-раннер, контур деплоя) в рамках стандартной 5-секционной `FIFO`-структуры (`CRITICAL`, `Environment`, `Decisions`, `Patterns`, `Gotchas`, общий размер `<=4 KB`).
3. **Интеграция с Git**:
   - Если выбран `Персональный оверлей`: допишите `GEMINI.md`, `AGENTS.md` и `.agents/` в `<workspace>/.git/info/exclude` ТОЛЬКО при наличии реальной Git-директории `<workspace>/.git` (никогда не создавайте искусственный `.git/info/exclude` в корне зонтичного мультирепо без `.git`!).
   - Если выбран `Соло / Команда` и `<workspace>/.git` существует: добавьте `.agents/handoffs/` и `.agents/teamwork/` в `<workspace>/.gitignore` (идемпотентно, сохранив существующие строки).

### B. Расширенные файлы для `--full` и `--migrate`
1. **`<workspace>/.agents/rules/10-project-operations.md`** (из [`./resources/10-project-operations.template.md`](./resources/10-project-operations.template.md)):
   - `trigger: model_decision` — пайплайны CI/CD, безопасные команды деплоя в K8s/облако, соответствие папок и namespace, скрипты работы с секретами и аналитические ловушки БД.
2. **`<workspace>/.agents/rules/11-project-confidentiality.md`** *(если выбран)* (из [`./resources/11-project-confidentiality.template.md`](./resources/11-project-confidentiality.template.md)):
   - `trigger: always_on` — изоляция соседей по облачному проекту, защита имён клиентов/тенантов/ПДн и неразглашение внутреннего стека.
3. **Правила подпроектов `<workspace>/.agents/rules/12-<subproject>.md`** *(при необходимости)*:
   - `trigger: glob` + `globs: "**/packages/backend/**"` — используйте точный ключ YAML-фронтматтера Antigravity во множественном числе (`globs:`) с единой строкой паттернов в кавычках через запятую, обязательным префиксом `**/` и без фигурных скобок `{a,b}` (никогда не пишите ключ `glob` в единственном числе без `s`!).
4. **Файлы базы знаний `<workspace>/.agents/knowledge/{00-INDEX.md, active-tasks.md, postmortems.md}`** (из [`./resources/00-INDEX.template.md`](./resources/00-INDEX.template.md), [`./resources/active-tasks.template.md`](./resources/active-tasks.template.md), [`./resources/postmortems.template.md`](./resources/postmortems.template.md)):
   - Создайте недостающие файлы; если `00-INDEX.md` уже существует — аккуратно объедините таблицы авторитетности и ссылки.
5. **Конвертация устаревших воркфлоу**:
   - Если обнаружены унаследованные файлы `.agents/workflows/<name>.md`, перенесите их в `.agents/skills/<name>/SKILL.md` с валидным фронтматтером (`name`, `description`).

---

## Шаг 5: Обязательный аудит миграции без потерь (`code-critic`)

При миграции существующих правил или объединении с имеющимся адаптером:
1. Вызовите контекстно-изолированного субагента **`code-critic`** (`Model="pro"` или `inherit`, `Effort: High`; напомните соблюдать `Read-Once`, `Grep-Before-Read` и свободный проход по кодовым ссылкам):
   - Передайте путь к бэкапу `<appDataDir>/brain/<conversation-id>/scratch/rule-migration-backup/` и список новых файлов адаптера.
   - Задача аудита — сверить новые файлы с оригиналами до миграции и подтвердить:
     - **0 потерянных проектных инвариантов или красных линий (`Red Lines`).**
     - **0 пропущенных канонических команд сборки, тестов или выкатки.**
     - **0 утерянных критических регулярных выражений, маппингов namespace или архитектурных ссылок.**
     - **0 скопированных дубликатов Универсального Ядра внутри `.agents/rules/`.**
2. Если `code-critic` вернул `BLOCK` или `WARN` из-за пропущенных инвариантов, доработайте файлы адаптера и повторите проверку до завершения задачи.

---

## Шаг 6: Финальная верификация и отчёт
1. Проверьте точный размер файлов в байтах через `wc -c`: каждый файл `.agents/rules/*.md` обязан быть строго `<24,000` байт.
2. Проверьте синтаксис фронтматтера (`GEMINI.md` **не должен** иметь YAML-фронтматтера; все файлы правил обязаны содержать валидный `trigger:`).
3. Выполните `git status -s`, убедившись в чистоте границ изменений.
4. Выведите кликабельные ссылки `file://` на все созданные/обновлённые файлы адаптера и краткую итоговую сводку.

---

## Чеклист миграции существующих проектов на `v2.3.0` – `v2.14.0`

При миграции или обновлении проектного адаптера до версии `v2.3.0` – `v2.14.0`:
1. **Обёртка `mpm-py` в `PreToolUse`**: убедитесь, что хук Deletion Shield в `hooks.json` запускается через обёртку `scripts/mpm-py scripts/destructive-cmd-guard.py` (автоматически при обновлении плагина `agy-mpm-core` / `agy-mpm-core-ru`). В проектном `GEMINI.md` обновите вызовы скриптов гарда на `<mpm-scripts>/mpm-py <mpm-scripts>/<script>.py`.
2. **Изоляция артефактов `teamwork` в `.gitignore`**: убедитесь, что `.agents/teamwork/` и `.agents/handoffs/` добавлены в `.gitignore`, чтобы логи мультиагентных запусков не засоряли Git.
3. **Вотчдог ОС и неблокирующий Main Agent (`v2.4.1` / `v2.5.1` / `v2.6.0` / `v2.6.2`)**: непрерывный `mpm-live-watch` (коды 10..19, `ORPHANED_CHILD_TASKS`, `NO_WRITE_TILT`) + аварийный 600s предохранитель работают строго внутри фоновых оркестраторов при 0 `schedule` на Main Agent (в Mode 3 для Maker запускается тихий `mpm-live-watch`, убиваемый при `send_message`; для обхода Queue Mode при активных субагентах используйте `Send Now` / `Alt+M`, опцию `Send Immediately` в `Settings > Conversations > Queued Messages`, `/btw` или split-вкладку `Cmd+D`; обновите Antigravity App до `>= v2.36.0`).
4. **Запрет самоправки после аудита (`Zero-Fix-On-Audit`, `v2.4.2`, `🔴`)**: убедитесь, что правила адаптера запрещают Main Agent и Оркестраторам править код/тесты по замечаниям ревьюера в обход субагентов (лазейка `T0` закрыта; строгое следование `Rework Routing` и повторный аудит `code-critic`).
5. **Фоновая синхронизация базы знаний (`kit-wiki-sync`, `v2.5.0`, `🔴`)**: убедитесь, что после приёмки каждой задачи (`APPROVE`/`PASS`) в проектах с `.agents/knowledge/` запускается фоновый 3-агентный воркфлоу `run_workflow` (`wiki_sync_workflow.py`, `WaitMsBeforeAsync=0`) по правилу `04` §5 без блокировки Main Agent и без петли перезапуска.
6. **Очередь сообщений рантайма и Send Now (`v2.5.1`)**: рантайм Antigravity по умолчанию ставит новые сообщения пользователя в очередь (Queue Mode), пока работают дочерние субагенты `teamwork`. Рекомендуйте пользователю нажимать кнопку **`Send Now`** (`Alt+M`), включить настройку **`Send Immediately`** (`Settings > Conversations > Queued Messages`), задавать параллельные вопросы через **`/btw`** или открывать отдельную вкладку (`Cmd+D`), а также обновить клиент Antigravity App до версии `>= v2.36.0` (где исправлены проблемы фокуса и черновика при Send Now).
7. **Очистка задач, проактивная по-волновая уборка субагентов и гард heredoc (`v2.6.0` / `v2.12.2`, `🔴`)**: субагенты обязаны вызывать `manage_task(Action="list")` и `kill` для оставшихся не-демон задач перед `send_message` (Background Task Drain) во избежание зависания в `waiting_for_dependents` и кода `18: ORPHANED_CHILD_TASKS` в `mpm-live-watch.py`; оркестраторы не ждут финального `APPROVE`, а убирают отработавших не-rework субагентов и устаревшие записи (`>= 10–15` в `manage_subagents(list)`) через `manage_subagents(kill)` сразу после каждой волны/шлюза и до `PROMOTE_MAKER` (убивая `waiting_for_dependents` ТОЛЬКО на застрявших/отчитавшихся воркерах, никогда не убивая активный `Sentinel` в `teamwork`, пока работают его внуки), чтобы не упереться в `~20`-записную обрезку UI и блокировки очереди родителя; хук `PreToolUse` блокирует шелл-запись через heredoc (`shell_heredoc_write`), требуя нативные файловые инструменты `write_file`/`edit_file`.
8. **Пре-триаж сложности, маршрутизация Research/Audit и T0 Circuit-Breaker (`v2.6.1`, `🔴`)**: строгий триаж сложности до запуска: `T0` разрешён строго для простого Q&A (1 волна `<=3` быстрых чтений без скриптов/БД/кластера); исследовательские и аудиторские кампании (`>=2` треков, расчёты, БД, кластер) маршрутизируются в `teamwork` (Research/Audit) или нативный `swarm` (параллельные Аналитики + независимый Верификатор); предохранитель `T0 Circuit-Breaker` немедленно прерывает инлайн-работу Main Agent при выходе за 1 волну.
9. **Вотчдог в Mode 3, делегирование деплоя, код 19 и запрет редиректов code-critic (`v2.6.2`, `🔴`)**: при вызове Maker в Режиме 3 запускается тихий `mpm-live-watch.py` (`WaitMsBeforeAsync=500`, коды `10..19`, включая `19: NO_WRITE_TILT`), убиваемый при `send_message`; тяжёлые операции сборки/деплоя (`>30–60с`) после `APPROVE` делегируются субагенту `Deploy/Verify Runner` или ведутся в `teamwork`; `code-critic` запрещено создавать/редиректить файлы в репозиторий через shell.
10. **Облегчённый траблшутинг прод-инцидентов (`v2.7.0`, `🔴`)**: облегчённый последовательный флоу расследования инцидентов (`03` §5: `Collector -> Validator/Analyst -> Strong Reviewer` через факт-файл `evidence.md`) без коврового чтения монорепозитория воркером сбора данных; 2-шлюзовая валидация Аналитика (Шлюз A полноты запросов с макс. 2 итерациями добора, Шлюз B поиска первопричины и плана через Grep-Before-Read) и контекстно-изолированный Strong Reviewer на `<frontier-model> (High)`.
11. **Скилл `kit-orchestration` (Треки 4–6), матрица риска `S1`/`S2`, отвод 1–3 файлов и эхо `Swarm UI` (`v2.8.0`, `🔴`)**: развёрнутые плейбуки вынесены из `01` в скилл `kit-orchestration` (удерживая правила строго `<22–24 KB`), добавлены 3 операционно-форензик трека (Трек 4 Деплой со стоп-и-эскалацией `Deploy Runner`; Трек 5 Миграции/Бэкфиллы строго на `<frontier-model> (High)`; Трек 6 Кросс-репо/лог форензика с `Index Surveyor`), унифицирована матрица `S1` + эскалатор `S2` (вкл. финансовую риск-математику и необратимые внешние эффекты), детерминированные правки 1–3 файлов отведены от `teamwork`, в `Data Collector` введены `LIMIT`/редакция секретов, `Wiki Analyst` повышен до `pro`, а в `/swarm` обязательно эхо `open_board` и `swarm_pane`.
12. **Библиотека пре-тюнинга ролей (`/kit-roles`), агенты с маской инструментов и глубокие стековые пакеты (`v2.9.0`, `🟡`)**: убедитесь, что адаптеры ссылаются на `/kit-roles` (`role_preset:` стартовые контракты для `/swarm`, `teamwork` и `invoke_subagent`), встроенных read-only проверяющих (`code-critic`, `incident-verifier`, `security-auditor`) и глубокие стековые пакеты `/kit-architecture` (`stack-deep-dives.md`).
13. **Единый сессионный вотчдог `v2.10.0`, коды `10..20` и протокол `JUSTIFICATION_CHECK` (`v2.10.0`, `🔴`)**: в `GEMINI.md` и оркестраторах закреплён персистентный `mpm-live-watch v2.10.0` (`--parent-transcript --follow-children --checkpoint <scratch>/watch-state.json`, коды `10..20` вкл. `20: WRITE_REWRITE_LOOP`, скользящий `12: ERROR_LOOP`, гибридный `19: NO_WRITE_TILT` с `--no-write-sec`/`--deliverable` для Collector/Analyst вместо `--read-tilt 999`, `_decode_arg`, UUID-изоляция `18`, `--after-epoch`, безопасный `mktemp -d`), обязательная проверка `manage_task(list)` перед завершением любого спавна/промоута в Mode 3 и двунаправленный протокол `JUSTIFICATION_CHECK` (`12/13/19/20` -> `1x EXTEND` с `--after-epoch` или `HALT`).
14. **Безопасный ограниченный параллелизм `<= 60%` CPU и RAM (`v2.10.1`, `🟡`)**: убедитесь, что в тестах и батч-скриптах проекта не используются голый `pytest -n auto` или формула `(os.cpu_count() or 2) - 1`; применяйте жёсткий потолок `cpu_cap = max(1, math.floor((os.cpu_count() or 2) * 0.6))` (явный `pytest -n <N>`, `vitest`/`jest --maxWorkers=60%`, `cargo test -j <cpu_cap>`, `go test -p <cpu_cap>`), двойной лимит `RAM <= 60%` (`ram_cap = max(1, int((свободная_RAM * 0.6) / пик_воркера))`), пиннинг тредов (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`) и квоту `per_agent_cap = max(1, cpu_cap // active_heavy_workers)` при параллельных субагентах.
15. **Условная фаза `Post-APPROVE Public Surface Sync` и поле `external_surfaces:` (`v2.11.0`, `🟡`)**: убедитесь, что в `GEMINI.md` заполнено поле `external_surfaces:` (`api: <openapi/swagger/proto/gateway> | user_docs: <CLI help/онбординг/i18n/README>` либо `none` для внутренних проектов). При `external_surfaces: none` или чисто внутреннем диффе срабатывает `Zero-Waste Skip Gate` (`0` субагентов); иначе после `code-critic APPROVE` базового кода запускается синхронный воркер `public-surface-sync.md` (до коммита и фонового `/kit-wiki-sync`).
16. **Детерминированный `Stop`-хук `/swarm`, Tool-First `open_board`, `swarm_monitor` и ротация `>150K` (`v2.12.0`, `🔴`)**: убедитесь, что активна редакция `v2.12.2` (включая `v2.12.0` с `Stop`-хуком `swarm-stop-guard.py` в `hooks.json`), порядком Tool-First `open_board` (сначала `swarm(add)`/`swarm_wait` молча, затем текст запуска + `open_board`), дополнительным `swarm_monitor` (учитывая окно засыпания `~15m`), а также ротацией `/swarm`-чата при `>150K` токенах / `~250–300` шагах / после компакции (`/kit-handoff pause` или `/compact`) и повышением координатора до `pro High`.
17. **Проактивная по-волновая уборка субагентов и вложенная видимость в `teamwork` (`v2.12.2`, `🔴`)**: убедитесь, что адаптеры отражают проактивную уборку `manage_subagents(kill)` по завершении каждой волны/шлюза и при `>= 10–15` записях (не ждать финального `APPROVE`; оставлять в живых ТОЛЬКО активных `running` воркеров или паузу под `WARM_FIX`; убивать `waiting_for_dependents` ТОЛЬКО на застрявших/отчитавшихся воркерах и НИКОГДА активный `Sentinel` в `teamwork`, пока работают его внуки), прямые ссылки `[Role](conversation://<child-id>)` на листья в сводках `teamwork` + инспекцию транскриптов потомков на статус-запросах при тишине `Sentinel` в `waiting_for_dependents`, а также рекомендацию `/swarm` (`open_board`), когда важна живая UI-видимость параллельных воркеров.
18. **Глубокий онбординг БЗ с адаптивным шлюзом владельца и артефактами (`--deep-kb` / `--init`, `v2.13.0`–`v3.2.0`, `🔴`)**: для крупных кодовых, гибридных (`hybrid`) и бизнес-репозиториев (`business-repo`) без прежней БЗ используйте [`./references/deep-kb-onboarding.md`](./references/deep-kb-onboarding.md) (`workspace_profile`, `UNRESOLVED_AMBIGUITIES`, `Phase 2.5` при `<90%` уверенности с тегом `[Verified by Owner YYYY-MM-DD]`, двухраундовый шлюз `Fact Critic` [+ `business-critic` для бизнес-срезов] и слепой `Cold-Start Reader`/`Comprehension Assessor`, а строго после обоих `APPROVE` — синтез `BRIEF.md` и `DEEP-DIVE.md`).
19. **Пакетная проверка проектов (`./install.sh --check-projects`)**: для аудита всех проектов на машине выполните из каталога `gemini-mpm`:
   ```bash
   ./install.sh --check-projects ~/Projects/*
   ```
   Команда просканирует директории, проверит версии адаптеров и подскажет, где нужен `/kit-bootstrap --migrate`.
