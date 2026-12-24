# Graph Report - anar  (2026-12-24)

## Corpus Check
- 41 files · ~55,375 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 752 nodes · 2563 edges · 31 communities (22 shown, 9 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 95 edges (avg confidence: 0.92)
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
- test_miniapp_core.py
- login.js
- Anar Telegram Mini App
- Архитектура проекта
- anar
- admin-console.js
- _FakeWorkerSession
- Product
- miniapp/migrations/001_initial.sql
- apply_migrations
- .load
- finish_job
- RetryableTelegramError
- Техническое задание — Telegram Mini App Anar Suleymanov
- test_miniapp_core.py
- worker.py
- payments.py
- cabinet.py
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 65 edges
2. `_owner()` - 53 edges
3. `CoreSettings` - 44 edges
4. `Base` - 35 edges
5. `User` - 35 edges
6. `_audit()` - 34 edges
7. `_dsn()` - 33 edges
8. `_utcnow()` - 29 edges
9. `enqueue_job()` - 26 edges
10. `create_payment()` - 24 edges

## Surprising Connections (you probably didn't know these)
- `PostgreSQLAdminNotificationIntegrationTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_postgres_admin_notifications.py → miniapp/config.py
- `MiniAppPaymentIdempotencyTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_miniapp_core.py → miniapp/config.py
- `MiniAppConfigurationTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_miniapp_core.py → miniapp/config.py
- `MiniAppHealthTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_miniapp_core.py → miniapp/config.py
- `YooKassaClientTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_miniapp_core.py → miniapp/config.py

## Import Cycles
- None detected.

## Communities (31 total, 9 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "_dsn"
Cohesion: 0.16
Nodes (5): create_engine(), create_session_factory(), _dsn(), PostgreSQLAdminNotificationIntegrationTestCase, PostgreSQLIntegrationTestCase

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

### Community 10 - "test_miniapp_core.py"
Cohesion: 0.15
Nodes (5): ConsentSelection, CreateOrderPayload, _order_fingerprint(), MiniAppOrderFingerprintTestCase, MiniAppSchemaInvariantTestCase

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

### Community 16 - "_FakeWorkerSession"
Cohesion: 0.13
Nodes (5): _AsyncTransaction, _FakeWorkerSession, MiniAppPaymentIdempotencyTestCase, MiniAppWorkerClaimTestCase, factory()

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.08
Nodes (51): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+43 more)

### Community 20 - ".load"
Cohesion: 0.27
Nodes (3): _dotenv_values(), _integer(), MiniAppConfigurationTestCase

### Community 23 - "Техническое задание — Telegram Mini App Anar Suleymanov"
Cohesion: 0.06
Nodes (30): 10. Административная панель, 11. Кастомный воркер фоновых задач, 12. Финансовые показатели и аналитика, 13. Минимальная модель данных, 14. Безопасность и обработка данных, 15. Приёмочные сценарии, 16. Что передать по завершении разработки, 1. Цель проекта (+22 more)

### Community 24 - "test_miniapp_core.py"
Cohesion: 0.20
Nodes (6): main(), CoreSettings, apply_migrations(), main(), generate_password_hash(), MiniAppRenewalFilterTestCase

### Community 25 - "worker.py"
Cohesion: 0.14
Nodes (14): main(), _open_app_keyboard(), run_bot(), NotificationDelivery, claim_job(), execute_job(), expire_due_programs(), main() (+6 more)

### Community 26 - "payments.py"
Cohesion: 0.09
Nodes (25): enqueue_job(), Consultation, PaymentAttempt, Refund, _amount_cents(), _attempt_payload(), create_payment(), _format_amount() (+17 more)

### Community 48 - "cabinet.py"
Cohesion: 0.07
Nodes (61): require_cabinet(), availability(), _available_slots_query(), create_order(), get_order(), list_documents(), list_services(), list_slots() (+53 more)

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.12
Nodes (27): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+19 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 147 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **9 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CoreSettings` connect `test_miniapp_core.py` to `_dsn`, `create_app`, `PostgreSQLDefectIntegrationTestCase`, `test_miniapp_core.py`, `_FakeWorkerSession`, `.load`, `worker.py`, `payments.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.044) - this node is a cross-community bridge._
- **Are the 6 inferred relationships involving `AdminUser` (e.g. with `admin_me()` and `current_admin()`) actually correct?**
  _`AdminUser` has 6 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._
- **Why does `User` connect `cabinet.py` to `admin.py`, `worker.py`, `payments.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Are the 21 inferred relationships involving `CoreSettings` (e.g. with `create_app()` and `admin_csrf()`) actually correct?**
  _`CoreSettings` has 21 INFERRED edges - model-reasoned connections that need verification._
- **Should `admin.py` be split into smaller, more focused modules?**
  _Cohesion score 0.1077606358111267 - nodes in this community are weakly interconnected._