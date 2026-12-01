# {{PROJECT_NAME}} — Руководство по проекту и Проектный Адаптер

{{ONE_SENTENCE_PROJECT_PURPOSE}}

> **Профиль правил (`Lite`-адаптер `v2.7.0` + `agy-mpm-core`)**: Универсальные правила MPM (`00..04`, `20..28`), `/kit-bootstrap`, `/kit-architecture`, `/kit-handoff` и ревьюер `code-critic` подгружаются автоматически из глобального плагина `agy-mpm-core` (`agy-mpm-core-ru`). Долгоживущие факты о проекте хранятся в [`.agents/knowledge/memories.md`](file://{{WORKSPACE_PATH}}/.agents/knowledge/memories.md).

---

## 1. Критические красные линии проекта (`🔴`)
- **Топология Git и субагентов**: {{GIT_TOPOLOGY_NOTE}} — индексируйте только явные пути файлов задачи (`git status -s` до и после коммитов), добавьте `.agents/handoffs/` и `.agents/teamwork/` в `.gitignore`, следуйте скоростной 5-ролевой матрице с пре-триажем сложности (Pre-Execution Complexity Triage: `T0 Simple Q&A` vs `teamwork`/`swarm` Research/Audit & `T0` Circuit-Breaker), облегчённым пайплайном траблшутинга прод-инцидентов (`03` §5: `Collector -> Validator/Analyst -> Strong Reviewer`), Promote-on-Review, запретом самоправки Main Agent/Оркестратора после замечаний ревьюера (`Zero-Fix-On-Audit`, `🔴`, строго по `Rework Routing`), запускайте фоновый 3-агентный `kit-wiki-sync` после `APPROVE` (`04` §5), соблюдайте Milestone Child Visibility (`conversation://<id>`), непрерывный mpm-live-watch (коды 10..19, ORPHANED_CHILD_TASKS, NO_WRITE_TILT; тихий вотчдог в Mode 3) + аварийный 600s предохранитель в оркестраторах субагентов (при 0 schedule на Main Agent для устранения холостых таймеров; советуйте Send Now / Alt+M, Send Immediately, /btw при Queue Mode в Antigravity App >= v2.36.0), Background Task Drain, Post-Acceptance Subagent Reap, делегирование деплоя (Deploy/Verify Runner), запрет редиректов code-critic в репозиторий, гард shell_heredoc_write (PreToolUse) и pre-wave снимок безопасности.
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
