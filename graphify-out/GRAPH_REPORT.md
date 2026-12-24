# Graph Report - anar  (2026-12-24)

## Corpus Check
- 44 files · ~56,267 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 776 nodes · 2618 edges · 32 communities (24 shown, 8 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 64 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- initDnaBackground
- _dsn
- app.js
- AGENTS.md — правила работы Codex в проекте anar
- admin.js
- admin.py
- План самостоятельного Telegram Mini App
- create_app
- PostgreSQLDefectIntegrationTestCase
- MiniAppSchemaInvariantTestCase
- login.js
- Anar Telegram Mini App
- Архитектура проекта
- anar
- admin-console.js
- cabinet.py
- Product
- miniapp/migrations/001_initial.sql
- test_miniapp_core.py
- .load
- RetryableTelegramError
- .test_checks_database_then_migrates_and_stops_components
- Техническое задание — Telegram Mini App Anar Suleymanov
- worker.py
- worker.py
- payments.py
- bot.py
- test_local_launcher.py
- models.py
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 64 edges
2. `_owner()` - 53 edges
3. `CoreSettings` - 36 edges
4. `User` - 35 edges
5. `Base` - 35 edges
6. `_dsn()` - 35 edges
7. `_audit()` - 34 edges
8. `_utcnow()` - 29 edges
9. `enqueue_job()` - 26 edges
10. `create_payment()` - 24 edges

## Surprising Connections (you probably didn't know these)
- `PostgreSQLAdminNotificationIntegrationTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_postgres_admin_notifications.py → miniapp/config.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `AdminUser`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/models.py
- `run()` --calls--> `create_app()`  [EXTRACTED]
  main.py → miniapp/api.py
- `fail_admin_job()` --calls--> `enqueue_job()`  [EXTRACTED]
  tests/test_postgres_admin_notifications.py → miniapp/jobs.py
- `run()` --calls--> `run_bot()`  [EXTRACTED]
  main.py → miniapp/bot.py

## Import Cycles
- None detected.

## Communities (32 total, 8 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "_dsn"
Cohesion: 0.17
Nodes (4): create_engine(), create_session_factory(), PostgreSQLAdminNotificationIntegrationTestCase, PostgreSQLIntegrationTestCase

### Community 2 - "app.js"
Cohesion: 0.21
Nodes (39): button(), checkPayment(), createCheckoutForm(), dateValue(), formatDate(), formatDateTime(), formatMoney(), header() (+31 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.16
Nodes (33): addDays(), api(), clearSlotError(), dateLabel(), dateParts(), initialize(), loadAppointments(), loadDashboard() (+25 more)

### Community 6 - "admin.py"
Cohesion: 0.11
Nodes (80): admin_documents(), admin_materials(), admin_programs(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log() (+72 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "PostgreSQLDefectIntegrationTestCase"
Cohesion: 0.17
Nodes (4): _dsn(), migration_files(), MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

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

### Community 16 - "cabinet.py"
Cohesion: 0.14
Nodes (28): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+20 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.08
Nodes (51): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+43 more)

### Community 19 - "test_miniapp_core.py"
Cohesion: 0.15
Nodes (7): main(), run(), main(), CoreSettings, apply_migrations(), main(), MiniAppRenewalFilterTestCase

### Community 20 - ".load"
Cohesion: 0.27
Nodes (3): _dotenv_values(), _integer(), MiniAppConfigurationTestCase

### Community 23 - "Техническое задание — Telegram Mini App Anar Suleymanov"
Cohesion: 0.06
Nodes (30): 10. Административная панель, 11. Кастомный воркер фоновых задач, 12. Финансовые показатели и аналитика, 13. Минимальная модель данных, 14. Безопасность и обработка данных, 15. Приёмочные сценарии, 16. Что передать по завершении разработки, 1. Цель проекта (+22 more)

### Community 24 - "worker.py"
Cohesion: 0.23
Nodes (12): NotificationDelivery, claim_job(), execute_job(), expire_due_programs(), finish_job(), main(), _notification_text(), _reservation_expire() (+4 more)

### Community 25 - "worker.py"
Cohesion: 0.11
Nodes (6): _AsyncTransaction, _FakeWorkerSession, MiniAppPaymentIdempotencyTestCase, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 26 - "payments.py"
Cohesion: 0.11
Nodes (23): enqueue_job(), PaymentAttempt, _amount_cents(), _attempt_payload(), create_payment(), _format_amount(), _grant_paid_order(), _parse_provider_date() (+15 more)

### Community 27 - "bot.py"
Cohesion: 0.24
Nodes (3): main(), _open_app_keyboard(), run_bot()

### Community 48 - "models.py"
Cohesion: 0.08
Nodes (43): availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order(), list_documents(), list_services() (+35 more)

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.11
Nodes (26): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+18 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 151 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **8 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CoreSettings` connect `test_miniapp_core.py` to `_dsn`, `create_app`, `PostgreSQLDefectIntegrationTestCase`, `.load`, `worker.py`, `payments.py`, `bot.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.033) - this node is a cross-community bridge._
- **Are the 9 inferred relationships involving `CoreSettings` (e.g. with `main()` and `main()`) actually correct?**
  _`CoreSettings` has 9 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._
- **Why does `User` connect `cabinet.py` to `admin.py`, `worker.py`, `payments.py`, `models.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.026) - this node is a cross-community bridge._
- **Are the 6 inferred relationships involving `User` (e.g. with `availability()` and `create_order()`) actually correct?**
  _`User` has 6 INFERRED edges - model-reasoned connections that need verification._
- **Should `admin.py` be split into smaller, more focused modules?**
  _Cohesion score 0.1077606358111267 - nodes in this community are weakly interconnected._