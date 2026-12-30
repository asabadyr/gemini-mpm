---
name: kit-roles
description: "Библиотека переносимого пре-тюнинга ролей (15 пресетов) и стартовых контрактов (Boot Contracts) для /swarm, teamwork и invoke_subagent, а также рецепты маскировки инструментов define_subagent (/kit-roles [role])."
---

# `kit-roles` — Библиотека пре-тюнинга ролей и маскировки инструментов

Внедряет калиброванные доменные эвристики ролей во **все три движка оркестрации Antigravity** (`teamwork`, нативный `/swarm` и Режим 3 `invoke_subagent`) без раздувания постоянно загруженных правил (лимит `24,000` байт).

## 1. Двухуровневая архитектура с учётом границ движков

Движки Antigravity предоставляют разные точки настройки:
- **`teamwork` (`TypeName="teamwork"`) и нативный `/swarm` (`swarm{action:"add"}`)** **НЕ** принимают `TypeName`, файлы `agents/*.md` и определения `define_subagent` — воркеры там настраиваются через контракты в промпте/`brief` и пиннинг моделей.
- **Режим 3 `invoke_subagent`** поддерживает как мягкие стартовые контракты (Boot Contracts), так и жёсткие ограничения набора инструментов через встроенные `agents/*.md` и динамический `define_subagent(...)`.

| Уровень | Механизм | Поддерживаемые движки | Назначение |
|---|---|---|---|
| **Уровень 1: Переносимые пресеты ролей** | Указатель `role_preset:` на `references/<role>.md` | **ВСЕ 3** (`/swarm`, `teamwork`, `invoke_subagent`) | Задаёт `Архетип и уровень роли`, `Якоря первого шага`, `Границы допустимого`, `Чек-лист эвристик`, `Планка качества`, `Формат вывода` |
| **Уровень 2: Агенты с маской инструментов** | `agents/{code-critic,incident-verifier,security-auditor,business-critic}.md` и `define_subagent` | **Только `invoke_subagent`** | Обеспечивает жёсткие границы тулов в рантайме (`0` `edit_file`/`write_file`, запрет порождения дочерних агентов) |

---

## 2. Каталог 15 переносимых пресетов ролей (`references/`)

