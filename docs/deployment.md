# Развёртывание публичного сайта и административной панели

Публичный сайт и админка запускаются как два отдельных Flask-приложения. Они используют один файл SQLite, но регистрируют разные наборы маршрутов.

## Локальная настройка

Скопируйте `.env.example` в `.env` и задайте:

- `CLINIC_TIMEZONE` — IANA-идентификатор часового пояса, например тот, который указан в настройках клиники.
- `PRIVACY_POLICY_URL` и `PRIVACY_POLICY_VERSION` — утверждённая ссылка и версия политики обработки данных.
- `SECRET_KEY` — случайную строку не короче 32 байт.
- `DATABASE_PATH` — общий путь к SQLite-файлу.
- `PUBLIC_DOMAIN` и `ADMIN_DOMAIN` — домены без схемы при production-развёртывании.
- `TRUSTED_PROXY_HOPS=0` по умолчанию отключает доверие к `X-Forwarded-For`.
- Для одного Caddy на этом же VPS задайте `TRUSTED_PROXY_HOPS=1` и оставьте `TRUSTED_PROXY_CIDRS=127.0.0.1/32,::1/128`.

До настройки корректного часового пояса и политики публичный API не принимает персональные данные. Не добавляйте реальные секреты в `.env.example` или Git.

Подготовьте базу и первого администратора:

```powershell
uv run python scripts/migrate.py
uv run python scripts/create_admin.py
```

`create_admin.py` запрашивает логин и пароль в терминале; пароль не выводится на экран и не записывается в исходники.

Запустите в двух терминалах:

```powershell
uv run main.py
```

Публичный сайт: `http://127.0.0.1:5000`.

```powershell
uv run admin_main.py
```

Админка: `http://127.0.0.1:5001`.

## Production на одном VPS

Задайте `APP_ENV=production`, отдельные `PUBLIC_DOMAIN` и `ADMIN_DOMAIN`, корректный `CLINIC_TIMEZONE`, утверждённые параметры политики, сильный `SECRET_KEY` и абсолютный `DATABASE_PATH`. `PUBLIC_HOST` и `ADMIN_HOST` обязаны оставаться `127.0.0.1` или `::1`; production-конфигурация отклонит публичные bind-адреса. Не открывайте порты 5000 и 5001 в firewall и привяжите upstream Caddy только к loopback. Каталог с БД должен быть доступен на запись только системному пользователю приложений и не должен находиться внутри `fronted/` или `admin_frontend/`.

При первом релизе и каждом обновлении применяйте только новые миграции:

```sh
uv run python scripts/migrate.py
```

Для production используйте WSGI-сервер, например Gunicorn из extra `production`:

```sh
uv sync --extra production
uv run gunicorn --bind 127.0.0.1:5000 --workers 2 wsgi:app
uv run gunicorn --bind 127.0.0.1:5001 --workers 2 admin_wsgi:app
```

Оба процесса должны получать одинаковые значения `SECRET_KEY`, `DATABASE_PATH`, `CLINIC_TIMEZONE`, `PUBLIC_DOMAIN`, `ADMIN_DOMAIN` и политики. Не публикуйте порты Flask напрямую в интернет.

Для одного локального Caddy настройте `TRUSTED_PROXY_HOPS=1`. Приложение читает `X-Forwarded-For` только если непосредственный peer входит в `TRUSTED_PROXY_CIDRS`; по умолчанию заголовок игнорируется. Если между Caddy и приложением есть дополнительные прокси, указывайте только фактическое число доверенных hops и их CIDR-сети. Не добавляйте в список сети клиентов.

Пример Caddyfile:

```caddyfile
{$PUBLIC_DOMAIN} {
    reverse_proxy 127.0.0.1:5000 {
        header_up X-Forwarded-For {remote_host}
    }
}

{$ADMIN_DOMAIN} {
    reverse_proxy 127.0.0.1:5001 {
        header_up X-Forwarded-For {remote_host}
    }
}
```

Caddy завершает HTTPS и передаёт исходный `Host`. Приложения не используют произвольные `X-Forwarded-*` заголовки для проверки host или origin. Админка не разрешает wildcard CORS и выдаёт host-only cookies.

## SQLite и резервные копии

Миграция включает WAL. Не копируйте только файл `.sqlite3`, пока приложение работает. Создавайте согласованную резервную копию через SQLite Backup API, например:

```sh
uv run python -c "import sqlite3; source=sqlite3.connect('instance/anar.sqlite3'); target=sqlite3.connect('anar-backup.sqlite3'); source.backup(target); target.close(); source.close()"
```

Храните резервные копии вне публичных каталогов с ограниченными правами доступа и проверьте восстановление на отдельной копии до использования.
