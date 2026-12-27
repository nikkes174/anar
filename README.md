# Anar Telegram Mini App

Локальный проект Telegram Mini App для услуг врача, записи, заявок и личного кабинета. API и защищённая административная панель обслуживаются FastAPI. Постоянные данные и очередь задач хранятся в PostgreSQL.

## Требования

- Python 3.11 или новее
- uv
- Локальный PostgreSQL
- Для реального запуска в Telegram: Telegram bot token и HTTPS адрес Mini App

## Локальная подготовка

Создайте локальную базу PostgreSQL, не подключаясь к рабочей базе с пользовательскими данными:

    createdb anar
    Copy-Item .env.example .env

Для локального запуска задайте `APP_ENV=development`, `APP_HOST=127.0.0.1`, `APP_PORT=1488`, локальный `MINIAPP_DATABASE_URL` и `MINIAPP_SESSION_COOKIE_SECURE=false`. Укажите постоянный `SECRET_KEY`, `TELEGRAM_BOT_TOKEN` и доступный Telegram адрес `MINIAPP_URL` с HTTPS. При необходимости укажите `TELEGRAM_BOT_USERNAME`. Единый запуск проверяет подключение к PostgreSQL и применяет новые SQL-миграции автоматически. Платёжные реквизиты не требуются.

Установите зафиксированные зависимости:

    uv sync

Укажите Telegram ID администраторов в `ADM_IDS` через запятую. Войдите через Mini App в Telegram: для этих пользователей появится кнопка «Админка». Сессия создаётся автоматически; после изменения `ADM_IDS` перезапустите приложение. Логин и пароль не нужны.

## Локальный запуск

Запустите API, бота и worker в одном терминале из корня проекта:

    uv run main.py

Команда читает `.env`, проверяет PostgreSQL, применяет миграции и выводит состояние компонентов. Остановить всё можно через Ctrl+C. Mini App доступен на http://127.0.0.1:1488/miniapp/, административная панель — на http://127.0.0.1:1488/admin/. Для запуска Mini App из Telegram `MINIAPP_URL` должен быть HTTPS адресом, который открывается из Telegram; локальный HTTP адрес подходит только для просмотра в браузере. При временном разрыве с PostgreSQL worker повторяет подключение.

## Развёртывание на Ubuntu VPS

Установите Docker Engine и Compose v2 по [инструкции Docker для Ubuntu](https://docs.docker.com/engine/install/ubuntu/). На VPS понадобится домен с DNS-записью на адрес сервера и HTTPS-прокси на хосте.

Клонируйте ветку и подготовьте окружение

    git clone --branch mini_app --single-branch https://github.com/nikkes174/anar.git
    cd anar
    cp .env.example .env
    chmod 600 .env

Замените в `.env` все заглушки. Укажите `POSTGRES_DB`, `POSTGRES_USER`, длинный случайный `POSTGRES_PASSWORD` из букв, цифр, `-` и `_`, отдельный случайный `SECRET_KEY` длиной не менее 32 байт, токен бота, `ADM_IDS` и публичный HTTPS-адрес `MINIAPP_URL`. Для генерации случайных значений можно использовать `openssl rand -hex 32`. Compose формирует адрес PostgreSQL из `POSTGRES_*`; при локальном запуске `MINIAPP_DATABASE_URL` задаётся отдельно. Не публикуйте `.env` и не передавайте его через Git.

Соберите и запустите сервисы

    docker compose config --quiet
    docker compose up -d --build
    docker compose ps
    docker compose logs -f app

Приложение ожидает готовности PostgreSQL, применяет SQL-миграции и запускает API, бота и worker. Проверка готовности доступна на `http://127.0.0.1:1488/health/ready`. PostgreSQL не публикует порт хоста. Том `postgres-data` хранит базу, `private-materials` хранит приватные материалы. Не выполняйте `docker compose down -v` на рабочем сервере.

### HTTPS через Nginx на хосте

Настройте Nginx как внешний для Compose reverse proxy. Пример конфигурации виртуального хоста, замените домен своим

    server {
        listen 80;
        server_name miniapp.example.com;
        location / {
            proxy_pass http://127.0.0.1:1488;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }

После проверки DNS и конфигурации получите сертификат, например через Certbot с модулем Nginx, и включите перенаправление HTTP на HTTPS

    sudo nginx -t
    sudo systemctl reload nginx
    sudo certbot --nginx -d miniapp.example.com

Укажите тот же HTTPS-домен в `MINIAPP_URL`. Административная панель остаётся защищённой серверной проверкой Telegram ID. При необходимости ограничьте доступ к ней на прокси.

### Резервное копирование и обновление

Создавайте копии базы и приватных материалов в защищённом каталоге вне репозитория

    mkdir -p ../anar-backups
    chmod 700 ../anar-backups
    umask 077
    docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > ../anar-backups/database.dump
    docker compose exec -T app tar -C /app/var -czf - private-materials > ../anar-backups/materials.tar.gz

Храните копии отдельно от VPS и регулярно проверяйте восстановление в изолированной среде. Для восстановления базы используйте `pg_restore` в отдельную пустую базу. Материалы восстанавливайте в отдельный том с владельцем UID/GID 10001. Не удаляйте рабочие тома.

Перед обновлением сделайте резервную копию, затем обновите код и пересоберите приложение

    git pull --ff-only origin mini_app
    docker compose up -d --build
    docker compose ps
    docker compose logs --tail=100 app

Миграции применяются при запуске. Для остановки без удаления данных используйте `docker compose down`.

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

В ветке mini_app нет старого сайта, Flask, WSGI или SQLite. Не запускайте тесты на пользовательской базе и не коммитьте .env, дампы или секреты.
