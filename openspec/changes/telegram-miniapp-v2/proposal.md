# Proposal

## Why

Текущая запись сайта работает на Flask и SQLite и не поддерживает Telegram Mini App, безопасную оплату, клиентский кабинет и длительное сопровождение. Нужен единый защищённый контур услуг, расписания, заказов и фоновых процессов, который выполнит ТЗ v2 и сохранит публичный сайт и его фирменный frontend.

## What Changes

- Добавить FastAPI API и PostgreSQL core с SQLAlchemy 2.x и собственными checksum-проверяемыми SQL-миграциями без Alembic.
- Реализовать проверку Telegram `initData`, серверные сессии, права по оплаченным заказам, услуги, заказы, резервы, консультации и сопровождение.
- Интегрировать ЮKassa через идемпотентные попытки платежа, проверенные webhook-события, сверку и возвраты; не открывать кабинет по возврату с платёжной страницы.
- Добавить отдельные bot и worker процессы, PostgreSQL очередь с lease, повторными попытками и дедупликацией.
- Добавить клиентский Mini App и административные сценарии из ТЗ; использовать существующие HTML/CSS/JS, палитру и фактическую анимацию генов ДНК.
- Перевести точки входа действующего сайта и админки к общему календарю так, чтобы сайт не продолжал создавать независимые SQLite-записи.
- Добавить тесты, Compose, `.env.example` и инструкции запуска, миграции/переноса данных и восстановления.

## Capabilities

### New Capabilities

- `telegram-client-access`: Telegram authentication, server sessions, client access grants and resource ownership.
- `paid-booking`: service catalogue, common calendar, atomic reservations, orders, YooKassa payments and refunds.
- `client-programs`: consultation history, accompaniment periods, tasks, check-ins and protected materials.
- `background-processing`: durable queue, worker leases, retries, payment reconciliation and Telegram notifications.
- `admin-console`: owner authentication, administration, audit log, CSV and financial reporting.
- `miniapp-interface`: Mini App screens, access-aware navigation and visual continuity with the existing site.

### Modified Capabilities

None. No OpenSpec capability specifications currently exist.

## Impact

Affected areas include `pyproject.toml`/`uv.lock`, new FastAPI/SQLAlchemy/PostgreSQL modules, versioned migrations, bot and worker entry points, the existing Flask booking/admin API integration, `fronted/`, `admin_frontend/`, tests, `.env.example`, Docker Compose and deployment documentation. The existing website's pages, visual identity and Flask serving process remain in place; booking data must have one PostgreSQL-backed source of truth. Production credentials, legal documents and the production database are not available in the repository, so code and tests must fail closed and use synthetic/test data until the owner configures them.
