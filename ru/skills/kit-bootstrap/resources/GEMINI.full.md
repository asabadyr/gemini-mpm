# {{PROJECT_NAME}} — Корневое рабочее пространство и Проектный Адаптер

{{TWO_SENTENCE_WORKSPACE_OVERVIEW}}

> **Профиль правил (`Full`-адаптер `v2.12.2` + `agy-mpm-core`)**: Универсальные правила MPM (`00..04`, `20..28`), `/kit-bootstrap`, `/kit-architecture`, `/kit-handoff`, `/kit-wiki-sync`, `/kit-orchestration`, `/kit-roles` и read-only проверяющие (`code-critic`, `incident-verifier`, `security-auditor`) загружаются из глобального плагина `agy-mpm-core` (`agy-mpm-core-ru`). Правила CI/CD, выкатки и эксплуатации проекта находятся в [`.agents/rules/10-project-operations.md`](file://{{WORKSPACE_PATH}}/.agents/rules/10-project-operations.md) (а границы конфиденциальности — в [`.agents/rules/11-project-confidentiality.md`](file://{{WORKSPACE_PATH}}/.agents/rules/11-project-confidentiality.md), если модуль включён).

---

## 1. Главные красные линии проекта (`🔴`)
1. **{{RED_LINE_1_TITLE}}**: {{RED_LINE_1_SUMMARY}}
2. **{{RED_LINE_2_TITLE}}**: {{RED_LINE_2_SUMMARY}}
3. **{{RED_LINE_3_TITLE}}**: {{RED_LINE_3_SUMMARY}}
4. **Топология Git и песочниц субагентов**: {{GIT_TOPOLOGY_RED_LINE}} <!-- Топология Git, индексация явных путей, скоростная 5-ролевая матрица (Оркестратор, Исследователь, Разработчик, Ревьюеры, Постановщик) + Promote-on-Review, единая матрица чувствительных доменов S1 и эскалатор S2 (всегда frontier High без даунгрейда на бэкфиллы), отвод детерминированных правок 1-3 файлов мимо teamwork, предпочтение /swarm + open_board при важности живой UI-видимости воркеров, скилл kit-orchestration (Треки 4-6: Деплой/Инфра со стопом Deploy Runner при сбое, Миграции/Бэкфиллы, Глубокая кросс-репо/транскрипт-форензика), пре-триаж сложности (T0 Simple Q&A vs teamwork/swarm Research/Audit & T0 Circuit-Breaker), облегчённый пайплайн траблшутинга прод-инцидентов (03 §5: Collector с LIMIT и редакцией секретов -> Validator/Analyst -> Strong Reviewer), порядок Tool-First open_board + swarm_pane + Stop-хук swarm-stop-guard.py + swarm_monitor (~15m засыпание) + ротация /swarm-чата (>150K токенов / ~250-300 шагов / после компакции -> /kit-handoff pause или /compact) и повышение координатора до pro High, запрет самоправки Main Agent/Оркестратора после BLOCK/WARN от Критика (Zero-Fix-On-Audit, 🔴, строго Rework Routing), условная синхронная фаза Post-APPROVE Public Surface Sync (Zero-Waste Skip Gate -> public-surface-sync.md для external_surfaces:), фоновый 3-агентный kit-wiki-sync после APPROVE (04 §5, Wiki Analyst pro), прозрачность по вехам и вложенные листовые ссылки teamwork conversation:// (проверка транскриптов потомков при тишине Sentinel в waiting_for_dependents), единый сессионный mpm-live-watch v2.10.0 (--parent-transcript --follow-children --checkpoint, коды 10..20 вкл. WRITE_REWRITE_LOOP 20, скользящий ERROR_LOOP 12, гибридный NO_WRITE_TILT 19 с --no-write-sec/--deliverable, _decode_arg, UUID-изоляция 18, безопасный mktemp -d), проверка manage_task(list) до сна в Mode 3 и двунаправленный протокол JUSTIFICATION_CHECK (1x EXTEND --after-epoch или HALT) + аварийный 600s предохранитель в оркестраторах субагентов при 0 schedule на Main Agent (советуйте Send Now / Alt+M, Send Immediately, /btw при Queue Mode в Antigravity App >= v2.36.0), Background Task Drain, проактивная по-волновая и при >=10-15 записях уборка субагентов (manage_subagents kill не-rework/устаревших записей; никогда не убивать активный Sentinel в teamwork пока работают внуки), запрет редиректов code-critic в репозиторий, гард shell_heredoc_write (PreToolUse), безопасный параллелизм <=60% CPU/RAM (запрет pytest -n auto, квота 1/K на субагента в v2.10.1), Pre-Wave снимок и Scope-Escape Kill Switch -->
5. **Конфиденциальность и секреты**: {{CONFIDENTIALITY_OR_SECRET_RED_LINE}}

---

## 2. Карта директорий и подпроектов

| Компонент / Путь | Артефакт / Рантайм | Ветка деплоя | Назначение |
|---|---|---|---|
| [`{{COMPONENT_1}}`](file://{{WORKSPACE_PATH}}/{{COMPONENT_1}}) | `{{ARTIFACT_1}}` | `{{BRANCH_1}}` | {{ROLE_1}} |
| [`{{COMPONENT_2}}`](file://{{WORKSPACE_PATH}}/{{COMPONENT_2}}) | `{{ARTIFACT_2}}` | `{{BRANCH_2}}` | {{ROLE_2}} |

---

## 3. Канонические команды

| Контур | Lint / Typecheck | Тесты | Сборка и регламент выкатки |
|---|---|---|---|
| `{{SCOPE_1}}` | `{{LINT_1}}` | `{{TEST_1}}` | См. [`.agents/rules/10-project-operations.md`](file://{{WORKSPACE_PATH}}/.agents/rules/10-project-operations.md) |

---

## 4. Иерархическая база знаний (`.agents/knowledge/`) и публичные поверхности

> **Boot субагентов и `teamwork` (`🔴`)**: Передавай `knowledge_refs:` (`GEMINI.md`, `00-INDEX.md`, `memories.md`, целевые доки) и `role_preset:` (путь пресета `/kit-roles`) в каждом `Prompt` / `DISPATCH.md` / `brief`; воркеры обязаны прочитать их до широкого поиска по коду. Соблюдай `Read-Once` и передавай точные `read_anchors`; трассировка реальных референсов кода (`imports`, callers/callees, интерфейсы) и общие DRY-аудиты не ограничены. После `code-critic APPROVE` проверяй `external_surfaces:` через `Zero-Waste Skip Gate` (`Post-APPROVE Public Surface Sync`, `public-surface-sync.md`), затем после коммита запускай фоновый `kit-wiki-sync` (`run_workflow`, `WaitMsBeforeAsync=0` по `04` §5).

- **Публичные поверхности (`external_surfaces:`)**: `{{EXTERNAL_SURFACES}}` <!-- Формат: `api: <openapi/swagger/proto/gateway-доки> | user_docs: <CLI help/онбординг/i18n/README>` либо `none` для внутренних репо -->

Перед широким поиском по кодовой базе сверяйтесь с [`.agents/knowledge/00-INDEX.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/00-INDEX.md) и [`.agents/knowledge/memories.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/memories.md):
- **Главный индекс и матрица авторитетности**: [`.agents/knowledge/00-INDEX.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/00-INDEX.md)
- **Ограниченная память проекта (`FIFO`)**: [`.agents/knowledge/memories.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/memories.md)
- **Регламент эксплуатации и CI/CD**: [`.agents/rules/10-project-operations.md`](file://{{WORKSPACE_PATH}}/.agents/rules/10-project-operations.md)
- **Активные задачи и постмортемы**: [`.agents/knowledge/active-tasks.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/active-tasks.md), [`.agents/knowledge/postmortems.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/postmortems.md)
