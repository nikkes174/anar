# AGENTS.md — правила работы Codex в проекте anar

## 1. Назначение проекта

Проект — Telegram Mini App для просмотра услуг, записи к врачу и личного кабинета. Владелец управляет расписанием, услугами, заявками и сопровождением через защищённую административную панель.

## 2. Технологический стек

- Python 3.11+; FastAPI; SQLAlchemy 2.x; asyncpg; PostgreSQL.
- Aiogram 3.x для Telegram-бота и уведомлений.
- Отдельный асинхронный worker; очередь фоновых заданий хранится в PostgreSQL.
- HTML, CSS и vanilla JavaScript для Mini App и административной панели.
- uv для зависимостей и запуска; версионированные SQL-миграции без Alembic.

Запрещены Flask, WSGI, SQLite, Alembic, Celery и Redis. Не добавляй новые runtime-зависимости без необходимости. Используй `uv sync`, `uv add` и `uv run`; не используй pip или Poetry. Не создавай повторно старый публичный сайт.

## 3. Текущая архитектура

- `miniapp/api.py` создаёт FastAPI, API-маршруты и раздаёт `fronted/miniapp/` и `admin_frontend/`.
- `miniapp/auth.py`, `booking.py`, `access.py`, `cabinet.py` и `admin.py` содержат API и серверные проверки доступа.
- `miniapp/models.py` описывает PostgreSQL-модели; `miniapp/migrations/` содержит SQL-миграции; `miniapp/migrate.py` применяет их.
- `miniapp/bot.py` — Telegram bot; `miniapp/worker.py` — отдельный worker; `miniapp/jobs.py` добавляет задания в durable PostgreSQL queue.
- `fronted/miniapp/` содержит Mini App и оригинальный canvas renderer летающих генов ДНК; `admin_frontend/` содержит защищённую панель.
- OpenSpec change хранит требования и задачи; Graphify — связи исходников и документов.

Локальная разработка запускает API, bot, worker и migration runner отдельными `uv run` командами на локальной PostgreSQL. Не запускай Docker, Compose, Caddy и production deployment для локальной задачи.

## 4. Общие правила

- Выполняй только текущую задачу. Не добавляй неподтверждённую бизнес-логику или UI.
- Перед работой проверь `git status --short`, текущую ветку и существующие пользовательские изменения. Не перезаписывай и не включай посторонние изменения.
- Работай только в `mini_app`, если пользователь не указал иначе. Основную ветку со старым сайтом не меняй.
- Не трогай действующую PostgreSQL базу пользователя и не удаляй данные. Для destructive/integration tests создавай отдельную временную БД или кластер.
- Не меняй секреты, production конфигурацию или реальные учётные данные. Не коммить `.env`, базы, дампы или персональные данные.

## 5. Работа с данными и миграциями

- PostgreSQL — единственное хранилище приложения. Используй параметризованные SQLAlchemy запросы и транзакции.
- Каждое изменение схемы сопровождай новой последовательно нумерованной SQL-миграцией. Не меняй ранее применённые миграции и не внедряй Alembic.
- Миграции должны быть checksum-проверяемыми, безопасно повторяться через runner и сохранять существующие данные.
- Тестовые клиенты и заявки должны использовать искусственные данные. Никогда не подключай тесты к рабочей БД.

## 6. Критические бизнес-инварианты

- Цены, расписание, права и статусы определяет backend; frontend не считается границей безопасности.
- Базовый кабинет открывается после записи или создания заявки. Права сопровождения выдаются по решению администратора для конкретного заказа.
- Запись, базовые права и задания создаются атомарно. Повтор запроса с тем же ключом не создаёт новые записи и уведомления.
- Исторические финансовые данные сохраняются. Платёжный статус не выдаёт права и не считается подтверждением новой заявки.
- Платные функции сопровождения доступны по конкретному `Program.order_id` и активному grant только в пределах активной программы и текущего периода, вручную отмеченного администратором как оплаченный. Предоплата будущего периода доступ не открывает.
- PostgreSQL exclusion constraint и транзакционные проверки запрещают двойное/пересекающееся бронирование. Подтверждённая запись не имеет платёжного таймера.
- Перенос сохраняет историю, освобождает старый интервал, отменяет старые напоминания и создаёт новые.
- Без действующего оплаченного периода клиент не получает задачи, чек-ины, прогресс и материалы сопровождения; напоминания не отправляются. Трекер привычек доступен при таком периоде или при завершённой консультации с оплаченным заказом этого клиента. История сохраняется для администратора. Профиль, записи и материалы отдельно предоставленной консультации остаются доступны по базовым правам.
- Не сохраняй клинические сведения, кроме имени, возраста, веса и темы, которые клиент вводит в мини-анкете конкретной консультации. Полную анкету выдавай только через защищённую карточку администратора, исключай её из списков, логов, аналитики и уведомлений. Чек-ины используют только утверждённые структурированные организационные варианты.

## 7. Worker и внешние интеграции

- Worker хранит задания в PostgreSQL, захватывает их через `FOR UPDATE SKIP LOCKED`, сохраняет lease до сети, восстанавливает просроченные leases и применяет ограниченные повторы.
- Старые платёжные задания завершаются без обращения к платёжному провайдеру.
- Для Telegram различай временное ограничение, окончательный отказ и неопределённый результат. Не повторяй доставку с неизвестным результатом.
- Не логируй секреты, токены, телефоны или содержимое персональных сообщений.
- Список Telegram получателей административных уведомлений задаётся необязательной переменной `ADM_IDS` через запятую; при отсутствии списка запись продолжает работать.
- Если Telegram credentials или HTTPS недоступны, проверь код безопасными тестовыми сценариями и укажи ограничение.

