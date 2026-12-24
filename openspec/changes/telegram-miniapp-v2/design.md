# Design

## Context

Текущий код имеет PostgreSQL/FastAPI ядро и vanilla HTML/CSS/JS Mini App и admin UI, однако ранее добавленные legacy-модули сайта, SQLite-тесты и Compose/Caddy документация делают структуру противоречивой. Платёжная сверка использует один Idempotence-Key, но повтор create после 24 часов опасен; резервы, уведомления и статусы сопровождения требуют более строгих переходов.

## Goals / Non-Goals

**Goals:**

- Оставить один API и один источник данных PostgreSQL; FastAPI раздаёт `/miniapp/` и `/admin/`.
- Удержать бизнес-правила оплаты, доступа и бронирования на сервере и в PostgreSQL constraints.
- Сделать повторные платежные/worker операции безопасными, включая 24-часовой предел идемпотентности.
- Сохранить понятную историю заказов/записей и доступ к каждому сопровождению только по его заказу.
- Работать и тестировать локально отдельными `uv run` процессами без production инфраструктуры.

**Non-Goals:**

- Новая бизнес-функциональность за пределами Mini App ТЗ.
- Docker/Compose, Caddy, server, DNS, HTTPS или production deployment в этом этапе.
- Удаление или перестроение пользовательской PostgreSQL базы, data migration из старого сайта.
- Новые frontend framework, брокер, ORM migration framework или runtime storage.

## Decisions

1. **FastAPI — единая точка выдачи API и статики.** Роуты Mini App и admin API остаются защищёнными; frontend отдается только из текущих каталогов. CSP явно разрешает `https://telegram.org` для официального SDK. Старые website routes и Flask gateway удаляются.

2. **PostgreSQL и SQLAlchemy остаются авторитетными.** SQL migration 001 не меняется; новые поля и сущности добавляются новыми numbered migration файлами. Integration tests работают только с отдельной тестовой БД.

3. **Платёжная попытка никогда не меняет idempotence key.** До 24 часов без provider ID сверка повторяет исходный запрос с тем же ключом. После окна создание запрещено и ставится безопасный manual review, так как после истечения окна нельзя исключить уже созданный платеж. Pending/refund reconciliation создаёт следующий durable job даже при повторном provider status.

4. **Состояние резерва не делает pending платеж бессрочной блокировкой.** Доступность скрывает только неистёкшие `reserved` и `booked`. По истечении удержания worker проверяет provider; подтверждённый pending/canceled освобождает место. Неопределённая сеть оставляет возможность повторной проверки, но просроченный резерв не отображается как занятый, а задание истечения остаётся retryable до завершения сверки. При late success транзакция либо бронирует доступный интервал, либо сохраняет заказ и создаёт admin review без overlapping booking.

5. **Возврат изменяет только права его заказа.** Полный возврат отзывает связанные grants, переводит программу сопровождения в поддерживаемый PostgreSQL статус `terminated`, останавливает её jobs и отменяет консультацию с историей; partial refund не отзывает доступ. Cabinet program/task/check-in queries используют exact `Program.order_id`.

6. **Worker delivery имеет явный неопределённый исход.** Telegram RetryAfter сохраняет retryable delivery и backoff; окончательные Telegram ошибки записываются как failed; неизвестный outcome получает unknown и больше не отправляется, чтобы не дублировать потенциально доставленное сообщение. Lock и lease не удерживаются на сетевых вызовах.

7. **Получатель Telegram-доставки хранится отдельно от канала.** Канал остаётся допустимым `telegram`; nullable `admin_telegram_id` и частичные уникальные индексы отдельно дедуплицируют пользовательское уведомление и уведомление каждого Telegram-получателя для одного job. Admin delivery lookup всегда включает соответствующий Telegram ID.

8. **Сопровождение заканчивается и на backend, и в worker.** API проверяет оплаченный grant, статус периода, конец срока и часовую зону перед task/check-in действиями. Worker периодически переводит истёкшие active периоды в completed и останавливает связанные pending reminder jobs. История и разрешённые материалы сохраняются. Пауза хранит включительный интервал дат и same-day resume закрывает интервал валидной датой.

9. **Клиентское управление встречей — request workflow.** Клиент создаёт одну pending request `reschedule`/`cancel`; администратор отклоняет её либо исполняет через существующие move/cancel действия, которые закрывают запрос и сохраняют историю. При повторном назначении оплаченной консультации предыдущая бронь и напоминания отменяются, новые напоминания привязаны к новой брони.

10. **Финансы не зависят от источника подтверждения.** Аналитика суммирует уникальные `PaymentEvent` со статусом provider `succeeded`; уникальный provider event id не позволяет посчитать один платёж дважды независимо от первого способа сверки.

11. **Оригинальный визуальный мир сохраняется.** Mini App использует текущие бело-фиолетовые токены, typography и извлечённый без перерисовки original canvas DNA renderer на корневом контейнере для всех вкладок. Кабинет содержит шесть разделов после server-confirmed paid access. Покупка продления фильтрует услуги по `accompaniment` и выводит заголовок для сопровождения.

## Risks / Trade-offs

- При неизвестном исходе Telegram доставка отмечается unknown и не повторяется: это предотвращает дубли, но может оставить сообщение недоставленным.
- После 24 часов без provider ID безопаснее остановить повторный create и потребовать сверку; автоматический retry в этой ситуации мог бы создать второй платёж.
- Поздняя успешная оплата после освобождения интервала сохраняет финансовую операцию, но требует ручного согласования времени.
- Реальный Telegram WebApp и YooKassa checkout требуют тестовых credentials и HTTPS URL; локальный browser/API и provider transport tests не доказывают live интеграцию.

## Migration Plan

1. Удалить legacy приложения, старые страницы, SQLite scripts/tests и Compose/Caddy инструкции из текущей ветки.
2. Раздавать Mini App и admin UI напрямую через FastAPI и разрешить Telegram SDK CSP.
3. Добавить отдельные SQL migrations для structured check-ins и consultation change requests.
4. Исправить транзакции/повторы payments, booking expiry, worker delivery/reconciliation, точные grants и program expiry.
5. Обновить Mini App и admin request views, затем локальные docs, AGENTS/OpenSpec.
6. Применить миграции и проверить backend на отдельном PostgreSQL-кластере; выполнить frontend/static and backup/restore checks.
7. Обновить Graphify и выполнить commit/push только в `mini_app`.

## Open Questions

- Live Telegram и ЮKassa acceptance будет доступен только при тестовых токенах/магазине и разрешённом HTTPS Mini App URL; отсутствие этих credentials фиксируется как ограничение.
- Production routing/domains/HTTPS и место хранения production backups остаются вне текущего локального этапа.
