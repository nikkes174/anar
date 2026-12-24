# Graph Report - anar  (2026-12-24)

## Corpus Check
- 61 files · ~68,436 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 901 nodes · 2904 edges · 46 communities (30 shown, 16 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 63 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `d04e38c5`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- initDnaBackground
- PostgreSQLAdminNotificationIntegrationTestCase
- app.js
- AGENTS.md — правила работы Codex в проекте anar
- admin.js
- admin.py
- План самостоятельного Telegram Mini App
- create_app
- migration_files
- dna-loader.js
- login.js
- Anar Telegram Mini App
- Архитектура проекта
- anar
- admin-console.js
- cabinet.py
- Product
- miniapp/migrations/001_initial.sql
- booking.py
- browser_smoke.cjs
- models.py
- Техническое задание — Telegram Mini App Anar Suleymanov
- admin-schedule.js
- AssetBundle
- worker.py
- AdminServiceEditorIntegrationTest
- browser_playwright.py
- telegram-admin.md
- generate_slot_candidates
- test_telegram_shell.py
- telegram-shell.js
- create_session_factory
- .load
- PostgreSQLDefectIntegrationTestCase
- admin-controls.js
- MiniAppAccessGateTestCase
- mobile-shell.md
- MiniAppHealthTestCase
- MiniAppSchemaInvariantTestCase
- payments.py
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 66 edges
2. `_owner()` - 53 edges
3. `CoreSettings` - 38 edges
4. `_dsn()` - 38 edges
5. `User` - 37 edges
6. `Base` - 35 edges
7. `_audit()` - 34 edges
8. `create_app()` - 30 edges
9. `_utcnow()` - 29 edges
10. `enqueue_job()` - 26 edges

## Surprising Connections (you probably didn't know these)
- `AdminServiceEditorIntegrationTest` --uses--> `ServicePayload`  [INFERRED]
  tests/test_admin_service_editor.py → miniapp/admin.py
- `PostgreSQLIntegrationTestCase` --uses--> `ConsultationChangePayload`  [INFERRED]
  tests/test_postgres_integration.py → miniapp/cabinet.py
- `PostgreSQLAdminNotificationIntegrationTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_postgres_admin_notifications.py → miniapp/config.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `AdminUser`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/models.py
- `fail_admin_job()` --calls--> `enqueue_job()`  [EXTRACTED]
  tests/test_postgres_admin_notifications.py → miniapp/jobs.py

## Import Cycles
- None detected.

## Communities (46 total, 16 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "PostgreSQLAdminNotificationIntegrationTestCase"
Cohesion: 0.25
Nodes (3): PostgreSQLAdminNotificationIntegrationTestCase, fail_admin_job(), RetryableTelegramError

### Community 2 - "app.js"
Cohesion: 0.21
Nodes (39): button(), checkPayment(), createCheckoutForm(), dateValue(), formatDate(), formatDateTime(), formatMoney(), header() (+31 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.19
Nodes (25): addDays(), api(), dateLabel(), dateParts(), initialize(), loadAppointments(), loadDashboard(), loadSchedule() (+17 more)

### Community 6 - "admin.py"
Cohesion: 0.10
Nodes (83): admin_documents(), admin_materials(), admin_programs(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log() (+75 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 8 - "create_app"
Cohesion: 0.10
Nodes (4): create_app(), MiniAppTelegramVerificationTestCase, signed_init_data(), login()

### Community 9 - "migration_files"
Cohesion: 0.16
Nodes (4): apply_migrations(), main(), migration_files(), MiniAppMigrationHelperTestCase

### Community 10 - "dna-loader.js"
Cohesion: 0.31
Nodes (6): begin(), create(), DnaLoader, end(), restoreButton(), setButton()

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
Cohesion: 0.23
Nodes (38): action(), api(), checkField(), dateTimeInput(), dateTimeToISO(), displayDate(), displayDateTime(), ensureServices() (+30 more)

### Community 16 - "cabinet.py"
Cohesion: 0.20
Nodes (26): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+18 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.08
Nodes (51): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+43 more)

### Community 19 - "booking.py"
Cohesion: 0.13
Nodes (18): availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order(), list_documents(), list_services() (+10 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 22 - "models.py"
Cohesion: 0.15
Nodes (22): AccessGrant, AdminSession, AppSetting, AuditLog, BackgroundJob, Base, BookingReservation, CheckIn (+14 more)

### Community 23 - "Техническое задание — Telegram Mini App Anar Suleymanov"
Cohesion: 0.06
Nodes (30): 10. Административная панель, 11. Кастомный воркер фоновых задач, 12. Финансовые показатели и аналитика, 13. Минимальная модель данных, 14. Безопасность и обработка данных, 15. Приёмочные сценарии, 16. Что передать по завершении разработки, 1. Цель проекта (+22 more)

### Community 24 - "admin-schedule.js"
Cohesion: 0.38
Nodes (8): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes()

### Community 26 - "worker.py"
Cohesion: 0.06
Nodes (26): main(), run(), main(), main(), _open_app_keyboard(), run_bot(), NotificationDelivery, generate_password_hash() (+18 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.19
Nodes (16): auth_failure(), browser_without_telegram(), client_calendar(), console_forms(), db_rows(), geometry(), guard_environment(), interact() (+8 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "create_session_factory"
Cohesion: 0.23
Nodes (3): create_engine(), create_session_factory(), PostgreSQLIntegrationTestCase

### Community 36 - ".load"
Cohesion: 0.27
Nodes (3): _dotenv_values(), _integer(), MiniAppConfigurationTestCase

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 48 - "payments.py"
Cohesion: 0.08
Nodes (27): CoreSettings, enqueue_job(), Consultation, PaymentAttempt, Refund, _amount_cents(), _attempt_payload(), create_payment() (+19 more)

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.14
Nodes (24): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+16 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 200 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **16 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CoreSettings` connect `payments.py` to `PostgreSQLAdminNotificationIntegrationTestCase`, `create_app`, `migration_files`, `test_miniapp_core.py`, `models.py`, `worker.py`, `create_session_factory`, `.load`, `PostgreSQLDefectIntegrationTestCase`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Are the 9 inferred relationships involving `CoreSettings` (e.g. with `main()` and `main()`) actually correct?**
  _`CoreSettings` has 9 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `create_app` to `test_miniapp_core.py`, `AssetBundle`, `worker.py`, `create_session_factory`, `.load`, `MiniAppHealthTestCase`, `payments.py`?**
  _High betweenness centrality (0.026) - this node is a cross-community bridge._
- **Should `admin.py` be split into smaller, more focused modules?**
  _Cohesion score 0.1013745704467354 - nodes in this community are weakly interconnected._
- **Why does `User` connect `cabinet.py` to `admin.py`, `booking.py`, `models.py`, `worker.py`, `payments.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._