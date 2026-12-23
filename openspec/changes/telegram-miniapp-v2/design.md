# Design

## Context

Сейчас `main.py` и `admin_main.py` — отдельные Flask-приложения, `fronted/` и `admin_frontend/` — статические vanilla HTML/CSS/JS, а запись хранится в SQLite (`backend/booking`, `migrations/001_initial.sql`). Запись использует `BEGIN IMMEDIATE`, idempotency key, уникальный активный slot index и проверку пересечений. Анимация canvas-ДНК реализована в `fronted/site.js::initDnaBackground()` и глобальном слое `#dna-background-global`. ТЗ требует FastAPI/PostgreSQL core без потери существующего сайта и единого календаря.

## Goals / Non-Goals

**Goals:**

- Дать Mini App и существующим точкам входа один авторитетный источник услуг, доступности, резервов и оплаченных записей.
- Обеспечить безопасные, тестируемые платежи и server-side права.
- Сделать worker независимым процессом с восстановлением задач после перезапуска.
- Сохранить существующие страницы и фирменную анимацию.

**Non-Goals:**

- Не менять публичные тексты/дизайн существующего сайта вне подключения общего API.
- Не использовать медицинскую карту, принимать клинические анкеты или вложения клиента.
- Не запускать реальную ЮKassa, Telegram, миграцию production БД или резервное копирование без настроенных владельцем credentials и окружения.
- Не добавлять Celery, Redis, Alembic или отдельный frontend framework.

## Decisions

1. **FastAPI/PostgreSQL становится core для новых пользовательских и денежных данных.** Это выполняет обязательный стек ТЗ. Flask-сервисы сохраняют роль хостинга существующих страниц и совместимых точек входа. Их booking/admin API будут делегировать в FastAPI core; SQLite перестанет быть источником расписания. Альтернатива — оставить две базы или зеркалировать записи; она отвергнута, поскольку не обеспечивает атомарность общего календаря.

2. **Core разделён на API, доменные сервисы, SQLAlchemy async models и отдельные процессы bot/worker.** FastAPI и worker вызывают общие доменные функции и транзакционные repository operations. Для бота используется aiogram 3; для внешнего HTTP — ограниченный по времени async client. Бизнес-логику не помещать в Flask proxy или frontend.

3. **Миграции PostgreSQL — нумерованные SQL-файлы и отдельный runner.** Runner сверяет SHA-256, сериализует запуск advisory lock и применяет новые версии только один раз в транзакции. `Base.metadata.create_all()` не используется. Отдельный явный импортёр копирует legacy slots/appointments/admin из SQLite после backup и dry-run; production DB не читается автоматически.

4. **Пересечения защищаются в приложении и БД.** Резерв создаётся короткой транзакцией с row lock, а PostgreSQL exclusion constraint на активных timestamp ranges запрещает пересекающиеся интервалы даже при гонке. Expired reservation не снимается, пока платеж остаётся неопределённым. Поздний success фиксирует оплату и создаёт задачу согласования вместо второй записи.

5. **Платёжные события неизменяемы, права выводятся из подтверждённых заказов.** Каждая попытка получает сохранённый idempotence key. Webhook сначала разрешает объект заказа по payment id, затем проверяет актуальное состояние через YooKassa API, магазин, сумму и валюту, и только потом одной транзакцией записывает event, order state, grant и outbox jobs. Return URL является только поводом для проверки статуса.

6. **Сессии Mini App — непрозрачные короткоживущие серверные tokens.** Исходный Telegram initData проверяется по официальному HMAC, возрасту и одноразовой защите от повторного обмена. Клиент передаёт только initData; identity, роль, цена, оплата и grant берутся из БД. Admin использует отдельную серверную сессию/роль.

7. **Worker использует PostgreSQL как очередь.** Захват выполняется с `FOR UPDATE SKIP LOCKED`, запись lease коммитится до внешнего запроса, зависший job возвращается после timeout. Handler проверяет актуальность состояния и idempotency key, применяет bounded exponential backoff и хранит safe error summary. Telegram delivery остаётся at-least-once с дедупликацией на уровне приложения.

8. **Frontend остаётся vanilla HTML/CSS/JS.** Mini App добавляется отдельной страницей под `fronted/miniapp`, использует существующие CSS tokens, шрифты, карточки и переходы. Renderer ДНК будет вынесен из `site.js` в переиспользуемый module и вызван сайтом и Mini App в одном постоянном background host; видимые screens заменяются внутри, не уничтожая слой.

9. **Существующая админка расширяется на той же visual system.** Текущие UI сценарии расписания и записей сохраняются; поверх core добавляются клиентские, платежные, program/material, settings, audit и аналитика. Все новые API проходят серверный admin authorization; legacy web gateway не принимает доверенные роли от browser.

10. **Проверки используют синтетические данные и isolated PostgreSQL.** Unit tests мокают Telegram/YooKassa HTTP, а concurrency/SQL tests запускаются против отдельного PostgreSQL test service. Тесты не подключаются к рабочей SQLite или production базе.

## Risks / Trade-offs

- [Нельзя сохранить единую атомарность, пока старый Flask booking пишет в SQLite] → перевести его endpoints на core proxy и предоставить явный миграционный импорт; не включать оба хранилища параллельно.
- [ЮKassa/Telegram credentials и правовые документы отсутствуют] → проверять конфигурацию при запуске/публикации; fail closed, использовать тестовый магазин или mock; не добавлять фиктивные договоры.
- [PostgreSQL локально может быть недоступен] → Compose и тестовый service являются обязательным воспроизводимым окружением; unit tests остаются доступными без внешнего сервиса.
- [Обновление прежнего booking UI через proxy добавляет сетевой hop] → процессы связываются только по loopback/private Compose network с короткими timeouts, безопасными ошибками и health checks.
- [Canvas-анимация может быть дорогой в Telegram WebView] → сохраняется оригинальная реализация с offscreen release, reduced-motion, частотой mobile frames и pointer-events disabled.

## Migration Plan

1. Добавить schema v1, миграционный runner и сервисы, не переключая существующий Flask routing.
2. Запустить PostgreSQL в локальном тестовом окружении; применить миграции, прогнать concurrency tests и создать/проверить backup/import dry-run.
3. Настроить владельцем PostgreSQL и credentials, сделать backup старой SQLite базы и выполнить явный импорт с отчётом о перенесённых записях.
4. Развернуть FastAPI и проверить health/auth/payment test mode; переключить совместимые Flask booking/admin routes на API и убедиться, что API не создаёт SQLite-записи.
5. Развернуть bot/worker и Mini App, проверить YooKassa test store и приёмочные сценарии.
6. Rollback до переключения: остановить новые процессы и восстановить предыдущую версию Flask routing/SQLite backup. После переключения сверять и экспортировать новые записи до возврата к legacy DB; не выполнять автоматическую обратную запись.

## Open Questions

- Для production владелец должен предоставить проверенные legal document versions/URLs, Telegram token, YooKassa test/live credentials, owner Telegram IDs, домены и параметры fiscal receipts. Их отсутствие не меняет кодовый контракт и не разрешает включать платежи в live mode.
- До production владелец должен подтвердить, какие услуги по фактическому формату продажи разрешено принимать через YooKassa внутри Telegram, либо выбрать Telegram Stars там, где это обязательно.
