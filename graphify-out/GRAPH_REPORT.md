# Graph Report - anar  (2026-12-25)

## Corpus Check
- 71 files · ~81,524 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 1072 nodes · 3508 edges · 47 communities (33 shown, 14 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 121 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `1498455b`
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
- migration_files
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
- main.py
- Техническое задание — Telegram Mini App Anar Suleymanov
- admin-schedule.js
- habit-components.js
- execute_job
- .test_checks_database_then_migrates_and_stops_components
- browser_playwright.py
- telegram-admin.md
- generate_slot_candidates
- test_telegram_shell.py
- telegram-shell.js
- _dsn
- create_app
- get_session
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- MiniAppSchemaInvariantTestCase
- HabitPostgresTestCase
- payments.py
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 75 edges
2. `_owner()` - 53 edges
3. `User` - 50 edges
4. `_dsn()` - 40 edges
5. `CoreSettings` - 39 edges
6. `Base` - 38 edges
7. `_audit()` - 34 edges
8. `create_app()` - 33 edges
9. `_utcnow()` - 29 edges
10. `require_cabinet()` - 27 edges

## Surprising Connections (you probably didn't know these)
- `AdminServiceEditorIntegrationTest` --uses--> `ServicePayload`  [INFERRED]
  tests/test_admin_service_editor.py → miniapp/admin.py
- `PostgreSQLAdminNotificationIntegrationTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_postgres_admin_notifications.py → miniapp/config.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `AdminUser`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/models.py
- `fail_admin_job()` --calls--> `enqueue_job()`  [EXTRACTED]
  tests/test_postgres_admin_notifications.py → miniapp/jobs.py
- `HabitCalendarTestCase` --uses--> `Frequency`  [INFERRED]
  tests/test_habit_tracker.py → miniapp/habit_service.py

## Import Cycles
- None detected.

## Communities (47 total, 14 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.10
Nodes (43): archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled(), load_data() (+35 more)

### Community 2 - "app.js"
Cohesion: 0.19
Nodes (43): bookingConfirmation(), button(), checkPayment(), createCheckoutForm(), dateValue(), displayTimezone(), formatDate(), formatDateTime() (+35 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.20
Nodes (29): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), initialize(), loadAppointments(), loadDashboard() (+21 more)

### Community 6 - "admin.py"
Cohesion: 0.11
Nodes (81): admin_documents(), admin_materials(), admin_programs(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log() (+73 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "migration_files"
Cohesion: 0.22
Nodes (3): apply_migrations(), main(), migration_files()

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
Cohesion: 0.33
Nodes (5): Архитектура проекта, Изменение схемы, Компоненты, Локальный запуск и данные, Потоки данных

### Community 15 - "admin-console.js"
Cohesion: 0.23
Nodes (38): action(), api(), checkField(), dateTimeInput(), dateTimeToISO(), displayDate(), displayDateTime(), ensureServices() (+30 more)

### Community 16 - "cabinet.py"
Cohesion: 0.06
Nodes (67): require_cabinet(), availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order(), list_documents() (+59 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.07
Nodes (56): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+48 more)

### Community 19 - "_dsn"
Cohesion: 0.27
Nodes (3): _dsn(), MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_miniapp_core.py"
Cohesion: 0.18
Nodes (3): main(), CoreSettings, MiniAppRenewalFilterTestCase

### Community 22 - "main.py"
Cohesion: 0.12
Nodes (8): main(), run(), main(), _open_app_keyboard(), run_bot(), main(), run_worker(), WorkerReconnectTestCase

### Community 23 - "Техническое задание — Telegram Mini App Anar Suleymanov"
Cohesion: 0.06
Nodes (30): 10. Административная панель, 11. Кастомный воркер фоновых задач, 12. Финансовые показатели и аналитика, 13. Минимальная модель данных, 14. Безопасность и обработка данных, 15. Приёмочные сценарии, 16. Что передать по завершении разработки, 1. Цель проекта (+22 more)

### Community 24 - "admin-schedule.js"
Cohesion: 0.38
Nodes (8): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes()

### Community 25 - "habit-components.js"
Cohesion: 0.24
Nodes (17): activityCalendar(), draw(), move(), addDays(), button(), dateField(), update(), dateLabel() (+9 more)

### Community 26 - "execute_job"
Cohesion: 0.11
Nodes (14): claim_job(), execute_job(), expire_due_programs(), finish_job(), _notification_text(), _reservation_expire(), _send_admin_alert(), _send_notification() (+6 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.09
Nodes (36): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+28 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "_dsn"
Cohesion: 0.14
Nodes (6): create_engine(), create_session_factory(), PostgreSQLAdminNotificationIntegrationTestCase, fail_admin_job(), RetryableTelegramError, PostgreSQLIntegrationTestCase

### Community 36 - "create_app"
Cohesion: 0.08
Nodes (7): create_app(), _dotenv_values(), _integer(), MiniAppConfigurationTestCase, MiniAppHealthTestCase, signed_init_data(), login()

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "admin-habits.js"
Cohesion: 0.23
Nodes (17): archive(), attachClient(), choose(), clientState(), edit(), fillSummary(), history(), init() (+9 more)

### Community 41 - "habits.js"
Cohesion: 0.38
Nodes (13): archive(), card(), edit(), empty(), habitHistory(), load(), loader(), loadStats() (+5 more)

### Community 48 - "payments.py"
Cohesion: 0.09
Nodes (24): enqueue_job(), PaymentAttempt, Refund, _amount_cents(), _attempt_payload(), create_payment(), _format_amount(), _grant_paid_order() (+16 more)

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.10
Nodes (28): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+20 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 211 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **14 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AdminUser` connect `admin.py` to `habits_api.py`, `cabinet.py`, `_dsn`, `test_miniapp_core.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Are the 9 inferred relationships involving `AdminUser` (e.g. with `admin_archive()` and `admin_create()`) actually correct?**
  _`AdminUser` has 9 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10059676044330776 - nodes in this community are weakly interconnected._
- **Why does `User` connect `cabinet.py` to `habits_api.py`, `admin.py`, `payments.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Are the 11 inferred relationships involving `User` (e.g. with `create_habit()` and `admin_client()`) actually correct?**
  _`User` has 11 INFERRED edges - model-reasoned connections that need verification._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._