## 8. Mini App и дизайн

- Сохраняй бело-фиолетовую палитру, существующую типографику и исходную анимацию canvas летающих генов ДНК на всех экранах.
- Не заменяй renderer имитацией. Сохраняй `prefers-reduced-motion`, touch-доступность, адаптивность и Telegram WebView поведение.
- Не удаляй защиту admin API; авторизация проверяется сервером и CSRF применяется к state-changing admin операциям.
- Перед UI-изменениями используй проектный Impeccable playbook, сохраняй утверждённое визуальное направление и проверяй реальный интерфейс.

## 9. Порядок значимой разработки

1. Изучи актуальный Graphify граф и адресно проверь связанные исходники.
2. Подготовь или актуализируй OpenSpec change: `proposal.md`, `spec.md`, `design.md`, `tasks.md` на русском языке.
3. Реализуй согласованный с ТЗ объём, не меняя лишние сценарии.
4. Для существенной frontend работы используй `frontend-developer` и Impeccable; для бизнес-логики/тестов используй `test-automator`, когда это требуется правилами соответствующих skills.
5. Запусти целевые тесты через `uv run` и `unittest`, проверь затронутые API/сценарии.
6. Выполни `graphify update .`, синхронизируй OpenSpec и отметь только реально проверенные задачи.
7. Проверь diff, `git diff --check` и `git status --short`.

Не удаляй и не ослабляй тесты ради зелёного результата. Упрощённый процесс допускается для маленьких правок, не затрагивающих API, архитектуру, данные или бизнес-логику.

## 10. Команды разработки

```powershell
uv sync
uv run python -m miniapp.migrate
uv run uvicorn miniapp.api:app --reload --host 127.0.0.1 --port 8000
uv run python -m miniapp.bot
uv run python -m miniapp.worker
uv run python -m unittest discover -s tests
```

Перед миграцией укажи отдельную локальную PostgreSQL БД в `MINIAPP_DATABASE_URL`. Telegram bot требует действующий токен и разрешённый Telegram HTTPS Mini App URL; это не требуется для локального browser/API smoke test.

## 11. Завершение

Отвечай по-русски, кратко указывая реализованные изменения, проверки и ограничения. Создавай commit и push только по явному запросу пользователя; если запросил — включай только изменения текущей задачи и отправляй в `mini_app`.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- When graphify-out/graph.json exists, use the graph before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. For a precise structural lookup, run a terse `file:line` command — `graphify def NAME`, `graphify callers NAME` / `graphify callees NAME` (add `--depth 3` for callers of callers), `graphify chain FROM TO`, `graphify importers FILE`, `graphify tests NAME`, or `graphify outline FILE`; `callers` already cross-checks with rg, so do not grep again to confirm. Use `graphify query "<question>"` for a broad question about how a feature spans files. Read raw files only for the lines these commands point to. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.

## 17. OpenSpec для существенных изменений

При разработке новой функциональности или изменении архитектуры, API, базы данных либо бизнес-логики:

1. Сначала исследуй связи и затронутые модули через актуальный граф Graphify. Затем адресно проверь соответствующий исходный код.
2. Создай OpenSpec change с `proposal.md`, `spec.md`, `design.md` и `tasks.md`. Файл спецификации размещай по структуре, созданной схемой OpenSpec.
3. Веди предложение, требования, решение и задачи на русском языке.
4. До реализации существенных изменений согласуй требования с пользователем.
5. Реализуй согласованные задачи, проверь соответствующие тесты и пользовательские сценарии, а также соответствие спецификации.
6. После изменения исходного кода выполни `graphify update .` и проверь актуальность графа.
7. Синхронизируй спецификации и архивируй завершённый change средствами OpenSpec.

Для небольших исправлений, не затрагивающих архитектуру, API, базу данных и бизнес-логику, допускается упрощённый процесс. Это не отменяет проверку Graphify, если нужно найти связанные модули.

## 18. Impeccable и установленные субагенты

Для значимых изменений соблюдай следующий порядок:

1. Исследуй архитектуру и связи через Graphify, затем адресно проверь исходный код.
2. Подготовь change в OpenSpec с требованиями на русском языке и дождись согласования существенных требований.
3. Реализуй только согласованные задачи.
4. При изменении интерфейса используй субагента `frontend-developer` и обязательно вызывай `$impeccable`, следуя подходящему playbook. Сохраняй утверждённый дизайн; не начинай редизайн или Telegram Mini App без прямого запроса.
5. При изменении бизнес-логики или тестового покрытия используй `test-automator` для соответствующей задачи.
6. Исправь подтверждённые проблемы и повторно запусти затронутые проверки.
7. Обнови Graphify и синхронизируй/архивируй завершённый change средствами OpenSpec.

Используй `frontend-developer` и `test-automator` только для относящихся к ним задач; не запускай субагентов для мелких исправлений без необходимости. Агенты должны наследовать модель основной сессии: не задавай поле `model` в их TOML-конфигурациях.

`test-automator` обязан использовать `uv run` и стандартный `unittest`. Запрещено удалять, пропускать, ослаблять проверки или уменьшать существующее покрытие ради зелёного результата. Используй только искусственные данные пациентов и не обращайся к рабочей базе данных.
