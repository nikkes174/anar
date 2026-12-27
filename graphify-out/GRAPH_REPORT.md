# Graph Report - anar  (2026-12-27)

## Corpus Check
- 99 files · ~104,699 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: (none) 3, .LICENSE 1, .lock 1)

## Summary
- 1353 nodes · 5095 edges · 57 communities (38 shown, 19 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 581 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `23351a7e`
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
- hashlib
- browser_smoke.cjs
- test_program_lifecycle.py
- worker.py
- Telegram Mini App Anar Suleymanov
- PaidAccessBrowserTests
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
- test_miniapp_core.py
- StaticMiniApp
- backup-postgres.sh
- booking_followup.py
- auth.py
- generate_slot_candidates
- createLiquidNav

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

## Communities (57 total, 19 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.10
Nodes (44): require_accompaniment(), archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled() (+36 more)

### Community 2 - "app.js"
Cohesion: 0.11
Nodes (62): accompanimentCard(), bindIntakeField(), bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone(), formatDate() (+54 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.19
Nodes (30): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), ensureTelegramAdminSession(), initialize(), loadAppointments() (+22 more)

### Community 6 - "admin.py"
Cohesion: 0.05
Nodes (123): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), admin_documents(), admin_materials(), admin_services(), admin_settings(), archive_service() (+115 more)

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
Cohesion: 0.17
Nodes (50): action(), api(), checkField(), clientPicker(), load(), dateTimeInput(), dateTimeToISO(), displayDate() (+42 more)

### Community 16 - "habit_browser_playwright.py"
Cohesion: 0.18
Nodes (15): capture(), check_date_recovery(), check_stats_loader(), geometry(), main(), make_context(), run_flow(), client_name() (+7 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.06
Nodes (64): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+56 more)

### Community 19 - "hashlib"
Cohesion: 0.60
Nodes (3): main(), check_password_hash(), generate_password_hash()

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_program_lifecycle.py"
Cohesion: 0.11
Nodes (9): apply_migrations(), main(), database_url(), exercise(), main(), seed(), verify_row(), CalendarBoundsTest (+1 more)

### Community 22 - "worker.py"
Cohesion: 0.06
Nodes (65): paid_program_condition(), paid_programs(), CheckInPayload, TaskResultPayload, BackgroundJob, NotificationDelivery, PauseInterval, Program (+57 more)

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 25 - "habit-components.js"
Cohesion: 0.15
Nodes (25): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes() (+17 more)

### Community 27 - "main.py"
Cohesion: 0.15
Nodes (8): main(), run(), main(), _open_app_keyboard(), run_bot(), main(), run_worker(), WorkerReconnectTestCase

### Community 28 - "browser_playwright.py"
Cohesion: 0.12
Nodes (27): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+19 more)

### Community 30 - "api.py"
Cohesion: 0.10
Nodes (4): AssetBundle, CoreSettings, get_session(), AssetCacheTest

### Community 31 - "ServiceRequestIntegrationTest"
Cohesion: 0.14
Nodes (7): ConsentSelection, CreateOrderPayload, _order_fingerprint(), ConsultationIntakeTest, MiniAppOrderFingerprintTestCase, ServiceRequestIntegrationTest, login()

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 36 - "browser_intake.py"
Cohesion: 0.19
Nodes (8): TelegramIdentity, verify_telegram_init_data(), telegram_script(), telegram_init_data(), telegram_script(), MiniAppTelegramVerificationTestCase, signed_init_data(), login()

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
Cohesion: 0.12
Nodes (6): ConsultationChangePayload, create_engine(), create_session_factory(), _dsn(), PostgreSQLDefectIntegrationTestCase, PostgreSQLIntegrationTestCase

### Community 44 - "finish_job"
Cohesion: 0.13
Nodes (5): _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 46 - ".load"
Cohesion: 0.08
Nodes (6): create_app(), _dotenv_values(), _integer(), MiniAppConfigurationTestCase, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase

### Community 48 - "test_miniapp_core.py"
Cohesion: 0.14
Nodes (4): migration_files(), HistoryMigrationTest, MiniAppMigrationHelperTestCase, MiniAppSchemaInvariantTestCase

### Community 51 - "booking_followup.py"
Cohesion: 0.12
Nodes (11): available_consultation(), BookingActivityPayload, complete_booking_followup(), _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), enqueue_job() (+3 more)

### Community 52 - "auth.py"
Cohesion: 0.19
Nodes (20): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+12 more)

### Community 56 - "createLiquidNav"
Cohesion: 0.16
Nodes (18): compileShader(), createGlassRenderer(), drawBackground(), render(), QUAD, texture(), UNIFORMS, createLiquidNav() (+10 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 263 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `create_app()` connect `.load` to `test_program_lifecycle.py`, `main.py`, `api.py`, `ServiceRequestIntegrationTest`, `browser_intake.py`, `_dsn`, `HabitPostgresTestCase`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.041) - this node is a cross-community bridge._
- **Are the 72 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 72 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09702660406885759 - nodes in this community are weakly interconnected._
- **Why does `CoreSettings` connect `api.py` to `admin.py`, `User`, `hashlib`, `test_program_lifecycle.py`, `worker.py`, `main.py`, `_dsn`, `.load`, `test_miniapp_core.py`, `auth.py`?**
  _High betweenness centrality (0.036) - this node is a cross-community bridge._
- **Are the 64 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 64 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.10909090909090909 - nodes in this community are weakly interconnected._