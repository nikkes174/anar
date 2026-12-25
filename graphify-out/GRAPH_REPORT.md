# Graph Report - anar  (2026-12-25)

## Corpus Check
- 87 files · ~90,141 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: (none) 3, .lock 1)

## Summary
- 1222 nodes · 4558 edges · 57 communities (38 shown, 19 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 385 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `73605779`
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
- User
- dna-loader.js
- login.js
- Anar Telegram Mini App
- Архитектура проекта
- anar
- admin-console.js
- habit_browser_playwright.py
- Product
- miniapp/migrations/001_initial.sql
- _dsn
- browser_smoke.cjs
- test_service_requests.py
- test_program_lifecycle.py
- Telegram Mini App Anar Suleymanov
- admin-schedule.js
- habit-components.js
- booking_followup.py
- main.py
- browser_playwright.py
- telegram-admin.md
- signed_init_data
- CreateOrderPayload
- telegram-shell.js
- main
- api.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- browser_intake.py
- HabitPostgresTestCase
- worker.py
- booking.py
- .load
- .test_checks_database_then_migrates_and_stops_components
- MiniAppSchemaInvariantTestCase
- ServiceRequestIntegrationTest
- backup-postgres.sh
- BookingFollowupTests
- auth.py
- generate_slot_candidates
- AdminServiceEditorIntegrationTest
- TelegramShellTest
- MiniAppRenewalFilterTestCase

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 85 edges
2. `User` - 79 edges
3. `ProgramLifecycleIntegrationTests` - 52 edges
4. `Order` - 49 edges
5. `_owner()` - 45 edges
6. `Program` - 43 edges
7. `_dsn()` - 43 edges
8. `Base` - 41 edges
9. `execute_job()` - 39 edges
10. `create_app()` - 39 edges

## Surprising Connections (you probably didn't know these)
- `PostgreSQLDefectIntegrationTestCase` --uses--> `ScheduleOrderPayload`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/admin.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `AdminUser`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/models.py
- `run()` --uses--> `CoreSettings`  [INFERRED]
  main.py → miniapp/config.py
- `AssetCacheTest` --uses--> `CoreSettings`  [INFERRED]
  tests/test_schedule_assets.py → miniapp/config.py
- `ProgramLifecycleIntegrationTests` --uses--> `BackgroundJob`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/models.py

## Import Cycles
- None detected.

## Communities (57 total, 19 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.10
Nodes (43): require_accompaniment(), archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled() (+35 more)

### Community 2 - "app.js"
Cohesion: 0.16
Nodes (48): accompanimentCard(), bindIntakeField(), bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone(), formatDate() (+40 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.19
Nodes (30): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), ensureTelegramAdminSession(), initialize(), loadAppointments() (+22 more)

### Community 6 - "admin.py"
Cohesion: 0.08
Nodes (105): ensure_pending_program(), admin_documents(), admin_materials(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log() (+97 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "User"
Cohesion: 0.17
Nodes (28): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+20 more)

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
Cohesion: 0.19
Nodes (48): action(), api(), checkField(), dateTimeInput(), dateTimeToISO(), displayDate(), displayDateTime(), ensureServices() (+40 more)

### Community 16 - "habit_browser_playwright.py"
Cohesion: 0.27
Nodes (12): capture(), check_date_recovery(), check_history_loader(), geometry(), main(), make_context(), run_flow(), telegram_script() (+4 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.07
Nodes (60): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+52 more)

### Community 19 - "_dsn"
Cohesion: 0.15
Nodes (6): apply_migrations(), _dsn(), main(), migration_files(), MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_service_requests.py"
Cohesion: 0.14
Nodes (4): main(), CoreSettings, check_password_hash(), generate_password_hash()

### Community 22 - "test_program_lifecycle.py"
Cohesion: 0.08
Nodes (40): grant_order_access(), unfinished_accompaniment_order(), paid_programs(), CheckInPayload, TaskResultPayload, AccessGrant, PauseInterval, Program (+32 more)

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 24 - "admin-schedule.js"
Cohesion: 0.38
Nodes (8): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes()

### Community 25 - "habit-components.js"
Cohesion: 0.24
Nodes (17): activityCalendar(), draw(), move(), addDays(), button(), dateField(), update(), dateLabel() (+9 more)

### Community 26 - "booking_followup.py"
Cohesion: 0.15
Nodes (8): _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), get_session(), enqueue_job(), BookingFollowup, fail()

### Community 27 - "main.py"
Cohesion: 0.16
Nodes (6): main(), run(), main(), _open_app_keyboard(), run_bot(), main()

### Community 28 - "browser_playwright.py"
Cohesion: 0.12
Nodes (28): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+20 more)

### Community 30 - "signed_init_data"
Cohesion: 0.16
Nodes (5): MiniAppTelegramVerificationTestCase, signed_init_data(), PostgreSQLIntegrationTestCase, login(), login()

### Community 31 - "CreateOrderPayload"
Cohesion: 0.24
Nodes (5): ConsentSelection, CreateOrderPayload, _order_fingerprint(), ConsultationIntakeTest, MiniAppOrderFingerprintTestCase

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 36 - "api.py"
Cohesion: 0.07
Nodes (5): create_app(), AssetBundle, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase, AssetCacheTest

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "admin-habits.js"
Cohesion: 0.23
Nodes (17): archive(), attachClient(), choose(), clientState(), edit(), fillSummary(), history(), init() (+9 more)

### Community 41 - "habits.js"
Cohesion: 0.38
Nodes (13): archive(), card(), edit(), empty(), habitHistory(), load(), loader(), loadStats() (+5 more)

### Community 42 - "browser_intake.py"
Cohesion: 0.14
Nodes (7): database_url(), exercise(), main(), seed(), telegram_script(), verify_row(), PaidAccessBrowserTests

### Community 44 - "worker.py"
Cohesion: 0.08
Nodes (27): NotificationDelivery, admin_card_button(), client_webapp_markup(), webapp_link(), clinic_zone(), claim_job(), _client_chat_markup(), execute_job() (+19 more)

### Community 45 - "booking.py"
Cohesion: 0.19
Nodes (13): availability(), _available_slots_query(), create_order(), complete_booking_followup(), get_order(), list_documents(), list_services(), list_slots() (+5 more)

### Community 46 - ".load"
Cohesion: 0.15
Nodes (6): _dotenv_values(), _integer(), create_engine(), create_session_factory(), Service, MiniAppConfigurationTestCase

### Community 52 - "auth.py"
Cohesion: 0.18
Nodes (20): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+12 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 231 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `create_app()` connect `api.py` to `test_service_requests.py`, `main.py`, `signed_init_data`, `CreateOrderPayload`, `HabitPostgresTestCase`, `.load`, `ServiceRequestIntegrationTest`?**
  _High betweenness centrality (0.035) - this node is a cross-community bridge._
- **Are the 67 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 67 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09772256728778468 - nodes in this community are weakly interconnected._
- **Why does `User` connect `User` to `habits_api.py`, `admin.py`, `test_service_requests.py`, `test_program_lifecycle.py`, `booking_followup.py`, `worker.py`, `booking.py`, `.load`, `auth.py`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Are the 36 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 36 INFERRED edges - model-reasoned connections that need verification._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._