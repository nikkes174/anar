# Graph Report - anar  (2026-12-27)

## Corpus Check
- 96 files · ~101,685 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: (none) 3, .LICENSE 1, .lock 1)

## Summary
- 1331 nodes · 5032 edges · 53 communities (35 shown, 18 thin omitted)
- Extraction: 88% EXTRACTED · 12% INFERRED · 0% AMBIGUOUS · INFERRED: 579 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `519d1a4d`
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
- browser_smoke.cjs
- test_program_lifecycle.py
- test_program_lifecycle.py
- Telegram Mini App Anar Suleymanov
- habit-components.js
- test_repeat_booking.py
- main.py
- browser_playwright.py
- telegram-admin.md
- api.py
- ServiceRequestIntegrationTest
- telegram-shell.js
- main
- apply_migrations
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- PostgreSQLDefectIntegrationTestCase
- HabitPostgresTestCase
- finish_job
- ClientNavigationBrowserTests
- create_app
- .test_checks_database_then_migrates_and_stops_components
- MiniAppSchemaInvariantTestCase
- browser_client_navigation.py
- backup-postgres.sh
- booking_followup.py
- auth.py
- generate_slot_candidates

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
- `AdminServiceEditorIntegrationTest` --uses--> `BackgroundJob`  [INFERRED]
  tests/test_admin_service_editor.py → miniapp/models.py
- `BookingFollowupTests` --uses--> `BackgroundJob`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py
- `ServiceRequestIntegrationTest` --uses--> `NotificationDelivery`  [INFERRED]
  tests/test_service_requests.py → miniapp/models.py
- `AdminServiceEditorIntegrationTest` --uses--> `Program`  [INFERRED]
  tests/test_admin_service_editor.py → miniapp/models.py
- `ServiceRequestIntegrationTest` --uses--> `ProgramPeriod`  [INFERRED]
  tests/test_service_requests.py → miniapp/models.py

## Import Cycles
- None detected.

## Communities (53 total, 18 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.10
Nodes (44): require_accompaniment(), archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled() (+36 more)

### Community 2 - "app.js"
Cohesion: 0.08
Nodes (71): accompanimentCard(), bindIntakeField(), bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone(), formatDate() (+63 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.19
Nodes (30): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), ensureTelegramAdminSession(), initialize(), loadAppointments() (+22 more)

### Community 6 - "admin.py"
Cohesion: 0.06
Nodes (110): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), admin_documents(), admin_materials(), admin_services(), admin_settings(), archive_service() (+102 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "User"
Cohesion: 0.15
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
Cohesion: 0.27
Nodes (12): capture(), check_date_recovery(), check_history_loader(), geometry(), main(), make_context(), run_flow(), telegram_script() (+4 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.06
Nodes (64): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+56 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_program_lifecycle.py"
Cohesion: 0.12
Nodes (5): create_engine(), create_session_factory(), PaidAccessBrowserTests, CalendarBoundsTest, MiniAppRenewalFilterTestCase

### Community 22 - "test_program_lifecycle.py"
Cohesion: 0.06
Nodes (65): paid_program_condition(), paid_programs(), enqueue_job(), BackgroundJob, NotificationDelivery, PauseInterval, Program, ProgramHistory (+57 more)

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 25 - "habit-components.js"
Cohesion: 0.15
Nodes (25): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes() (+17 more)

### Community 27 - "main.py"
Cohesion: 0.14
Nodes (9): main(), run(), main(), _open_app_keyboard(), run_bot(), CoreSettings, main(), run_worker() (+1 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.12
Nodes (28): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+20 more)

### Community 30 - "api.py"
Cohesion: 0.09
Nodes (3): AssetBundle, get_session(), AssetCacheTest

### Community 31 - "ServiceRequestIntegrationTest"
Cohesion: 0.08
Nodes (18): availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order(), list_documents(), list_slots() (+10 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 36 - "apply_migrations"
Cohesion: 0.17
Nodes (12): main(), apply_migrations(), main(), migration_files(), check_password_hash(), generate_password_hash(), database_url(), exercise() (+4 more)

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "admin-habits.js"
Cohesion: 0.23
Nodes (17): archive(), attachClient(), choose(), clientState(), edit(), fillSummary(), history(), init() (+9 more)

### Community 41 - "habits.js"
Cohesion: 0.35
Nodes (14): archive(), card(), edit(), empty(), flush(), habitHistory(), load(), loader() (+6 more)

### Community 42 - "PostgreSQLDefectIntegrationTestCase"
Cohesion: 0.19
Nodes (4): _dsn(), HistoryMigrationTest, MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 44 - "finish_job"
Cohesion: 0.13
Nodes (7): claim_job(), finish_job(), _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 46 - "create_app"
Cohesion: 0.06
Nodes (11): create_app(), _dotenv_values(), _integer(), MiniAppConfigurationTestCase, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase, MiniAppTelegramVerificationTestCase, signed_init_data() (+3 more)

### Community 51 - "booking_followup.py"
Cohesion: 0.18
Nodes (9): available_consultation(), BookingActivityPayload, complete_booking_followup(), _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), BookingFollowup (+1 more)

### Community 52 - "auth.py"
Cohesion: 0.17
Nodes (22): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+14 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 258 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **18 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `create_app()` connect `create_app` to `test_program_lifecycle.py`, `main.py`, `api.py`, `ServiceRequestIntegrationTest`, `HabitPostgresTestCase`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Are the 72 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 72 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.1010351966873706 - nodes in this community are weakly interconnected._
- **Why does `User` connect `User` to `habits_api.py`, `admin.py`, `test_program_lifecycle.py`, `test_program_lifecycle.py`, `ServiceRequestIntegrationTest`, `booking_followup.py`, `auth.py`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Are the 64 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 64 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.08424908424908426 - nodes in this community are weakly interconnected._