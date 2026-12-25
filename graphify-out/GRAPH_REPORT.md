# Graph Report - anar  (2026-12-25)

## Corpus Check
- 71 files · ~73,105 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 999 nodes · 3269 edges · 46 communities (33 shown, 13 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 89 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `5b49db61`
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
- test_miniapp_core.py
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
- uuid
- Telegram Mini App Anar Suleymanov
- admin-schedule.js
- habit-components.js
- worker.py
- habit_browser_playwright.py
- browser_playwright.py
- telegram-admin.md
- generate_slot_candidates
- test_telegram_shell.py
- telegram-shell.js
- ServiceRequestIntegrationTest
- create_app
- get_session
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- MiniAppSchemaInvariantTestCase
- HabitPostgresTestCase
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 72 edges
2. `_owner()` - 49 edges
3. `User` - 48 edges
4. `CoreSettings` - 43 edges
5. `Base` - 38 edges
6. `create_app()` - 34 edges
7. `_dsn()` - 34 edges
8. `_audit()` - 32 edges
9. `_utcnow()` - 29 edges
10. `require_cabinet()` - 27 edges

## Surprising Connections (you probably didn't know these)
- `AdminServiceEditorIntegrationTest` --uses--> `ServicePayload`  [INFERRED]
  tests/test_admin_service_editor.py → miniapp/admin.py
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

## Communities (46 total, 13 thin omitted)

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
Cohesion: 0.10
Nodes (81): admin_documents(), admin_materials(), admin_programs(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log() (+73 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 8 - "booking.py"
Cohesion: 0.11
Nodes (20): ensure_pending_program(), grant_order_access(), availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order() (+12 more)

### Community 9 - "test_miniapp_core.py"
Cohesion: 0.11
Nodes (4): migration_files(), MiniAppHealthTestCase, MiniAppMigrationHelperTestCase, MiniAppRetiredPaymentRoutesTestCase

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
Cohesion: 0.08
Nodes (51): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+43 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.07
Nodes (56): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+48 more)

### Community 19 - "_dsn"
Cohesion: 0.11
Nodes (5): _integer(), _dsn(), MiniAppConfigurationTestCase, PostgreSQLDefectIntegrationTestCase, PostgreSQLIntegrationTestCase

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_miniapp_core.py"
Cohesion: 0.18
Nodes (9): main(), CoreSettings, create_engine(), create_session_factory(), apply_migrations(), main(), Service, ServiceVersion (+1 more)

### Community 22 - "uuid"
Cohesion: 0.22
Nodes (7): TelegramIdentity, verify_telegram_init_data(), telegram_init_data(), telegram_script(), MiniAppTelegramVerificationTestCase, signed_init_data(), login()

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
Cohesion: 0.05
Nodes (25): main(), run(), main(), _open_app_keyboard(), run_bot(), _dotenv_values(), NotificationDelivery, claim_job() (+17 more)

### Community 27 - "habit_browser_playwright.py"
Cohesion: 0.24
Nodes (11): capture(), check_date_recovery(), check_history_loader(), geometry(), main(), make_context(), run_flow(), client_name() (+3 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.14
Nodes (23): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+15 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 36 - "create_app"
Cohesion: 0.09
Nodes (3): create_app(), AssetBundle, AssetCacheTest

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "admin-habits.js"
Cohesion: 0.23
Nodes (17): archive(), attachClient(), choose(), clientState(), edit(), fillSummary(), history(), init() (+9 more)

### Community 41 - "habits.js"
Cohesion: 0.38
Nodes (13): archive(), card(), edit(), empty(), habitHistory(), load(), loader(), loadStats() (+5 more)

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.16
Nodes (21): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+13 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 193 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **13 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CoreSettings` connect `test_miniapp_core.py` to `booking.py`, `test_miniapp_core.py`, `_dsn`, `worker.py`, `ServiceRequestIntegrationTest`, `create_app`, `HabitPostgresTestCase`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.040) - this node is a cross-community bridge._
- **Are the 24 inferred relationships involving `CoreSettings` (e.g. with `run()` and `create_app()`) actually correct?**
  _`CoreSettings` has 24 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10008779631255488 - nodes in this community are weakly interconnected._
- **Why does `User` connect `cabinet.py` to `habits_api.py`, `admin.py`, `booking.py`, `test_miniapp_core.py`, `worker.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._
- **Why does `AdminUser` connect `admin.py` to `habits_api.py`, `cabinet.py`, `_dsn`, `test_miniapp_core.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.026) - this node is a cross-community bridge._