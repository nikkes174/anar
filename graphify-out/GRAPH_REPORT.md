# Graph Report - anar  (2026-12-25)

## Corpus Check
- 82 files · ~86,608 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: (none) 3, .lock 1)

## Summary
- 1162 nodes · 4160 edges · 51 communities (34 shown, 17 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 115 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `77f76a92`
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
- signed_init_data
- main.py
- browser_playwright.py
- telegram-admin.md
- generate_slot_candidates
- test_telegram_shell.py
- telegram-shell.js
- api.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- browser_intake.py
- HabitPostgresTestCase
- execute_job
- ServiceRequestIntegrationTest
- create_session_factory
- .test_checks_database_then_migrates_and_stops_components
- backup-postgres.sh
- models.py
- PaidAccessBrowserTests
- MiniAppSchemaInvariantTestCase

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 84 edges
2. `User` - 59 edges
3. `_owner()` - 45 edges
4. `_dsn()` - 41 edges
5. `Base` - 40 edges
6. `create_app()` - 39 edges
7. `CoreSettings` - 34 edges
8. `execute_job()` - 30 edges
9. `Program` - 30 edges
10. `extend_program()` - 30 edges

## Surprising Connections (you probably didn't know these)
- `PostgreSQLDefectIntegrationTestCase` --uses--> `ScheduleOrderPayload`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/admin.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `AdminUser`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/models.py
- `AssetCacheTest` --uses--> `CoreSettings`  [INFERRED]
  tests/test_schedule_assets.py → miniapp/config.py
- `ServiceRequestIntegrationTest` --uses--> `PeriodPaymentPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/program_admin.py
- `ServiceRequestIntegrationTest` --uses--> `ConsultationStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py

## Import Cycles
- None detected.

## Communities (51 total, 17 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.10
Nodes (43): require_accompaniment(), archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled() (+35 more)

### Community 2 - "app.js"
Cohesion: 0.17
Nodes (45): accompanimentCard(), bindIntakeField(), bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone(), formatDate() (+37 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.20
Nodes (29): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), initialize(), loadAppointments(), loadDashboard() (+21 more)

### Community 6 - "admin.py"
Cohesion: 0.10
Nodes (77): admin_documents(), admin_materials(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log(), _cancel_consultation() (+69 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "create_app"
Cohesion: 0.09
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
Cohesion: 0.13
Nodes (34): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+26 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.07
Nodes (59): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+51 more)

### Community 19 - "_dsn"
Cohesion: 0.17
Nodes (6): apply_migrations(), _dsn(), main(), migration_files(), MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 22 - "program_admin.py"
Cohesion: 0.10
Nodes (38): enqueue_job(), PauseInterval, Program, ProgramPeriod, TaskInstance, TaskTemplate, add_period(), admin_programs() (+30 more)

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 24 - "admin-schedule.js"
Cohesion: 0.38
Nodes (8): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes()

### Community 25 - "habit-components.js"
Cohesion: 0.24
Nodes (17): activityCalendar(), draw(), move(), addDays(), button(), dateField(), update(), dateLabel() (+9 more)

### Community 26 - "signed_init_data"
Cohesion: 0.15
Nodes (6): TelegramIdentity, verify_telegram_init_data(), MiniAppTelegramVerificationTestCase, signed_init_data(), PostgreSQLIntegrationTestCase, login()

### Community 27 - "main.py"
Cohesion: 0.20
Nodes (9): main(), run(), main(), _open_app_keyboard(), run_bot(), CoreSettings, main(), run_worker() (+1 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.08
Nodes (40): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+32 more)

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
Cohesion: 0.38
Nodes (13): archive(), card(), edit(), empty(), habitHistory(), load(), loader(), loadStats() (+5 more)

### Community 42 - "browser_intake.py"
Cohesion: 0.20
Nodes (9): main(), check_password_hash(), generate_password_hash(), database_url(), exercise(), main(), seed(), telegram_script() (+1 more)

### Community 44 - "execute_job"
Cohesion: 0.08
Nodes (20): paid_programs(), NotificationDelivery, clinic_zone(), claim_job(), _client_chat_markup(), execute_job(), expire_due_programs(), finish_job() (+12 more)

### Community 45 - "ServiceRequestIntegrationTest"
Cohesion: 0.10
Nodes (8): ConsentSelection, CreateOrderPayload, _order_fingerprint(), AdminServiceEditorIntegrationTest, ConsultationIntakeTest, MiniAppOrderFingerprintTestCase, ServiceRequestIntegrationTest, login()

### Community 46 - "create_session_factory"
Cohesion: 0.16
Nodes (5): _dotenv_values(), _integer(), create_engine(), create_session_factory(), MiniAppConfigurationTestCase

### Community 52 - "models.py"
Cohesion: 0.06
Nodes (56): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload (+48 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 214 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **17 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `create_app()` connect `create_app` to `test_miniapp_core.py`, `signed_init_data`, `main.py`, `api.py`, `HabitPostgresTestCase`, `ServiceRequestIntegrationTest`, `create_session_factory`?**
  _High betweenness centrality (0.043) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `User` (e.g. with `activate()` and `schedule_ending_reminders()`) actually correct?**
  _`User` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10017050298380221 - nodes in this community are weakly interconnected._
- **Why does `User` connect `cabinet.py` to `habits_api.py`, `admin.py`, `test_miniapp_core.py`, `program_admin.py`, `execute_job`, `create_session_factory`, `models.py`?**
  _High betweenness centrality (0.040) - this node is a cross-community bridge._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._
- **Why does `AdminUser` connect `admin.py` to `habits_api.py`, `_dsn`, `test_miniapp_core.py`, `program_admin.py`, `create_session_factory`, `models.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._