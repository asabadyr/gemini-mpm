# {{PROJECT_NAME}} — Руководство по проекту и Проектный Адаптер

{{ONE_SENTENCE_PROJECT_PURPOSE}}

> **Профиль правил (`Lite`-адаптер `v2.12.2` + `agy-mpm-core`)**: Универсальные правила MPM (`00..04`, `20..28`), `/kit-bootstrap`, `/kit-architecture`, `/kit-handoff`, `/kit-wiki-sync`, `/kit-orchestration`, `/kit-roles` и read-only проверяющие (`code-critic`, `incident-verifier`, `security-auditor`) подгружаются автоматически из глобального плагина `agy-mpm-core` (`agy-mpm-core-ru`). Долгоживущие факты о проекте хранятся в [`.agents/knowledge/memories.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/memories.md).

---

## 1. Критические красные линии проекта (`🔴`)
- **Топология Git и субагентов**: {{GIT_TOPOLOGY_NOTE}} — индексируйте только явные пути файлов задачи (`git status -s` до и после коммитов), добавьте `.agents/handoffs/` и `.agents/teamwork/` в `.gitignore`, следуйте скоростной 5-ролевой матрице, единой матрице чувствительности `S1`/`S2` (всегда `<frontier-model> (High)`), отводу 1–3 файлов мимо `teamwork`, предпочтению `/swarm` + `open_board` при важности живой UI-видимости воркеров, пре-триажу сложности (`T0 Simple Q&A` vs `teamwork`/`swarm` Research/Audit & `T0` Circuit-Breaker), пайплайну прод-инцидентов (`03` §5: `Collector` с `LIMIT` и редакцией секретов -> `Validator/Analyst` -> `Strong Reviewer`), `Promote-on-Review`, запрету самоправки после замечаний (`Zero-Fix-On-Audit`, `🔴`, строго `Rework Routing`), условной синхронной фазе `Post-APPROVE Public Surface Sync` (`Zero-Waste Skip Gate` -> `public-surface-sync.md` для `external_surfaces:`), фоновому `kit-wiki-sync` после `APPROVE` (`04` §5, `Wiki Analyst pro`), порядку Tool-First `open_board`, `swarm_pane`, `Stop`-хуку `swarm-stop-guard.py`, `swarm_monitor` (`~15m` засыпание) и ротации/эскалации координатора (`>150K` токенов / `~250–300` шагов / после компакции -> `/kit-handoff pause` или `/compact`, `pro High`) в `/swarm`, `Milestone Child Visibility` и вложенным листовым ссылкам `teamwork` `conversation://<id>` (проверка транскриптов потомков при тишине `Sentinel` в `waiting_for_dependents`), единому сессионному `mpm-live-watch v2.10.0` (`--checkpoint`, коды `10..20` вкл. `WRITE_REWRITE_LOOP`, скользящий `12`, гибридный `19` с `--deliverable`, UUID-изоляция `18`, безопасный `mktemp -d`), проверке `manage_task(list)` до сна в Mode 3 и `JUSTIFICATION_CHECK` (`1x EXTEND --after-epoch` / `HALT`) + аварийному 600s предохранителю в оркестраторах (при 0 `schedule` на Main Agent; советуйте `Send Now` / `Alt+M`, `Send Immediately`, `/btw` при Queue Mode в Antigravity App `>= v2.36.0`), `Background Task Drain`, проактивной по-волновой и при `>=10–15` записях уборке субагентов (оставлять лишь `running` / `WARM_FIX`, никогда не убивать активный `Sentinel` пока работают внуки), делегированию деплоя (`kit-orchestration` Трек 4), запрету редиректов `code-critic` в репо, гарду `shell_heredoc_write` (`PreToolUse`), безопасному параллелизму `<=60%` CPU/RAM (запрет `pytest -n auto`, квота `1/K` на субагента в `v2.10.1`) и pre-wave снимку безопасности.
- **Целевое окружение тестов**: Запускайте тесты строго через `{{CANONICAL_TEST_CMD}}` (никогда не считайте зелёным результат `0 collected` или пропуск целевых наборов).
- **{{PROJECT_RED_LINE_3_TITLE}}**: {{PROJECT_RED_LINE_3_BODY}}

---

## 2. Канонические команды проекта

| Операция | Команда |
|---|---|
| **Установка / Синхронизация** | `{{INSTALL_CMD}}` |
| **Линтер и проверка форматирования** | `{{LINT_CMD}}` |
| **Проверка типов (Typecheck)** | `{{TYPECHECK_CMD}}` |
| **Запуск тестов** | `{{CANONICAL_TEST_CMD}}` |
| **Сборка / Пакет** | `{{BUILD_CMD}}` |

---

## 3. Структура репозитория

| Путь | Назначение |
|---|---|
| `{{DIR_1}}` | {{DIR_1_ROLE}} |
| `{{DIR_2}}` | {{DIR_2_ROLE}} |
| [`.agents/knowledge/memories.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/memories.md) | Типизированная `FIFO`-память проекта (`<=4 KB`) |

- **Публичные поверхности (`external_surfaces:`)**: `{{EXTERNAL_SURFACES}}` <!-- Формат: `api: <пути> | user_docs: <пути>` либо `none` -->

> **Boot субагентов и `teamwork` (`🔴`)**: Передавай `knowledge_refs:` (`GEMINI.md`, `memories.md`, целевые доки) и `role_preset:` (путь пресета `/kit-roles`) в каждом `Prompt` / `DISPATCH.md` / `brief`; воркеры обязаны прочитать их до широкого поиска по коду. Соблюдай `Read-Once` и передавай точные `read_anchors`; трассировка реальных референсов кода (`imports`, callers/callees, интерфейсы) и общие DRY-аудиты не ограничены. После `code-critic APPROVE` проверяй `external_surfaces:` через `Zero-Waste Skip Gate` (`Post-APPROVE Public Surface Sync`, `public-surface-sync.md`); при наличии `.agents/knowledge/` после коммита запускай фоновый `kit-wiki-sync` (`run_workflow`, `WaitMsBeforeAsync=0` по `04` §5).
