# Graph Report - anar  (2026-12-25)

## Corpus Check
- 71 files · ~73,854 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 1006 nodes · 3314 edges · 52 communities (35 shown, 17 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 80 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `5c5a11c3`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- initDnaBackground
- habits_api.py
- app.js
- AGENTS.md — правила работы Codex в проекте anar
- admin.js
- admin.py
- План самостоятельного Telegram Mini App
- booking.py
- create_app
- dna-loader.js
- login.js
- Anar Telegram Mini App
- Архитектура проекта
- anar
- admin-console.js
- cabinet.py
- Product
- miniapp/migrations/001_initial.sql
- _dsn
- browser_smoke.cjs
- models.py
- uuid
- Telegram Mini App Anar Suleymanov
- admin-schedule.js
- habit-components.js
- worker.py
- main.py
- browser_playwright.py
- telegram-admin.md
- generate_slot_candidates
- test_telegram_shell.py
- telegram-shell.js
- ServiceRequestIntegrationTest
- test_miniapp_core.py
- db.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- MiniAppSchemaInvariantTestCase
- HabitPostgresTestCase
- _FakeWorkerSession
- .load
- test_postgres_integration.py
- .test_checks_database_then_migrates_and_stops_components
- AdminServiceEditorIntegrationTest
- CreateOrderPayload
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 73 edges
2. `_owner()` - 49 edges
3. `User` - 48 edges
4. `CoreSettings` - 41 edges
5. `Base` - 38 edges
6. `create_app()` - 34 edges
7. `_dsn()` - 34 edges
8. `_audit()` - 32 edges
9. `_utcnow()` - 29 edges
10. `require_cabinet()` - 27 edges

## Surprising Connections (you probably didn't know these)
- `PostgreSQLIntegrationTestCase` --uses--> `ConsultationChangePayload`  [INFERRED]
  tests/test_postgres_integration.py → miniapp/cabinet.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `ScheduleOrderPayload`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/admin.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/config.py
- `ServiceRequestIntegrationTest` --uses--> `ConsultationStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `MoveConsultationPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py

## Import Cycles
- None detected.

## Communities (52 total, 17 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.10
Nodes (42): archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled(), load_data() (+34 more)

### Community 2 - "app.js"
Cohesion: 0.20
Nodes (41): bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone(), formatDate(), formatDateTime(), formatMoney() (+33 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.20
Nodes (29): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), initialize(), loadAppointments(), loadDashboard() (+21 more)

### Community 6 - "admin.py"
Cohesion: 0.09
Nodes (85): admin_documents(), admin_materials(), admin_programs(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log() (+77 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 8 - "booking.py"
Cohesion: 0.16
Nodes (16): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), availability(), _available_slots_query(), create_order(), get_order(), list_documents() (+8 more)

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
Cohesion: 0.40
Nodes (4): Архитектура проекта, Запись и доступ, Компоненты, Миграции и запуск

### Community 15 - "admin-console.js"
Cohesion: 0.23
Nodes (37): action(), api(), checkField(), dateTimeInput(), dateTimeToISO(), displayDate(), displayDateTime(), ensureServices() (+29 more)

### Community 16 - "cabinet.py"
Cohesion: 0.15
Nodes (29): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+21 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.07
Nodes (56): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+48 more)

### Community 19 - "_dsn"
Cohesion: 0.16
Nodes (5): apply_migrations(), _dsn(), migration_files(), MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "models.py"
Cohesion: 0.13
Nodes (23): AccessGrant, AdminSession, AppSetting, AuditLog, AvailabilitySlot, BackgroundJob, Base, BookingReservation (+15 more)

### Community 22 - "uuid"
Cohesion: 0.29
Nodes (3): TelegramIdentity, verify_telegram_init_data(), MiniAppTelegramVerificationTestCase

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 24 - "admin-schedule.js"
Cohesion: 0.38
Nodes (8): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes()

### Community 25 - "habit-components.js"
Cohesion: 0.24
Nodes (17): activityCalendar(), draw(), move(), addDays(), button(), dateField(), update(), dateLabel() (+9 more)

### Community 26 - "worker.py"
Cohesion: 0.21
Nodes (13): NotificationDelivery, claim_job(), execute_job(), expire_due_programs(), finish_job(), main(), _notification_text(), _reservation_expire() (+5 more)

### Community 27 - "main.py"
Cohesion: 0.14
Nodes (6): main(), run(), main(), _open_app_keyboard(), run_bot(), WorkerReconnectTestCase

### Community 28 - "browser_playwright.py"
Cohesion: 0.09
Nodes (36): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+28 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 36 - "test_miniapp_core.py"
Cohesion: 0.10
Nodes (8): AssetBundle, main(), CoreSettings, main(), check_password_hash(), generate_password_hash(), MiniAppRetiredPaymentRoutesTestCase, AssetCacheTest

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "admin-habits.js"
Cohesion: 0.23
Nodes (17): archive(), attachClient(), choose(), clientState(), edit(), fillSummary(), history(), init() (+9 more)

### Community 41 - "habits.js"
Cohesion: 0.38
Nodes (13): archive(), card(), edit(), empty(), habitHistory(), load(), loader(), loadStats() (+5 more)

### Community 44 - "_FakeWorkerSession"
Cohesion: 0.13
Nodes (5): _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 45 - ".load"
Cohesion: 0.15
Nodes (6): _dotenv_values(), _integer(), MiniAppConfigurationTestCase, signed_init_data(), PostgreSQLIntegrationTestCase, login()

### Community 49 - "CreateOrderPayload"
Cohesion: 0.62
Nodes (4): ConsentSelection, CreateOrderPayload, _order_fingerprint(), MiniAppOrderFingerprintTestCase

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.19
Nodes (19): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+11 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 194 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **17 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CoreSettings` connect `test_miniapp_core.py` to `create_app`, `_dsn`, `models.py`, `worker.py`, `main.py`, `db.py`, `HabitPostgresTestCase`, `.load`, `test_postgres_integration.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `CoreSettings` (e.g. with `run()` and `create_app()`) actually correct?**
  _`CoreSettings` has 17 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.0996488147497805 - nodes in this community are weakly interconnected._
- **Why does `AdminUser` connect `admin.py` to `habits_api.py`, `_dsn`, `models.py`, `worker.py`, `test_postgres_integration.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._
- **Why does `User` connect `cabinet.py` to `habits_api.py`, `admin.py`, `booking.py`, `models.py`, `worker.py`, `test_postgres_integration.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.026) - this node is a cross-community bridge._