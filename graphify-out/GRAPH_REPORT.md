# Graph Report - anar  (2026-12-26)

## Corpus Check
- 90 files · ~93,484 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: (none) 3, .lock 1)

## Summary
- 1260 nodes · 4838 edges · 50 communities (33 shown, 17 thin omitted)
- Extraction: 88% EXTRACTED · 12% INFERRED · 0% AMBIGUOUS · INFERRED: 565 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `190bcec1`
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
- worker.py
- Product
- miniapp/migrations/001_initial.sql
- BookingFollowupTests
- browser_smoke.cjs
- test_program_lifecycle.py
- test_program_lifecycle.py
- Telegram Mini App Anar Suleymanov
- _dsn
- habit-components.js
- TelegramShellTest
- main.py
- browser_playwright.py
- telegram-admin.md
- create_app
- booking.py
- telegram-shell.js
- main
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- HabitPostgresTestCase
- _FakeWorkerSession
- .load
- .test_checks_database_then_migrates_and_stops_components
- MiniAppSchemaInvariantTestCase
- backup-postgres.sh
- booking_followup.py
- auth.py
- generate_slot_candidates

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 86 edges
2. `User` - 85 edges
3. `Order` - 59 edges
4. `ProgramLifecycleIntegrationTests` - 59 edges
5. `Program` - 53 edges
6. `execute_job()` - 50 edges
7. `_owner()` - 46 edges
8. `_dsn()` - 45 edges
9. `Base` - 42 edges
10. `extend_program()` - 39 edges

## Surprising Connections (you probably didn't know these)
- `ProgramLifecycleIntegrationTests` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `ScheduleOrderPayload`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/admin.py
- `ProgramLifecycleIntegrationTests` --uses--> `ConsultationStatusPayload`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `ConsultationStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py

## Import Cycles
- None detected.

## Communities (50 total, 17 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.10
Nodes (44): require_accompaniment(), archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled() (+36 more)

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
Cohesion: 0.07
Nodes (107): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), admin_documents(), admin_materials(), admin_services(), admin_settings(), archive_service() (+99 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "User"
Cohesion: 0.13
Nodes (32): paid_programs(), require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary() (+24 more)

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

### Community 16 - "worker.py"
Cohesion: 0.15
Nodes (21): BackgroundJob, NotificationDelivery, admin_card_button(), client_webapp_markup(), webapp_link(), clinic_zone(), claim_job(), _client_chat_markup() (+13 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.06
Nodes (64): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+56 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 22 - "test_program_lifecycle.py"
Cohesion: 0.09
Nodes (42): paid_program_condition(), PauseInterval, Program, ProgramHistory, ProgramPeriod, TaskInstance, add_period(), admin_programs() (+34 more)

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 24 - "_dsn"
Cohesion: 0.15
Nodes (7): apply_migrations(), _dsn(), main(), migration_files(), HistoryMigrationTest, MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 25 - "habit-components.js"
Cohesion: 0.15
Nodes (25): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes() (+17 more)

### Community 27 - "main.py"
Cohesion: 0.14
Nodes (9): main(), run(), main(), _open_app_keyboard(), run_bot(), CoreSettings, main(), run_worker() (+1 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.06
Nodes (47): database_url(), exercise(), main(), seed(), telegram_script(), verify_row(), PaidAccessBrowserTests, admin_calendar() (+39 more)

### Community 30 - "create_app"
Cohesion: 0.06
Nodes (5): create_app(), AssetBundle, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase, AssetCacheTest

### Community 31 - "booking.py"
Cohesion: 0.06
Nodes (23): availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order(), list_documents(), list_services() (+15 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "admin-habits.js"
Cohesion: 0.23
Nodes (17): archive(), attachClient(), choose(), clientState(), edit(), fillSummary(), history(), init() (+9 more)

### Community 41 - "habits.js"
Cohesion: 0.35
Nodes (14): archive(), card(), edit(), empty(), flush(), habitHistory(), load(), loader() (+6 more)

### Community 44 - "_FakeWorkerSession"
Cohesion: 0.13
Nodes (5): _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 46 - ".load"
Cohesion: 0.11
Nodes (8): _dotenv_values(), _integer(), create_engine(), create_session_factory(), MiniAppConfigurationTestCase, signed_init_data(), PostgreSQLIntegrationTestCase, login()

### Community 51 - "booking_followup.py"
Cohesion: 0.20
Nodes (7): BookingActivityPayload, complete_booking_followup(), _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), BookingFollowup

### Community 52 - "auth.py"
Cohesion: 0.13
Nodes (25): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+17 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 237 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **17 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `User` to `habits_api.py`, `admin.py`, `worker.py`, `BookingFollowupTests`, `test_program_lifecycle.py`, `test_program_lifecycle.py`, `booking.py`, `.load`, `booking_followup.py`, `auth.py`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._
- **Are the 72 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 72 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09663536776212832 - nodes in this community are weakly interconnected._
- **Why does `_dsn()` connect `_dsn` to `BookingFollowupTests`, `test_program_lifecycle.py`, `test_program_lifecycle.py`, `main.py`, `browser_playwright.py`, `booking.py`, `.load`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Are the 64 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 64 INFERRED edges - model-reasoned connections that need verification._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._