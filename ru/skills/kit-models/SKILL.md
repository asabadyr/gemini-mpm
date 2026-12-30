---
name: kit-models
description: "Управление локальным 3-слотовым реестром моделей (~/.gemini/config/mpm-models.json, TTL 7d) через scripts/mpm-models.py без захардкоженных имён моделей и вендоров. Ручные команды: /kit-models refresh, /kit-models status, /kit-models approve <id>, /kit-models override <slot> <model> [effort], /kit-models clear <slot>. Анти-триггер: не настраивать внешний cron и не переключать frontier-модели молча без явного approve пользователя."
---

# `/kit-models` — Локальный 3-слотовый реестр моделей

Управление динамическими слотами моделей (`fast`, `workhorse`, `frontier`) в `~/.gemini/config/mpm-models.json` (TTL свежести `7d`) через `scripts/mpm-models.py`.

Путь к скриптам плагина:
`<mpm-scripts> = ${AGY_PLUGINS_DIR:-$HOME/.gemini/config/plugins}/agy-mpm-core/scripts`

Если подкоманда не указана, сначала выполни `/kit-models status` и покажи доступные действия ниже.

---

## Подкоманды

### 1. `/kit-models refresh` — Принудительное обновление каталога

Принудительно обновляет каталог прямо сейчас (игнорирует `TTL 7d`, даже если `stale: false`).

1. Выполни **один** живой запрос `search_web` по официальной документации (`antigravity.google` / `ai.google.dev`), чтобы проверить актуальные модели, поддерживаемые уровни `effort` и депрекации.
2. Собери валидный JSON-массив записей каталога по схеме `mpm-models.py`:
   - Обязательные поля каждой записи: `id`, `label`, `slot` (`"fast" | "workhorse" | "frontier"`), `strength_rank` (конечное неотрицательное число), `released_at` (`YYYY-MM-DD`), `available` (boolean), `source` (официальный URL), `verified_at` (`YYYY-MM-DD`).
   - Опциональные поля: `replaces` (`string | null`), `efforts` (непустой список из `Minimal | Low | Medium | High | XHigh`), `deprecated` (boolean).
3. Передай JSON в `mpm-models.py ingest --stdin` (без записи временных файлов в корень репозитория; используй stdin heredoc или `<scratch>/models-catalog.json`):
   ```bash
   <mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py ingest --stdin << 'EOF'
   [
     {
       "id": "<model-id>",
       "label": "<Понятное название>",
       "slot": "workhorse",
       "strength_rank": 20,
       "released_at": "YYYY-MM-DD",
       "replaces": null,
       "efforts": ["Minimal", "Low", "Medium", "High"],
       "available": true,
       "source": "https://ai.google.dev/...",
       "verified_at": "YYYY-MM-DD",
       "deprecated": false
     }
   ]
   EOF
   ```
4. Кратко и понятно резюмируй итоги:
   - Какие **авто-продвижения** произошли в `fast` или `workhorse`;
   - Какие **ожидающие** обновления или депрекации в `frontier` (`pending`) требуют явного `/kit-models approve <id>`.

---

### 2. `/kit-models status` — Активные слоты, свежесть и изменения

Выполни обе команды и переведи JSON в понятную сводку:

```bash
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py status --json
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py diff --json
```

Покажи пользователю:
- **Активную модель в каждом слоте**: `fast`, `workhorse`, `frontier` (или fallback-алиас, если реестр ещё не инициализирован);
- **Свежесть**: `last_verified_at`, `age_days`, `ttl_days` и флаг `stale` (предложи `/kit-models refresh`, если кэш устарел или отсутствует);
- **Пользовательские оверрайды**: активные закрепления в `user_overrides`;
- **Ожидающие подтверждения (`pending`)** и **последний `last_diff`**: элементы `frontier_upgrade`, `deprecation`, `override_warning`, а также недавние `added` / `promoted` / `deprecated`.

---

### 3. `/kit-models approve <id>` — Явное подтверждение для `frontier`

Используется после того, как `/kit-models refresh` или `/kit-models status` показали ожидающее обновление или замену в слоте `frontier`:

```bash
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py approve --slot frontier --id "<id>"
```

Подтверди новую активную модель в `frontier` и оставшееся число элементов в `pending_count`.

---

### 4. `/kit-models override <slot> <model> [effort]` и `/kit-models clear <slot>`

Закрепить конкретную модель (и опциональный `effort`) за слотом или снять закрепление:

```bash
# Закрепить слот за моделью (опционально --effort: Minimal | Low | Medium | High | XHigh)
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py override --slot <slot> --model "<model>" --effort <lvl>

# Закрепить модель без изменения effort по умолчанию
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py override --slot <slot> --model "<model>"

# Снять оверрайд и вернуть управление активному выбору реестра
<mpm-scripts>/mpm-py <mpm-scripts>/mpm-models.py override --slot <slot> --clear
```

---

## Правила безопасности и защиты (`🔴`)

- **`frontier` никогда не меняется молча**: новые или более сильные `frontier`-модели попадают в `pending` (`frontier_upgrade`) и не активируются без явного `/kit-models approve <id>`.
- **Fail-closed защита слота `frontier`**: оверрайд слота `frontier` отклоняет не-frontier модели и любой `--effort` ниже `High` (`Minimal`, `Low`, `Medium` завершатся ошибкой).
- **`user_overrides` всегда имеют приоритет**: установленный оверрайд перекрывает `active`-выбор реестра до тех пор, пока не будет снят через `/kit-models clear <slot>`.
- **Никакого внешнего cron**: обновление запускается по запросу или по мягкой проверке TTL `7d` — внешние планировщики не требуются.
- **Ноль захардкоженных имён моделей**: всегда опирайся на живой реестр или официальную документацию, а не на память.