| Пресет роли | Трек / Сценарий | Уровень по умолчанию (`01` §2.3 и `02` §4 `S1`) | Парный агент с маской (`invoke_subagent`) | Основной фокус |
|---|---|---|---|---|
| [`spec-architect.md`](./references/spec-architect.md) | Спецификация фичи, `/plan`, `/kit-brainstorm`, `Task Setter` | `<frontier-model> (Medium)` *(`High` при `S1`)* | `define_subagent(EnableWriteTools=false, EnableSubagentTools=false)` | Фрейминг JTBD, RICE/WSJF, Epics/Issues/Tasks, `file_contracts`, замороженные `acceptance_checks` |
| [`code-researcher.md`](./references/code-researcher.md) | Обзор кода, Аналитик Треков 2/6 и `Index Surveyor` | Сбор/обзор: `<fast-model> (Medium)` *(1–2 ист.: `Low`; `Index Surveyor`: `High`)* · Глубокий анализ: `<frontier-model> (Medium)` *(`High` при `S1`)* | `define_subagent(EnableSubagentTools=false)` | Сэмплирование 3–5 файлов, `rg` перед чтением, 7 уровней приоритета ревью, связность/мок-тесты, Mermaid, `search_targets.json` |
| [`incident-collector.md`](./references/incident-collector.md) | Трек 3 (`03` §5 Этап 1) сбор живых фактов | `<fast-model> (Medium)` *(`Low` 1–2 ист. / `High` сложные)* | `define_subagent(EnableWriteTools=true, EnableSubagentTools=false)` | Read-only факты кластера/БД/логов -> `evidence.md`, жёсткий `LIMIT`/окна, редакция секретов/ПДн, 0 ковровых сканов |
| [`incident-verifier.md`](./references/incident-verifier.md) | Верификатор Трека 3 (`03` §5 Этап 3) и Трека 6 | **`<frontier-model> (High)`** *(обязательно)* | Встроенный `TypeName="incident-verifier"` | Контекстно-изолированный аудит `evidence.md` + цитат кода + 6-пунктной самопроверки + запрета воскрешения `Hypothesis Ledger` -> `APPROVE \| BLOCK` |
| [`infra-deployer.md`](./references/infra-deployer.md) | Трек 4 Этап 1 (`Pre-Flight`) и Этап 3 (`Runner`) | `Pre-Flight`: **`<frontier-model> (High)`** · `Runner`: `<workhorse-model> (High)` | `Runner`: `define_subagent(EnableSubagentTools=false)` | `rollout_plan.md`, защита `replicas: 0` и regex образов, `rollback_cmd`, Prod-шлюз, строгий стоп при сбое |
| [`deploy-verifier.md`](./references/deploy-verifier.md) | Трек 4 Этап 4 пост-деплой верификация | **`<frontier-model> (High)`** *(Infra Hard Veto)* | Встроенный `TypeName="code-critic"` или read-only верификатор | Живой SHA образа, паритет реплик, логи подов, живой HTTP/БД observable -> `APPROVE \| BLOCK` |
| [`dba-parity-critic.md`](./references/dba-parity-critic.md) | Трек 5 DDL, бэкфиллы и паритет `batch/streaming` | **`<frontier-model> (High)`** *(Data Hard Veto)* | Встроенный оверлей `TypeName="code-critic"` | Блокировки expand-contract, идемпотентность, `tenantId` + фильтры выживаемости, `s`/`ms`, 0 lookahead |
| [`security-auditor.md`](./references/security-auditor.md) | Аудит `S1` auth/крипто/тенанты/цепочка поставок | **`<frontier-model> (High)`** *(Security Hard Veto)* | Встроенный `TypeName="security-auditor"` | OWASP Top 10, STRIDE, IDOR/изоляция тенантов, `secret-scan`, аудит цепочки поставок (тайпсквоттинг, хуки, паритет lock-файлов, CVE), порог `>=80%` |
| [`qa-user-tester.md`](./references/qa-user-tester.md) | Регрессионный QA и персонный UX-тест | `<workhorse-model> (High)` *(`frontier High` на `S1`)* | Стандартный Maker тестов (обязателен `manage_task` drain) | Защита от watch-режима (`CI=true` / `--run`), очистка процессов, AAA, UX-персоны на 3 вьюпортах + Visual Critique Gate (`4` UI-состояния, контраст/фокус, `BROWSER_HOST_FACTS`) |
| [`public-surface-sync.md`](./references/public-surface-sync.md) | Фаза `Post-APPROVE Public Surface Sync` (до коммита и `/kit-wiki-sync`) | `<workhorse-model> (High)` *(`frontier High` при `S1` контрактах/auth; `Zero-Waste Skip Gate` = 0 агентов)* | Стандартный Maker в `external_surfaces:` (+ мини-аудит `TypeName="code-critic"`) | Шлюз пропуска Level A/B (`Zero-Waste Skip Gate`), дедупликация Wave 1, паритет `external_surfaces:`, 0 правок ядра, аудит свежим взглядом `Goldfish Pass`, мини `code-critic` |
| [`market-researcher.md`](./references/market-researcher.md) | Треки сбора данных T1–T4 в `/kit-research` и Треке 7 | Первичный сбор: `<fast-model> (Medium)` *(`Low` 1–2 ист.)* · Синтез/оценка: `<frontier-model> (Medium)` *(`High` при `S1`)* | `define_subagent(EnableWriteTools=true, EnableSubagentTools=false)` или `research` | Исследование под решение, первоисточники, теги `[VERIFIED]/[ESTIMATED]/[ASSUMED]`, `business_calc.py tam-sam-som`, кластеризация цен/VoC, `Hypothesis Ledger` |
| [`finance-modeler.md`](./references/finance-modeler.md) | `/kit-strategy` Трек B и Трек 7: финмодели и ценообразование | **`<frontier-model> (High)`** *(`S1` Financial/Risk Math)* | Стандартный Maker в скоупе (обязателен `manage_task` drain) | Детерминированный `business_calc.py`, GM-adjusted payback, сложный отток/NDR, 3-сценарный P&L Bear/Base/Bull, экспорт CSV, `Visible Self-Check` |
| [`gtm-growth-strategist.md`](./references/gtm-growth-strategist.md) | `/kit-gtm` и Трек 7: GTM, каналы, воронка и запуск | `<frontier-model> (Medium)` *(`High` при `S1` ценах/риске)* | Стандартный Maker или `define_subagent(EnableWriteTools=true, EnableSubagentTools=false)` | ICP/Anti-ICP, пирамида сообщений, скоринг `ICE/RICE`, `business_calc.py unit-economics`, воронка `MEDDPICC`/`BANT` (`Lead -> MQL -> SQL -> Closed-Won`), редакция ПДн, `NON-BINDING PROPOSAL` |
| [`client-success-lead.md`](./references/client-success-lead.md) | `/kit-clients` и Трек 7: онбординг, удержание, QBR, скоуп | `<frontier-model> (Medium)` *(`High` при `S1` SLA/прайсинге/`NDR`)* | Стандартный Maker или `define_subagent(EnableWriteTools=true, EnableSubagentTools=false)` | План 30/60/90 с `TTFV`, `Account Health Score` (`Green/Yellow/Red`), `Save-Play`, QBR, `Scope-Guard` (`IN-SCOPE` vs Change Order), `business_calc.py` `NDR`, `.agents/rules/11-*` |
| [`business-critic.md`](./references/business-critic.md) | Адверсарный аудит `/kit-research`, `/kit-strategy`, `/kit-gtm`, `/kit-clients` (`30` §5) | **`<frontier-model> (High)`** *(`S1` Hard Veto)* | Встроенный `TypeName="business-critic"` | Контекстно-изолированный 5-шлюзовый аудит: провенанс, паритет `business_calc.py`, реализм рынка, противоречия/реестр, защита ПДн/SLA/права (порог `>=80%`) |

