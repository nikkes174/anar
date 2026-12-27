# Graph Report - anar  (2026-12-27)

## Corpus Check
- 99 files · ~103,954 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: (none) 3, .LICENSE 1, .lock 1)

## Summary
- 1347 nodes · 5080 edges · 60 communities (39 shown, 21 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 580 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `95a27099`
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
- ProgramLifecycleIntegrationTests
- browser_smoke.cjs
- test_program_lifecycle.py
- test_program_lifecycle.py
- Telegram Mini App Anar Suleymanov
- Program
- habit-components.js
- test_repeat_booking.py
- main.py
- browser_playwright.py
- telegram-admin.md
- api.py
- ServiceRequestIntegrationTest
- telegram-shell.js
- main
- browser_intake.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- _dsn
- HabitPostgresTestCase
- finish_job
- ClientNavigationBrowserTests
- .load
- .test_checks_database_then_migrates_and_stops_components
- MiniAppSchemaInvariantTestCase
- pathlib
- backup-postgres.sh
- booking_followup.py
- auth.py
- generate_slot_candidates
- program_admin.py
- createLiquidNav
- booking_followup.py
- paid_programs

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 86 edges
2. `User` - 85 edges
3. `Order` - 63 edges
4. `ProgramLifecycleIntegrationTests` - 55 edges
5. `Program` - 53 edges
6. `execute_job()` - 52 edges
7. `_dsn()` - 48 edges
8. `_owner()` - 46 edges
9. `Base` - 42 edges
10. `Service` - 39 edges

## Surprising Connections (you probably didn't know these)
- `ServiceRequestIntegrationTest` --uses--> `PeriodPaymentPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/program_admin.py
- `ProgramLifecycleIntegrationTests` --uses--> `ConsultationStatusPayload`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/admin.py
- `ProgramLifecycleIntegrationTests` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/admin.py
- `ProgramLifecycleIntegrationTests` --uses--> `AccessGrant`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/models.py
- `ProgramLifecycleIntegrationTests` --uses--> `AdminUser`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/models.py

## Import Cycles
- None detected.

## Communities (60 total, 21 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.09
Nodes (45): require_accompaniment(), archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled() (+37 more)

### Community 2 - "app.js"
Cohesion: 0.11
Nodes (60): accompanimentCard(), bindIntakeField(), bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone(), formatDate() (+52 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.19
Nodes (30): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), ensureTelegramAdminSession(), initialize(), loadAppointments() (+22 more)

### Community 6 - "admin.py"
Cohesion: 0.06
Nodes (107): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), admin_documents(), admin_materials(), admin_services(), admin_settings(), archive_service() (+99 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "User"
Cohesion: 0.17
Nodes (30): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+22 more)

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
Cohesion: 0.17
Nodes (50): action(), api(), checkField(), clientPicker(), load(), dateTimeInput(), dateTimeToISO(), displayDate() (+42 more)

### Community 16 - "habit_browser_playwright.py"
Cohesion: 0.19
Nodes (15): capture(), check_date_recovery(), check_stats_loader(), geometry(), main(), make_context(), run_flow(), client_name() (+7 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.06
Nodes (64): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+56 more)

### Community 19 - "ProgramLifecycleIntegrationTests"
Cohesion: 0.18
Nodes (5): ExtendProgramPayload, PeriodPaymentPayload, update_period_payment(), ProgramLifecycleIntegrationTests, events()

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_program_lifecycle.py"
Cohesion: 0.14
Nodes (9): main(), apply_migrations(), main(), migration_files(), check_password_hash(), generate_password_hash(), HistoryMigrationTest, CalendarBoundsTest (+1 more)

### Community 22 - "test_program_lifecycle.py"
Cohesion: 0.12
Nodes (23): clinic_tz(), BackgroundJob, NotificationDelivery, ProgramRenewalRequest, admin_card_button(), client_webapp_markup(), webapp_link(), clinic_zone() (+15 more)

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 24 - "Program"
Cohesion: 0.18
Nodes (19): enqueue_job(), Program, ProgramPeriod, activate(), cancel_scheduled_jobs(), complete(), confirmed_period(), current_period() (+11 more)

### Community 25 - "habit-components.js"
Cohesion: 0.15
Nodes (25): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes() (+17 more)

### Community 27 - "main.py"
Cohesion: 0.14
Nodes (9): main(), run(), main(), _open_app_keyboard(), run_bot(), CoreSettings, main(), run_worker() (+1 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.12
Nodes (27): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+19 more)

### Community 30 - "api.py"
Cohesion: 0.07
Nodes (4): create_app(), AssetBundle, get_session(), AssetCacheTest

### Community 31 - "ServiceRequestIntegrationTest"
Cohesion: 0.12
Nodes (17): availability(), _available_slots_query(), ConsentSelection, CreateOrderPayload, get_order(), list_documents(), list_services(), list_slots() (+9 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 36 - "browser_intake.py"
Cohesion: 0.16
Nodes (11): TelegramIdentity, verify_telegram_init_data(), database_url(), exercise(), main(), seed(), telegram_script(), verify_row() (+3 more)

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "admin-habits.js"
Cohesion: 0.23
Nodes (17): archive(), attachClient(), choose(), clientState(), edit(), fillSummary(), history(), init() (+9 more)

### Community 41 - "habits.js"
Cohesion: 0.42
Nodes (12): archive(), card(), edit(), empty(), flush(), load(), loadStats(), mark() (+4 more)

### Community 42 - "_dsn"
Cohesion: 0.10
Nodes (7): _dsn(), MiniAppMigrationHelperTestCase, signed_init_data(), PostgreSQLDefectIntegrationTestCase, PostgreSQLIntegrationTestCase, login(), login()

### Community 44 - "finish_job"
Cohesion: 0.13
Nodes (5): _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 46 - ".load"
Cohesion: 0.12
Nodes (7): _dotenv_values(), _integer(), create_engine(), create_session_factory(), MiniAppConfigurationTestCase, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase

### Community 52 - "auth.py"
Cohesion: 0.17
Nodes (22): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+14 more)

### Community 55 - "program_admin.py"
Cohesion: 0.24
Nodes (19): PauseInterval, ProgramHistory, add_period(), admin_programs(), extend_program(), finish_program(), locked_program(), owner() (+11 more)

### Community 56 - "createLiquidNav"
Cohesion: 0.16
Nodes (18): compileShader(), createGlassRenderer(), drawBackground(), render(), QUAD, texture(), UNIFORMS, createLiquidNav() (+10 more)

### Community 57 - "booking_followup.py"
Cohesion: 0.28
Nodes (7): available_consultation(), complete_booking_followup(), _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), BookingFollowup

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 262 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **21 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `User` to `habits_api.py`, `admin.py`, `ProgramLifecycleIntegrationTests`, `test_program_lifecycle.py`, `test_program_lifecycle.py`, `Program`, `ServiceRequestIntegrationTest`, `.load`, `booking_followup.py`, `auth.py`, `program_admin.py`, `booking_followup.py`?**
  _High betweenness centrality (0.033) - this node is a cross-community bridge._
- **Are the 72 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 72 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09117117117117117 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `api.py` to `admin.py`, `test_program_lifecycle.py`, `main.py`, `ServiceRequestIntegrationTest`, `_dsn`, `HabitPostgresTestCase`, `.load`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Are the 64 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 64 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.11259920634920635 - nodes in this community are weakly interconnected._