# Tasks

## 1. Core setup and PostgreSQL schema

- [x] 1.1 Добавить FastAPI, SQLAlchemy 2.x, asyncpg, uvicorn, httpx и aiogram через `uv`; проверить lock resolution и запуск текущих тестов.
- [x] 1.2 Создать core configuration, async engine/session, health endpoint и entrypoint; проверить unit-тестом конфигурацию и health response.
- [x] 1.3 Добавить SQLAlchemy модели и первую SQL migration с checksum/constraints для идентичности, согласий, услуг, заказов, слотов, доступов, сопровождения, jobs и audit.
- [x] 1.4 Реализовать PostgreSQL migration runner с advisory lock, проверкой checksum и повторным запуском.
- [x] 1.5 Реализовать отдельный dry-run/import CLI из SQLite и инструкцию backup/import; проверить на временной SQLite копии, не читая рабочую БД.

## 2. Telegram identity, rights and shared booking

- [x] 2.1 Реализовать Telegram initData signature/freshness/replay validation и серверные сессии.
- [x] 2.2 Реализовать серверный каталог услуг и версионированные условия с замороженной ценой заказа.
- [x] 2.3 Реализовать публичную доступность и атомарные резервирования с PostgreSQL overlap constraint.
- [x] 2.4 Добавить клиентские order/access APIs и проверки владельца/типа grant.
- [x] 2.5 Подключить legacy Flask booking/admin calendar operations через core gateway и обновить deployment docs; добавить явный SQLite import.

## 3. YooKassa payment and refund lifecycle

- [x] 3.1 Реализовать YooKassa HTTP client с серверной суммой, idempotence key, timeout и mock transport checks.
- [x] 3.2 Реализовать payment attempt lifecycle, webhook verification/reconciliation и immutable payment events.
- [x] 3.3 Реализовать grant issuance, полный/частичный возврат, late-success reconciliation и admin task.
- [x] 3.4 Реализовать клиентский статус оплаты и return flow без доверия к return URL.

## 4. Worker, bot and accompaniment

- [x] 4.1 Реализовать durable PostgreSQL queue с SKIP LOCKED, lease reclaim, backoff, max attempts, dedupe и safe error record; покрыть claim/finish/backoff unit tests.
- [x] 4.2 Добавить обработчики сверки платежей, истечения резервов, уведомлений/напоминаний и обновления задач.
- [x] 4.3 Реализовать aiogram `/start`, кнопку Mini App и нейтральные уведомления.
- [x] 4.4 Реализовать accompaniment period, pause/resume, task template snapshot, task results, progress, check-ins и material ownership.
- [x] 4.5 Документировать команды bot/worker и переменные окружения.

## 5. Administrative API and console

- [x] 5.1 Реализовать owner/admin authentication, sessions, role checks и bootstrap command.
- [x] 5.2 Реализовать admin APIs для overview, клиентов, заявок, расписания, услуг, сопровождения, материалов, оплат и настроек.
- [x] 5.3 Реализовать audit log и commercial analytics/CSV без медицинских сведений.
- [x] 5.4 Расширить существующую `admin_frontend/` на vanilla JS, сохранив текущие расписание/записи; JS syntax и protected admin auth/CSRF покрыты проверками.

## 6. Mini App frontend and DNA background

- [x] 6.1 Переиспользовать фактический canvas DNA renderer сайта в Mini App; проверены один host, pointer-events, reduced-motion и существующая главная.
- [x] 6.2 Реализовать Mini App bootstrap, услуги, календарь, оформление, документы/согласия, оплату и состояния ожидания/ошибки/успеха; JS syntax проверен.
- [x] 6.3 Создать кабинет после оплаты с навигацией и состояниями доступа, задачами, материалами, профилем и чек-инами; закрытые API проверяют владельца и grant.
- [ ] 6.4 Проверить Mini App через Impeccable playbook и браузер на мобильном/desktop размере; исправить подтверждённые контрастные, responsive и interaction проблемы.

## 7. Deployment and full acceptance

- [x] 7.1 Добавить Compose services, health checks и routing для PostgreSQL/API/bot/worker/существующих Flask frontends.
- [x] 7.2 Обновить `.env.example` и руководство запуска, миграции, backup/restore, BotFather, HTTPS и YooKassa test mode.
- [ ] 7.3 Прогнать live acceptance tests для auth, двойной брони, платежей, прав, late payment, refunds, worker restart, admin и общего календаря в тестовом окружении.
- [ ] 7.4 Запустить `graphify update .`, frontend browser review и проверить существующий сайт/admin; обновить план и архивировать change после завершения оставшихся этапов.

## Проверки, ожидающие окружение/доступ

- [ ] Запустить миграцию и конкурентные резервации на изолированном PostgreSQL. Docker Compose config проходит, но Docker Desktop daemon сейчас недоступен.
- [ ] Проверить авторизованные Mini App/admin flows в browser с тестовыми Telegram credentials и PostgreSQL; экран входа, адаптивность 390×844 и широкого экрана проверены. Impeccable telemetry оставлен выключенным.
- [ ] Выполнить end-to-end с тестовым магазином ЮKassa, Telegram bot credentials и PostgreSQL; никаких production credentials в проект не добавлялось.
- [ ] Проверить Compose startup/backup restore на работающем Docker Engine.

## Workflow follow-up

- Перед production владелец предоставляет юридически проверенные документы, Telegram/YooKassa credentials, owner IDs, домены и fiscal receipt settings.
- Проверить разрешённую Telegram payment model для конкретной услуги; не включать production платежи, пока вопрос не подтверждён.
