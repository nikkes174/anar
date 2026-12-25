# Graph Report - anar  (2026-12-25)

## Corpus Check
- 87 files · ~91,345 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: (none) 3, .lock 1)

## Summary
- 1239 nodes · 4503 edges · 58 communities (35 shown, 23 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 132 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `2cd36d2c`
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
- MiniAppHealthTestCase
- Product
- miniapp/migrations/001_initial.sql
- CreateOrderPayload
- browser_smoke.cjs
- test_program_lifecycle.py
- test_program_lifecycle.py
- Telegram Mini App Anar Suleymanov
- admin-schedule.js
- habit-components.js
- TelegramShellTest
- main.py
- browser_playwright.py
- telegram-admin.md
- api.py
- ServiceRequestIntegrationTest
- telegram-shell.js
- main
- booking_followup.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- create_session_factory
- HabitPostgresTestCase
- worker.py
- booking.py
- _dsn
- .test_checks_database_then_migrates_and_stops_components
- MiniAppSchemaInvariantTestCase
- enqueue_job
- backup-postgres.sh
- BookingFollowupTests
- auth.py
- generate_slot_candidates
- AdminServiceEditorIntegrationTest
- browser_paid_access.py
- test_local_launcher.py
- MiniAppRenewalFilterTestCase

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 84 edges
2. `User` - 61 edges
3. `_owner()` - 45 edges
4. `ProgramLifecycleIntegrationTests` - 44 edges
5. `_dsn()` - 43 edges
6. `Base` - 41 edges
7. `execute_job()` - 41 edges
8. `create_app()` - 39 edges
9. `extend_program()` - 38 edges
10. `CoreSettings` - 36 edges

## Surprising Connections (you probably didn't know these)
- `ProgramLifecycleIntegrationTests` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py
- `ProgramLifecycleIntegrationTests` --uses--> `ConsultationStatusPayload`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `ConsultationStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `MoveConsultationPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py

## Import Cycles
- None detected.

## Communities (58 total, 23 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.09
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
Cohesion: 0.08
Nodes (83): ensure_pending_program(), unfinished_accompaniment_order(), admin_documents(), admin_materials(), admin_services(), admin_settings(), assign_material(), _audit() (+75 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "User"
Cohesion: 0.10
Nodes (50): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+42 more)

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

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.07
Nodes (60): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+52 more)

### Community 19 - "CreateOrderPayload"
Cohesion: 0.27
Nodes (5): ConsentSelection, CreateOrderPayload, _order_fingerprint(), ConsultationIntakeTest, MiniAppOrderFingerprintTestCase

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_program_lifecycle.py"
Cohesion: 0.15
Nodes (5): apply_migrations(), main(), migration_files(), BackgroundJob, Order

### Community 22 - "test_program_lifecycle.py"
Cohesion: 0.07
Nodes (46): grant_order_access(), paid_program_condition(), paid_programs(), AccessGrant, Program, ProgramPeriod, TaskInstance, add_period() (+38 more)

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 24 - "admin-schedule.js"
Cohesion: 0.38
Nodes (8): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes()

### Community 25 - "habit-components.js"
Cohesion: 0.24
Nodes (17): activityCalendar(), draw(), move(), addDays(), button(), dateField(), update(), dateLabel() (+9 more)

### Community 27 - "main.py"
Cohesion: 0.17
Nodes (9): main(), run(), main(), main(), _open_app_keyboard(), run_bot(), CoreSettings, main() (+1 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.07
Nodes (46): database_url(), exercise(), main(), seed(), telegram_script(), verify_row(), admin_calendar(), auth_failure() (+38 more)

### Community 30 - "api.py"
Cohesion: 0.07
Nodes (4): create_app(), AssetBundle, MiniAppRetiredPaymentRoutesTestCase, AssetCacheTest

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 36 - "booking_followup.py"
Cohesion: 0.24
Nodes (7): complete_booking_followup(), _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), get_session(), BookingFollowup

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "admin-habits.js"
Cohesion: 0.23
Nodes (17): archive(), attachClient(), choose(), clientState(), edit(), fillSummary(), history(), init() (+9 more)

### Community 41 - "habits.js"
Cohesion: 0.38
Nodes (13): archive(), card(), edit(), empty(), habitHistory(), load(), loader(), loadStats() (+5 more)

### Community 42 - "create_session_factory"
Cohesion: 0.36
Nodes (4): create_engine(), create_session_factory(), Service, ServiceVersion

### Community 44 - "worker.py"
Cohesion: 0.08
Nodes (23): NotificationDelivery, admin_card_button(), client_webapp_markup(), webapp_link(), claim_job(), _client_chat_markup(), execute_job(), finish_job() (+15 more)

### Community 45 - "booking.py"
Cohesion: 0.20
Nodes (12): availability(), _available_slots_query(), create_order(), get_order(), list_documents(), list_services(), list_slots(), _local_bounds() (+4 more)

### Community 46 - "_dsn"
Cohesion: 0.11
Nodes (8): _dotenv_values(), _integer(), _dsn(), MiniAppConfigurationTestCase, MiniAppMigrationHelperTestCase, signed_init_data(), PostgreSQLIntegrationTestCase, login()

### Community 52 - "auth.py"
Cohesion: 0.13
Nodes (23): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+15 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 236 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **23 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `User` to `habits_api.py`, `admin.py`, `test_program_lifecycle.py`, `test_program_lifecycle.py`, `main.py`, `booking_followup.py`, `create_session_factory`, `worker.py`, `booking.py`, `auth.py`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._
- **Are the 6 inferred relationships involving `User` (e.g. with `availability()` and `create_order()`) actually correct?**
  _`User` has 6 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.0899666790077749 - nodes in this community are weakly interconnected._
- **Why does `AdminUser` connect `admin.py` to `habits_api.py`, `User`, `test_program_lifecycle.py`, `test_program_lifecycle.py`, `create_session_factory`, `auth.py`?**
  _High betweenness centrality (0.036) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `ProgramLifecycleIntegrationTests` (e.g. with `ConsultationStatusPayload` and `OrderStatusPayload`) actually correct?**
  _`ProgramLifecycleIntegrationTests` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._