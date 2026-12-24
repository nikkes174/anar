# Graph Report - anar  (2026-12-24)

## Corpus Check
- 53 files · ~60,348 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 835 nodes · 2721 edges · 39 communities (24 shown, 15 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 47 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- initDnaBackground
- PostgreSQLAdminNotificationIntegrationTestCase
- app.js
- AGENTS.md — правила работы Codex в проекте anar
- admin.js
- admin.py
- План самостоятельного Telegram Mini App
- create_app
- CoreSettings
- PostgreSQLIntegrationTestCase
- login.js
- Anar Telegram Mini App
- Архитектура проекта
- anar
- admin-console.js
- PostgreSQLDefectIntegrationTestCase
- Product
- miniapp/migrations/001_initial.sql
- test_miniapp_core.py
- browser_smoke.cjs
- create_session_factory
- .test_checks_database_then_migrates_and_stops_components
- Техническое задание — Telegram Mini App Anar Suleymanov
- worker.py
- worker.py
- payments.py
- bot.py
- test_miniapp_core.py
- telegram-admin.md
- generate_slot_candidates
- test_local_launcher.py
- telegram-shell.js
- .load
- models.py
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 64 edges
2. `_owner()` - 53 edges
3. `_dsn()` - 38 edges
4. `CoreSettings` - 37 edges
5. `Base` - 35 edges
6. `User` - 35 edges
7. `_audit()` - 34 edges
8. `create_app()` - 30 edges
9. `_utcnow()` - 29 edges
10. `enqueue_job()` - 26 edges

## Surprising Connections (you probably didn't know these)
- `PostgreSQLAdminNotificationIntegrationTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_postgres_admin_notifications.py → miniapp/config.py
- `PostgreSQLIntegrationTestCase` --uses--> `ConsultationChangePayload`  [INFERRED]
  tests/test_postgres_integration.py → miniapp/cabinet.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `AdminUser`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/models.py
- `AssetCacheTest` --uses--> `AssetBundle`  [INFERRED]
  tests/test_schedule_assets.py → miniapp/assets.py
- `MiniAppOrderFingerprintTestCase` --uses--> `ConsentSelection`  [INFERRED]
  tests/test_miniapp_core.py → miniapp/booking.py

## Import Cycles
- None detected.

## Communities (39 total, 15 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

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
Nodes (81): admin_documents(), admin_materials(), admin_programs(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log() (+73 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "CoreSettings"
Cohesion: 0.21
Nodes (6): main(), CoreSettings, apply_migrations(), main(), migration_files(), MiniAppRenewalFilterTestCase

### Community 10 - "PostgreSQLIntegrationTestCase"
Cohesion: 0.16
Nodes (4): MiniAppTelegramVerificationTestCase, signed_init_data(), PostgreSQLIntegrationTestCase, login()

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
Nodes (36): action(), api(), checkField(), dateTimeInput(), dateTimeToISO(), displayDate(), displayDateTime(), ensureServices() (+28 more)

### Community 16 - "PostgreSQLDefectIntegrationTestCase"
Cohesion: 0.25
Nodes (3): _dsn(), MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.08
Nodes (51): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+43 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 23 - "Техническое задание — Telegram Mini App Anar Suleymanov"
Cohesion: 0.06
Nodes (30): 10. Административная панель, 11. Кастомный воркер фоновых задач, 12. Финансовые показатели и аналитика, 13. Минимальная модель данных, 14. Безопасность и обработка данных, 15. Приёмочные сценарии, 16. Что передать по завершении разработки, 1. Цель проекта (+22 more)

### Community 24 - "worker.py"
Cohesion: 0.25
Nodes (12): NotificationDelivery, claim_job(), execute_job(), expire_due_programs(), finish_job(), main(), _notification_text(), _reservation_expire() (+4 more)

### Community 25 - "worker.py"
Cohesion: 0.13
Nodes (5): _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 26 - "payments.py"
Cohesion: 0.10
Nodes (19): _amount_cents(), _attempt_payload(), create_payment(), _parse_provider_date(), _payment_state(), payment_status(), _queue_reconciliation(), _queue_refund_reconciliation() (+11 more)

### Community 27 - "bot.py"
Cohesion: 0.22
Nodes (6): main(), run(), main(), _open_app_keyboard(), run_bot(), _dotenv_values()

### Community 28 - "test_miniapp_core.py"
Cohesion: 0.25
Nodes (5): ConsentSelection, CreateOrderPayload, _order_fingerprint(), MiniAppOrderFingerprintTestCase, MiniAppSchemaInvariantTestCase

### Community 48 - "models.py"
Cohesion: 0.06
Nodes (68): require_cabinet(), availability(), _available_slots_query(), create_order(), get_order(), list_documents(), list_services(), list_slots() (+60 more)

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.11
Nodes (27): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+19 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 181 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **15 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CoreSettings` connect `CoreSettings` to `PostgreSQLAdminNotificationIntegrationTestCase`, `create_app`, `PostgreSQLDefectIntegrationTestCase`, `test_miniapp_core.py`, `create_session_factory`, `worker.py`, `payments.py`, `bot.py`, `test_miniapp_core.py`, `.load`, `models.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 9 inferred relationships involving `CoreSettings` (e.g. with `main()` and `main()`) actually correct?**
  _`CoreSettings` has 9 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `create_app` to `CoreSettings`, `PostgreSQLIntegrationTestCase`, `test_miniapp_core.py`, `create_session_factory`, `bot.py`, `test_miniapp_core.py`, `.load`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Should `admin.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10661175932280943 - nodes in this community are weakly interconnected._
- **Why does `User` connect `models.py` to `admin.py`, `worker.py`, `payments.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._