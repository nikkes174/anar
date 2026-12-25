# Graph Report - anar  (2026-12-25)

## Corpus Check
- 79 files · ~83,298 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 1129 nodes · 4204 edges · 49 communities (34 shown, 15 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 458 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `ae647042`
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
- program_admin.py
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
- worker.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- MiniAppSchemaInvariantTestCase
- HabitPostgresTestCase
- _FakeWorkerSession
- _dsn
- .test_checks_database_then_migrates_and_stops_components
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 87 edges
2. `User` - 78 edges
3. `Order` - 51 edges
4. `Program` - 46 edges
5. `_owner()` - 45 edges
6. `Base` - 40 edges
7. `_dsn()` - 40 edges
8. `create_app()` - 39 edges
9. `execute_job()` - 35 edges
10. `ProgramLifecycleIntegrationTests` - 34 edges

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

## Communities (49 total, 15 thin omitted)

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
Cohesion: 0.08
Nodes (104): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), admin_documents(), admin_materials(), admin_services(), admin_settings(), assign_material() (+96 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "create_app"
Cohesion: 0.10
Nodes (3): create_app(), MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase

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

### Community 16 - "cabinet.py"
Cohesion: 0.22
Nodes (27): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+19 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.07
Nodes (59): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+51 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_miniapp_core.py"
Cohesion: 0.19
Nodes (5): main(), CoreSettings, create_engine(), create_session_factory(), MiniAppRenewalFilterTestCase

### Community 22 - "program_admin.py"
Cohesion: 0.12
Nodes (37): CheckInPayload, TaskResultPayload, PauseInterval, Program, ProgramPeriod, TaskInstance, add_period(), admin_programs() (+29 more)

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
Cohesion: 0.23
Nodes (6): database_url(), exercise(), main(), seed(), telegram_script(), verify_row()

### Community 27 - "main.py"
Cohesion: 0.12
Nodes (8): main(), run(), main(), _open_app_keyboard(), run_bot(), _dotenv_values(), main(), WorkerReconnectTestCase

### Community 28 - "browser_playwright.py"
Cohesion: 0.08
Nodes (40): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+32 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "ServiceRequestIntegrationTest"
Cohesion: 0.06
Nodes (22): availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order(), list_documents(), list_services() (+14 more)

### Community 37 - "worker.py"
Cohesion: 0.24
Nodes (13): NotificationDelivery, claim_job(), _client_chat_markup(), execute_job(), expire_due_programs(), finish_job(), _notification_text(), _program_event() (+5 more)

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

### Community 46 - "_dsn"
Cohesion: 0.10
Nodes (11): _integer(), apply_migrations(), _dsn(), main(), migration_files(), MiniAppConfigurationTestCase, MiniAppMigrationHelperTestCase, signed_init_data() (+3 more)

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.11
Nodes (27): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+19 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 207 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **15 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `cabinet.py` to `habits_api.py`, `admin.py`, `test_miniapp_core.py`, `program_admin.py`, `ServiceRequestIntegrationTest`, `worker.py`, `_dsn`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 73 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 73 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09565217391304348 - nodes in this community are weakly interconnected._
- **Why does `CoreSettings` connect `test_miniapp_core.py` to `create_app`, `cabinet.py`, `_dsn`, `main.py`, `api.py`, `worker.py`, `HabitPostgresTestCase`, `_dsn`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Are the 59 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 59 INFERRED edges - model-reasoned connections that need verification._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._