> **Дефолты моделей (`01` §2.3 и `02` §4)**: слоты возможностей (`FAST` `<fast-model>` для сбора данных/логов и ограниченной инвентаризации, `WORKHORSE` `<workhorse-model>` для кода/тестов/оркестрации, `FRONTIER` `<frontier-model>` для ревьюеров, `S1`/`S2`, Трека 5, `Promote-on-Review` и глубокого синтеза/валидации) резолвятся динамически через `scripts/mpm-models.py` (`~/.gemini/config/mpm-models.json`, TTL `7d`). Стартовый `effort` (`Low | Medium | High`) корректируется Оркестратором без понижения зафиксированных порогов `<frontier-model>`.
> **Связка идеации и конвергенции (`/kit-brainstorm`)**: во время `/kit-brainstorm` Фаза 2 (*Goldfish* — свежий взгляд) отправляет незаякоренных read-only ревьюеров (`research`, `code-critic` или `security-auditor`) с нулевым контекстом предыдущего чата, а Фаза 4 сходится в контрактные брифы HSDF/`DISPATCH` через `spec-architect` для `/plan`, `/swarm` или `teamwork`.
> **Связка бизнес-пайплайна (`/kit-research` -> `/kit-strategy` -> `/kit-gtm` -> `/kit-clients`)**: коммерческие пресеты (`market-researcher`, `finance-modeler`, `gtm-growth-strategist`, `client-success-lead`) всегда завершают цикл обязательным контекстно-изолированным шлюзом **`business-critic`** (`VERDICT: APPROVE`) по правилу `30-domain-business-rigor.md` §5.

---

## 3. Кросс-движковый протокол инъекции `role_preset:`

Включай оба поля — `knowledge_refs:` и `role_preset:` — в шапку каждого задания субагенту, чтобы воркер с чистым контекстом прочитал свой пресет до сканирования репозитория:

```yaml
role_preset: "skills/kit-roles/references/<role>.md" # путь от корня активного плагина agy-mpm-core (~/.gemini/config/plugins/agy-mpm-core/)
knowledge_refs: ["GEMINI.md", ".agents/knowledge/00-INDEX.md", ".agents/knowledge/memories.md"]
scratch_dir: "<appDataDir>/scratch/<slug>/"
```

- **Built-in `teamwork` (`DISPATCH.md` и `Prompt`)**: добавляй `role_preset:` и `knowledge_refs:` сразу под проектной матрицей `Роль -> Модель + Effort`. Требуй от холодного воркера прочитать `role_preset` и `knowledge_refs` на Шаге 0 до запуска поиска.
- **Нативный `/swarm` (`swarm{action:"add", brief:...}`)**: встраивай `role_preset:` + `knowledge_refs:` + `scope_allowlist` + `acceptance_checks` в начало `brief` и пинни `model:` по матрице ролей и правилам эскалации `S1`/`S2` (`01` §2.3, `02` §4).
- **Режим 3 (`invoke_subagent`)**:
  - Для read-only верификации (`code-critic`, `incident-verifier`, `security-auditor`, `business-critic`) вызывай напрямую встроенный `TypeName` с маской инструментов (`Model="pro"`, `Effort: High`) — у них уже вырезаны `edit_file`/`write_file` на уровне рантайма.
  - Для остальных ролей передавай `role_preset:` в YAML-блоке HSDF либо один раз за сессию создай тип с жёсткой маской через `define_subagent`.

