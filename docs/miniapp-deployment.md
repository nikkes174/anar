# Развёртывание Mini App v2

## Конфигурация

1. Установите Docker Compose v2 и направьте DNS `PUBLIC_DOMAIN` и `ADMIN_DOMAIN` на сервер. Откройте внешние TCP-порты 80 и 443; Caddy получает и продлевает TLS-сертификаты.
2. Скопируйте `.env.example` в `.env`. Сгенерируйте отдельные случайные `SECRET_KEY` и `POSTGRES_PASSWORD`, задайте токен бота, владельца в `ADMIN_TELEGRAM_IDS`, тестовые или production credentials ЮKassa и реальные домены.
3. Укажите в `LEGACY_DATABASE_DIR` каталог с резервной копией текущего `anar.sqlite3`. Он монтируется существующими Flask-приложениями и импортёром; импортёр читает файл только для чтения.
4. Сохраните действующий `SECRET_KEY` Flask сайта при переходе: SQLite импортёр использует прежний ключ для проверки повторных заявок и их идемпотентности.
5. Сначала включайте запись только после публикации проверенных юридических документов в административной панели. API намеренно отклоняет оформление, когда нет актуальных опубликованных согласий. Значения из `.env.example` не являются юридическими документами.

## Первый запуск

Если старый сайт уже содержит расписание, остановите публичный и административный процессы на период переноса. Сделайте проверенную резервную копию SQLite и PostgreSQL. Затем выполните:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose --env-file .env run --rm migrate
docker compose --profile migration --env-file .env run --rm import-legacy --dry-run
docker compose --profile migration --env-file .env run --rm import-legacy
docker compose --env-file .env up -d --build
```

Импортёр открывает SQLite только для чтения. Он переносит интервалы, записи, статусы и сохранённые согласия, повторно запускается без дублирования и выводит только количество строк. Не запускайте импорт поверх несовпадающей целевой базы без проверки отчёта и резервной копии.

Создайте владельца один раз. Временно добавьте `MINIAPP_ADMIN_USERNAME` и `MINIAPP_ADMIN_PASSWORD` (не короче 15 символов) в защищённое окружение Compose, затем выполните:

```powershell
docker compose --env-file .env exec api uv run --no-sync python -m miniapp.bootstrap_admin
```

Удалите временный пароль из окружения после команды. Скрипт не меняет существующую учётную запись.

Проверьте `https://PUBLIC_DOMAIN/health/ready`, `https://PUBLIC_DOMAIN/miniapp/` и `https://ADMIN_DOMAIN/`. В BotFather задайте Web App URL `MINIAPP_URL`, включите Main Mini App и задайте menu button. Поставьте webhook ЮKassa на `https://PUBLIC_DOMAIN/api/payments/yookassa/webhook`.

## Процессы и резервные копии

Compose запускает PostgreSQL, отдельный migration job, FastAPI, aiogram bot, PostgreSQL worker, существующие Flask public/admin приложения, Caddy и ежедневный `pg_dump` с локальным хранением 14 дней. Перенос сайта на единый календарь включается `MINIAPP_CORE_API_URL`; публичный Flask маршрут `/api/booking` тогда проксируется в PostgreSQL API. Миграции применяются отдельно до запуска API.

Настройте копирование `postgres_backups` на отдельное защищённое хранилище и регулярно проверяйте восстановление в изолированной базе. Локальный Docker volume не является достаточной резервной копией при потере сервера. До первого запуска сделайте резервную копию существующей SQLite базы вне контейнерного volume.

Для тестовой приёмки используйте отдельную PostgreSQL базу, тестовый магазин ЮKassa, синтетические данные и staging домены. Перед production отдельно подтвердите допустимую платёжную модель для услуг, которые продаются внутри Telegram, требования локализации/хранения и юридические документы. Если Telegram требует Stars для конкретного продукта, не включайте продажу через ЮKassa до согласования.

## Команды проверки и обновления

```powershell
uv run python -m unittest discover -s tests
docker compose --env-file .env run --rm migrate
docker compose --env-file .env ps
```

Миграции повторно проверяют checksum и не меняют уже применённые файлы. Новую схему оформляйте следующей пронумерованной SQL-миграцией в `miniapp/migrations/`; рабочее обновление не использует `Base.metadata.create_all()`.
