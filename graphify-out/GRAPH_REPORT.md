# Graph Report - anar  (2026-12-25)

## Corpus Check
- 87 files · ~91,142 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: (none) 3, .lock 1)

## Summary
- 1235 nodes · 4483 edges · 54 communities (34 shown, 20 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 125 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `5b1c5677`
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
- _dsn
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
- create_app
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- browser_intake.py
- HabitPostgresTestCase
- worker.py
- models.py
- .load
- .test_checks_database_then_migrates_and_stops_components
- MiniAppSchemaInvariantTestCase
- backup-postgres.sh
- BookingFollowupTests
- auth.py
- generate_slot_candidates
- PaidAccessBrowserTests

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 84 edges
2. `User` - 61 edges
3. `_owner()` - 45 edges
4. `_dsn()` - 43 edges
5. `Base` - 41 edges
6. `execute_job()` - 41 edges
7. `create_app()` - 39 edges
8. `ProgramLifecycleIntegrationTests` - 38 edges
9. `extend_program()` - 37 edges
10. `CoreSettings` - 36 edges

## Surprising Connections (you probably didn't know these)
- `PostgreSQLDefectIntegrationTestCase` --uses--> `ScheduleOrderPayload`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/admin.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `AdminUser`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/models.py
- `ServiceRequestIntegrationTest` --uses--> `PeriodPaymentPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/program_admin.py
- `AssetCacheTest` --uses--> `CoreSettings`  [INFERRED]
  tests/test_schedule_assets.py → miniapp/config.py
- `ServiceRequestIntegrationTest` --uses--> `ConsultationStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py

## Import Cycles
- None detected.

## Communities (54 total, 20 thin omitted)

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
Cohesion: 0.09
Nodes (78): admin_documents(), admin_materials(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log(), _cancel_consultation() (+70 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "User"
Cohesion: 0.14
Nodes (33): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+25 more)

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

### Community 19 - "_dsn"
Cohesion: 0.17
Nodes (6): apply_migrations(), _dsn(), main(), migration_files(), MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 22 - "test_program_lifecycle.py"
Cohesion: 0.08
Nodes (43): paid_program_condition(), paid_programs(), AuditLog, PauseInterval, Program, ProgramPeriod, TaskInstance, add_period() (+35 more)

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
Cohesion: 0.16
Nodes (6): main(), run(), main(), _open_app_keyboard(), run_bot(), CoreSettings

### Community 28 - "browser_playwright.py"
Cohesion: 0.12
Nodes (27): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+19 more)

### Community 31 - "ServiceRequestIntegrationTest"
Cohesion: 0.14
Nodes (6): ConsentSelection, CreateOrderPayload, _order_fingerprint(), ConsultationIntakeTest, MiniAppOrderFingerprintTestCase, ServiceRequestIntegrationTest

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 36 - "create_app"
Cohesion: 0.08
Nodes (6): create_app(), MiniAppTelegramVerificationTestCase, signed_init_data(), PostgreSQLIntegrationTestCase, login(), login()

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
Cohesion: 0.18
Nodes (8): main(), check_password_hash(), generate_password_hash(), database_url(), exercise(), main(), seed(), verify_row()

### Community 44 - "worker.py"
Cohesion: 0.08
Nodes (28): NotificationDelivery, admin_card_button(), client_webapp_markup(), webapp_link(), clinic_zone(), claim_job(), _client_chat_markup(), execute_job() (+20 more)

### Community 45 - "models.py"
Cohesion: 0.07
Nodes (44): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), availability(), _available_slots_query(), create_order(), complete_booking_followup(), _enqueue() (+36 more)

### Community 46 - ".load"
Cohesion: 0.14
Nodes (6): _dotenv_values(), _integer(), create_engine(), create_session_factory(), MiniAppConfigurationTestCase, MiniAppRetiredPaymentRoutesTestCase

### Community 52 - "auth.py"
Cohesion: 0.10
Nodes (37): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+29 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 235 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **20 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `create_app()` connect `create_app` to `MiniAppHealthTestCase`, `test_program_lifecycle.py`, `main.py`, `api.py`, `ServiceRequestIntegrationTest`, `HabitPostgresTestCase`, `.load`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._
- **Are the 6 inferred relationships involving `User` (e.g. with `availability()` and `create_order()`) actually correct?**
  _`User` has 6 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09974424552429667 - nodes in this community are weakly interconnected._
- **Why does `User` connect `User` to `habits_api.py`, `admin.py`, `test_program_lifecycle.py`, `test_program_lifecycle.py`, `worker.py`, `models.py`, `.load`, `auth.py`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._
- **Why does `CoreSettings` connect `main.py` to `admin.py`, `User`, `_dsn`, `test_program_lifecycle.py`, `test_program_lifecycle.py`, `api.py`, `create_app`, `browser_intake.py`, `worker.py`, `.load`, `auth.py`?**
  _High betweenness centrality (0.026) - this node is a cross-community bridge._