# План самостоятельного Telegram Mini App

> Исторический план. Платёжный сценарий заменён оформлением заявок без онлайн-оплаты. Актуальное поведение описано в `docs/telegram-miniapp-v2.md` и OpenSpec.

## Ограничения и сохранность

- Работать только в `mini_app`; основную ветку не изменять.
- Не выполнять операции удаления, пересоздания или миграции над существующей пользовательской БД. Все реальные PostgreSQL проверки проводить на отдельной временной тестовой БД.
- Удалять старые исходники сайта и SQLite-механизмы, но сохранить фактическую анимацию ДНК, нужные шрифты, стили, графику и Mini App/admin интерфейсы.
- Локально запускать API, bot, worker и миграции через `uv`; Docker, Compose, Caddy и production-развёртывание не использовать.

## Этапы

1. [x] Удалить Flask/WSGI, старый backend, SQLite importer, прежние миграции и тесты, старые страницы и deployment файлы. Оставить Mini App и PostgreSQL части.
2. [x] Перенести Mini App и admin frontend на FastAPI static routes, разрешить Telegram WebApp SDK через CSP и сохранить закрытые admin API.
3. [x] Исправить повторное создание/сверку платежа, 24-часовой Idempotence-Key, HTTP 200 webhook и отзыв grant по точному order.
4. [x] Исправить освобождение истёкшего резерва, ограничение пересечений PostgreSQL и повторную запись; late success сохраняет оплату и уходит на ручное согласование.
5. [x] Исправить запуск worker, retry outcomes Telegram, напоминания, завершение сроков и проверку grants для задач/чек-инов.
6. [x] Реализовать историю покупок, повторную покупку, шесть разделов кабинета, структурированные чек-ины и запросы переноса/отмены.
7. [x] Очистить runtime зависимости, `.env.example`, локальные инструкции, AGENTS.md, OpenSpec и продуктовый контекст; добавить README.md и architecture.md.
8. [x] На временном PostgreSQL кластере проверить миграции, конкурентный резерв, идемпотентную оплату, возврат, точные grants, запрос изменения записи, API startup и backup/restore.
9. [x] Повторно проверить весь код и frontend, обновить Graphify и выполнить diff-check; commit `pr` и push в `mini_app`.

## Выполнение

| Этап | Статус | Проверка |
|---|---|---|
| Анализ ТЗ, AGENTS.md, OpenSpec и Graphify | Готово | Проверены связи приложения и текущий OpenSpec change |
| Архитектурная очистка | Готово | Удалены старые приложения, страницы, импортер, миграции и deployment файлы |
| FastAPI frontend/CSP | Готово | Локальный uvicorn: health/live, health/ready, /miniapp/ и /admin/ дали HTTP 200; CSP содержит https://telegram.org |
| Платежи и бронирование | Реализовано; частично проверено на PostgreSQL | 46 тестов; подтверждены повторный платёж, late success, refund grant scope и конкурентное ограничение пересекающихся резервов |
| Worker и сопровождение | Реализовано; внешний delivery не проверен | Worker запущен на пустой тестовой БД; PostgreSQL тест проверил истечение программы и отмену напоминания. Внешние Telegram уведомления не отправлялись |
| Mini App/admin | Реализовано; внешний Telegram WebView не проверен | Проверены static routes, CSP, JavaScript syntax, Impeccable detect, login и авторизованный admin API запрос с синтетическим owner в PostgreSQL; запрос клиента на перенос/отмену также проверен |
| Документация и тесты | Готово | Добавлены README.md, architecture.md, изолированные PostgreSQL tests, обновлены specs и uv.lock |
| Финальная проверка, Graphify, commit/push | Готово | 46 тестов, строгая OpenSpec validation, Graphify update, uv lock check, Python/JS syntax и diff-check пройдены; live Telegram WebView/YooKassa требуют credentials и HTTPS |

## Проверки, требующие окружения

- Telegram initData/WebView и live ЮKassa требуют действующих тестовых credentials; не подменять production credentials.
- Worker restart/retry и все pause/resume переходы именно через PostgreSQL остались незавершёнными сценариями; unit проверки lease/backoff и интеграционная проверка истечения сопровождения прошли.
- PostgreSQL acceptance выполнять только на отдельном тестовом database/cluster; существующие данные оставить без изменений.
- Временный PostgreSQL кластер создан в %TEMP%; системная пользовательская база не подключалась. Внешний бот не запускался, поэтому фактическая доставка сообщений и Telegram WebView не подтверждены.
