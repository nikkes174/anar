# Anar Telegram Mini App

Локальный проект Telegram Mini App для услуг врача, записи, оплаты и личного кабинета. API и защищённая административная панель обслуживаются FastAPI. Постоянные данные и очередь задач хранятся в PostgreSQL.

## Требования

- Python 3.11 или новее
- uv
- Локальный PostgreSQL
- Для реального запуска в Telegram: Telegram bot token и HTTPS адрес Mini App
- Для реальной оплаты: тестовые credentials ЮKassa

## Подготовка

Создайте локальную базу PostgreSQL, не подключаясь к рабочей базе с пользовательскими данными:

    createdb anar
    Copy-Item .env.example .env

Укажите в .env локальный MINIAPP_DATABASE_URL и SECRET_KEY. Для запуска бота задайте TELEGRAM_BOT_TOKEN, TELEGRAM_BOT_USERNAME и HTTPS MINIAPP_URL. Для оплаты используйте только тестовый магазин ЮKassa.

Установите зафиксированные зависимости и примените миграции:

    uv sync
    uv run python -m miniapp.migrate

Создайте первого администратора. PowerShell пример:

    $env:MINIAPP_ADMIN_USERNAME = "owner"
    $env:MINIAPP_ADMIN_PASSWORD = "replace-with-a-long-random-password"
    uv run python -m miniapp.bootstrap_admin
    Remove-Item Env:MINIAPP_ADMIN_PASSWORD

Команда создания администратора не меняет существующую учётную запись.

## Локальный запуск

Запускайте каждый процесс в отдельном терминале из корня проекта:

    uv run uvicorn miniapp.api:app --reload
    uv run python -m miniapp.bot
    uv run python -m miniapp.worker

FastAPI API и Mini App доступны на http://127.0.0.1:8000/miniapp/, административная панель — на http://127.0.0.1:8000/admin/. Бот требует HTTPS URL, настроенный в Telegram; обычный локальный HTTP URL не запускает Mini App из Telegram WebView. Административные API проверяют сессию и CSRF на сервере.

## Проверки

    uv run python -m unittest discover -s tests
    node --check fronted/miniapp/app.js
    node --check fronted/miniapp/dna-background.js
    node --check admin_frontend/assets/admin-console.js
    git diff --check

Интеграционные PostgreSQL тесты используют отдельную базу, указанную в TEST_DATABASE_URL. Перед запуском укажите только специально созданную базу с именем anar_test_... и задайте ANAR_TEST_DATABASE_ISOLATED=1. Тесты откажутся работать с другой базой.

## PostgreSQL backup и restore

Однократная резервная копия:

    $env:MINIAPP_DATABASE_URL = "postgresql://user:password@127.0.0.1:5432/anar"
    $env:BACKUP_DIR = "backups"
    bash scripts/backup-postgres.sh

Восстановление выполняйте только в отдельную пустую тестовую базу. Передайте соединение через PGRESTORE_DATABASE_URL и путь к дампу:

    pg_restore --exit-on-error --no-owner --no-acl --dbname "$env:PGRESTORE_DATABASE_URL" "backups/anar-example.dump"

Не применяйте restore с очисткой к рабочей или единственной копии базы. Сначала восстановите dump в отдельную базу и проверьте приложение и данные.

## Структура

- miniapp/ — FastAPI, Telegram bot, PostgreSQL models, SQL migrations и worker
- fronted/miniapp/ — Telegram Mini App и оригинальная DNA canvas animation
- admin_frontend/ — административный интерфейс, раздаваемый FastAPI
- tests/ — unittest проверки; PostgreSQL integration tests требуют отдельную тестовую базу
- openspec/ — требования и план изменения Mini App
- graphify-out/ — граф связей и обзор текущей архитектуры

В ветке mini_app нет старого сайта, Flask, WSGI, SQLite, Docker Compose или Caddy. Не запускайте тесты на пользовательской базе и не коммитьте .env, дампы или секреты.