---

## 4. Рецепты маскировки инструментов `define_subagent` (`EnableSubagentTools=false`)

Встроенные `agents/*.md` предоставляют набор `[read_file, run_command, manage_task, send_message]` без `edit_file`/`write_file`. При создании специализированных типов на сессию через `define_subagent`:
- `EnableWriteTools=false` убирает `write_file`, `edit_file` И `run_command` (строго read-only роли для чтения кода/спек/анализа).
- `EnableWriteTools=true, EnableSubagentTools=false` разрешает `run_command` и запись артефактов в `<scratch>/`, жёстко блокируя порождение дочерних субагентов.

| Динамическое имя | `EnableWriteTools` | `EnableMCPTools` | `EnableSubagentTools` | Ограничения в `SystemPrompt` |
|---|---|---|---|---|
| `incident-collector` | `true` *(нужен `kubectl`/БД CLI + `evidence.md`)* | `true` *(если нужен MCP БД/облака)* | **`false`** *(бан дочерних волн)* | Только read-only пробы; жёсткие `LIMIT`/окна; редакция секретов/ПДн; запись ТОЛЬКО в `<scratch>/evidence.md`; очистка `manage_task` |
| `index-surveyor` | `true` *(нужен `rg`/`find` + `search_targets.json`)* | `false` | **`false`** | ТОЛЬКО скрипты поиска/метаданных; ноль полных чтений многомегабайтных файлов; редакция секретов/ПДн; запись ТОЛЬКО в `<scratch>/search_targets.json` |
| `deploy-runner` | `true` *(нужен `docker`/`kubectl` CLI)* | `false` | **`false`** | Исполнение ТОЛЬКО утверждённых команд из `rollout_plan.md`; немедленный стоп и эскалация при первой ошибке; ноль импровизации |
| `spec-architect` | `false` *(возвращает спеку через `send_message`)* | `false` | **`false`** | Читает `knowledge_refs` и интерфейсы; выдаёт JTBD/RICE, Epics/Tasks, `file_contracts` и замороженные `acceptance_checks` в `send_message` |

---

## 5. Универсальные привычки пре-тюнинга (для всех ролей)

1. **Контекст до правки**: запускай `git log --oneline -5 <target_path>` перед предложением или внесением изменений для понимания недавних инвариантов.
2. **Search-Before-Implement**: сначала ищи готовые хелперы через `grep` и явно фиксируй результат (`Найдена реализация <X> в <path> -> переиспользую` либо `Проверено, аналогов нет -> создаю`).
3. **Соблюдение локальных конвенций**: следуй именованию, обработке ошибок и структуре каталогов репозитория (подсвечивай анти-паттерны кратко вместо тихого введения второго стиля).
4. **Дисциплина скоупа**: ограничивай инициативные заметки `OUT-OF-SCOPE` **1–2 пунктами за задачу** (критические риски безопасности или потери данных — исключение); прочий техдолг фиксируй в `.agents/knowledge/active-tasks.md`.
5. **Структурированный хэндофф**: завершай нетривиальные разборы секциями `Цель`, `Подход`, `Компромиссы`, `Риски` и `Верифицируемый Observable`.
6. **Хук-безопасные пробы и очистка scratch**: для проверочных/зонд-скриптов `>10` строк используй `write_file` напрямую в `<scratch>/probe.py` с запуском `python3 <scratch>/probe.py`, ИЛИ heredoc через stdin (`python3 - << 'EOF'`), ИЛИ при необходимости `mktemp -d` сохраняй неразрывную цепочку `&&` (`TMPD=$(mktemp -d ...) && cat << 'EOF' > "$TMPD/p.py" && ... && rm -rf "$TMPD"`) либо `"${TMPD:?}/p.py"`. Очищай `<scratch>/` или временные каталоги через `rm -rf <scratch_or_tmp_path>`, а не через инлайн-Python `shutil.rmtree(...)` / `.unlink()`.
