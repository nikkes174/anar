# Graph Report - anar  (2026-12-24)

## Corpus Check
- 40 files · ~54,120 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 733 nodes · 2521 edges · 29 communities (23 shown, 6 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 140 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- initDnaBackground
- _dsn
- app.js
- AGENTS.md — правила работы Codex в проекте anar
- admin.js
- admin.py
- План самостоятельного Telegram Mini App
- YooKassaClient
- enqueue_job
- MiniAppSchemaInvariantTestCase
- login.js
- Anar Telegram Mini App
- Архитектура проекта
- anar
- admin-console.js
- finish_job
- Product
- miniapp/migrations/001_initial.sql
- cabinet.py
- bot.py
- Техническое задание — Telegram Mini App Anar Suleymanov
- test_miniapp_core.py
- worker.py
- payments.py
- booking.py
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 65 edges
2. `_owner()` - 53 edges
3. `User` - 37 edges
4. `Base` - 35 edges
5. `CoreSettings` - 34 edges
6. `verify_and_apply_refund()` - 34 edges
7. `_audit()` - 34 edges
8. `create_payment()` - 29 edges
9. `_utcnow()` - 29 edges
10. `_dsn()` - 27 edges

## Surprising Connections (you probably didn't know these)
- `PostgreSQLDefectIntegrationTestCase` --uses--> `AdminUser`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/models.py
- `YooKassaClientTestCase` --uses--> `YooKassaClient`  [INFERRED]
  tests/test_miniapp_core.py → miniapp/payments.py
- `YooKassaClientTestCase` --uses--> `YooKassaError`  [INFERRED]
  tests/test_miniapp_core.py → miniapp/payments.py
- `create_order()` --uses--> `Program`  [INFERRED]
  miniapp/booking.py → miniapp/models.py
- `verify_and_apply_refund()` --uses--> `Program`  [INFERRED]
  miniapp/payments.py → miniapp/models.py

## Import Cycles
- None detected.

## Communities (29 total, 6 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "_dsn"
Cohesion: 0.06
Nodes (14): create_app(), _dotenv_values(), _integer(), create_engine(), create_session_factory(), get_session(), apply_migrations(), _dsn() (+6 more)

### Community 2 - "app.js"
Cohesion: 0.21
Nodes (38): button(), checkPayment(), createCheckoutForm(), dateValue(), formatDate(), formatDateTime(), formatMoney(), header() (+30 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.16
Nodes (33): addDays(), api(), clearSlotError(), dateLabel(), dateParts(), initialize(), loadAppointments(), loadDashboard() (+25 more)

### Community 6 - "admin.py"
Cohesion: 0.11
Nodes (79): admin_documents(), admin_materials(), admin_programs(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log() (+71 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 8 - "YooKassaClient"
Cohesion: 0.21
Nodes (3): YooKassaClient, YooKassaError, YooKassaClientTestCase

### Community 11 - "login.js"
Cohesion: 0.40
Nodes (3): errorMessage, form, submitButton

### Community 12 - "Anar Telegram Mini App"
Cohesion: 0.25
Nodes (7): Anar Telegram Mini App, PostgreSQL backup и restore, Локальный запуск, Подготовка, Проверки, Структура, Требования

### Community 13 - "Архитектура проекта"
Cohesion: 0.33
Nodes (5): Архитектура проекта, Изменение схемы, Компоненты, Локальный запуск и данные, Потоки данных

### Community 15 - "admin-console.js"
Cohesion: 0.25
Nodes (35): action(), api(), checkField(), dateTimeInput(), dateTimeToISO(), displayDate(), displayDateTime(), ensureServices() (+27 more)

### Community 16 - "finish_job"
Cohesion: 0.11
Nodes (6): _AsyncTransaction, _FakeWorkerSession, MiniAppPaymentIdempotencyTestCase, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.08
Nodes (51): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+43 more)

### Community 20 - "cabinet.py"
Cohesion: 0.16
Nodes (27): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+19 more)

### Community 21 - "bot.py"
Cohesion: 0.22
Nodes (4): main(), _open_app_keyboard(), run_bot(), main()

### Community 23 - "Техническое задание — Telegram Mini App Anar Suleymanov"
Cohesion: 0.06
Nodes (30): 10. Административная панель, 11. Кастомный воркер фоновых задач, 12. Финансовые показатели и аналитика, 13. Минимальная модель данных, 14. Безопасность и обработка данных, 15. Приёмочные сценарии, 16. Что передать по завершении разработки, 1. Цель проекта (+22 more)

### Community 24 - "test_miniapp_core.py"
Cohesion: 0.14
Nodes (4): main(), CoreSettings, main(), MiniAppRenewalFilterTestCase

### Community 25 - "worker.py"
Cohesion: 0.25
Nodes (14): BackgroundJob, Consultation, NotificationDelivery, TaskInstance, claim_job(), execute_job(), expire_due_programs(), finish_job() (+6 more)

### Community 26 - "payments.py"
Cohesion: 0.20
Nodes (22): AccessGrant, BookingReservation, Order, PaymentAttempt, Refund, _amount_cents(), _attempt_payload(), create_payment() (+14 more)

### Community 48 - "booking.py"
Cohesion: 0.09
Nodes (34): availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order(), list_documents(), list_services() (+26 more)

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.13
Nodes (27): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+19 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 145 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **6 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CoreSettings` connect `test_miniapp_core.py` to `_dsn`, `YooKassaClient`, `bot.py`, `worker.py`, `payments.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Are the 6 inferred relationships involving `AdminUser` (e.g. with `admin_me()` and `current_admin()`) actually correct?**
  _`AdminUser` has 6 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `_dsn` be split into smaller, more focused modules?**
  _Cohesion score 0.055533199195171024 - nodes in this community are weakly interconnected._
- **Why does `User` connect `cabinet.py` to `admin.py`, `worker.py`, `payments.py`, `booking.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `User` (e.g. with `current_client()` and `logout()`) actually correct?**
  _`User` has 16 INFERRED edges - model-reasoned connections that need verification._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._