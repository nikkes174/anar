# Graph Report - anar  (2026-12-25)

## Corpus Check
- 74 files · ~76,821 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 1043 nodes · 3621 edges · 47 communities (33 shown, 14 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 328 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `cc10002a`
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
- test_miniapp_core.py
- Telegram Mini App Anar Suleymanov
- admin-schedule.js
- habit-components.js
- browser_intake.py
- main.py
- browser_playwright.py
- telegram-admin.md
- generate_slot_candidates
- test_telegram_shell.py
- telegram-shell.js
- ServiceRequestIntegrationTest
- api.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- HabitPostgresTestCase
- _FakeWorkerSession
- _dsn
- test_service_requests.py
- .test_checks_database_then_migrates_and_stops_components
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 75 edges
2. `User` - 70 edges
3. `_owner()` - 50 edges
4. `CoreSettings` - 41 edges
5. `create_app()` - 39 edges
6. `Base` - 38 edges
7. `Order` - 37 edges
8. `_dsn()` - 37 edges
9. `ServiceRequestIntegrationTest` - 35 edges
10. `_audit()` - 32 edges

## Surprising Connections (you probably didn't know these)
- `ServiceRequestIntegrationTest` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `StartProgramPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `ScheduleOrderPayload`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `ConsultationStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `MoveConsultationPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py

## Import Cycles
- None detected.

## Communities (47 total, 14 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.10
Nodes (42): archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled(), load_data() (+34 more)

### Community 2 - "app.js"
Cohesion: 0.19
Nodes (42): bindIntakeField(), bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone(), formatDate(), formatDateTime() (+34 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.20
Nodes (29): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), initialize(), loadAppointments(), loadDashboard() (+21 more)

### Community 6 - "admin.py"
Cohesion: 0.07
Nodes (117): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), admin_documents(), admin_materials(), admin_programs(), admin_services(), admin_settings() (+109 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "create_app"
Cohesion: 0.08
Nodes (5): create_app(), _dotenv_values(), MiniAppConfigurationTestCase, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase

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
Cohesion: 0.21
Nodes (40): action(), api(), checkField(), dateTimeInput(), dateTimeToISO(), displayDate(), displayDateTime(), ensureServices() (+32 more)

### Community 16 - "cabinet.py"
Cohesion: 0.13
Nodes (34): require_cabinet(), availability(), _available_slots_query(), get_order(), list_documents(), list_slots(), _local_bounds(), _slot_payload() (+26 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.07
Nodes (56): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+48 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_miniapp_core.py"
Cohesion: 0.15
Nodes (3): _integer(), MiniAppSchemaInvariantTestCase, MiniAppRenewalFilterTestCase

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 24 - "admin-schedule.js"
Cohesion: 0.38
Nodes (8): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes()

### Community 25 - "habit-components.js"
Cohesion: 0.24
Nodes (17): activityCalendar(), draw(), move(), addDays(), button(), dateField(), update(), dateLabel() (+9 more)

### Community 26 - "browser_intake.py"
Cohesion: 0.21
Nodes (8): main(), check_password_hash(), generate_password_hash(), database_url(), exercise(), main(), seed(), verify_row()

### Community 27 - "main.py"
Cohesion: 0.13
Nodes (9): main(), run(), main(), _open_app_keyboard(), run_bot(), CoreSettings, main(), run_worker() (+1 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.13
Nodes (24): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+16 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "ServiceRequestIntegrationTest"
Cohesion: 0.11
Nodes (8): ConsentSelection, CreateOrderPayload, _order_fingerprint(), AdminServiceEditorIntegrationTest, ConsultationIntakeTest, MiniAppOrderFingerprintTestCase, ServiceRequestIntegrationTest, fail()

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
Cohesion: 0.10
Nodes (15): NotificationDelivery, claim_job(), execute_job(), expire_due_programs(), finish_job(), _notification_text(), _reservation_expire(), _send_admin_alert() (+7 more)

### Community 45 - "_dsn"
Cohesion: 0.10
Nodes (10): apply_migrations(), _dsn(), main(), migration_files(), MiniAppMigrationHelperTestCase, MiniAppTelegramVerificationTestCase, signed_init_data(), PostgreSQLIntegrationTestCase (+2 more)

### Community 46 - "test_service_requests.py"
Cohesion: 0.17
Nodes (6): list_services(), create_engine(), create_session_factory(), get_session(), Service, ServiceVersion

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.09
Nodes (35): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+27 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 200 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **14 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `cabinet.py` to `habits_api.py`, `admin.py`, `ServiceRequestIntegrationTest`, `_FakeWorkerSession`, `test_service_requests.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.035) - this node is a cross-community bridge._
- **Are the 60 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 60 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.0996488147497805 - nodes in this community are weakly interconnected._
- **Why does `CoreSettings` connect `main.py` to `create_app`, `_dsn`, `test_miniapp_core.py`, `browser_intake.py`, `api.py`, `HabitPostgresTestCase`, `_FakeWorkerSession`, `_dsn`, `test_service_requests.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 37 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 37 INFERRED edges - model-reasoned connections that need verification._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._