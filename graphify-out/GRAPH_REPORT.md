# Graph Report - anar  (2026-12-27)

## Corpus Check
- 100 files · ~105,646 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 7 file(s) not represented in the graph (top: (none) 5, .LICENSE 1, .lock 1)

## Summary
- 1416 nodes · 5180 edges · 65 communities (43 shown, 22 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 584 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `b5cddcd8`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- initDnaBackground
- habits_api.py
- app.js
- AGENTS.md — правила работы Codex в проекте anar
- admin.js
- AdminUser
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
- booking_followup.py
- browser_smoke.cjs
- test_program_lifecycle.py
- worker.py
- Telegram Mini App Anar Suleymanov
- app
- habit-components.js
- test_repeat_booking.py
- main.py
- browser_playwright.py
- telegram-admin.md
- api.py
- booking.py
- telegram-shell.js
- StaticMiniApp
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
- ServiceRequestIntegrationTest
- worker.py
- Service
- backup-postgres.sh
- admin.py
- auth.py
- generate_slot_candidates
- Order
- createLiquidNav
- test_miniapp_core.py
- Consultation
- LocalLauncherTestCase
- claim_job
- notification_links.py
- main
- PaidAccessBrowserTests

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
- `BookingFollowupTests` --uses--> `BackgroundJob`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py
- `BookingFollowupTests` --uses--> `Consultation`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py
- `BookingFollowupTests` --uses--> `Order`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py
- `BookingFollowupTests` --uses--> `Service`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py
- `BookingFollowupTests` --uses--> `ServiceVersion`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py

## Import Cycles
- None detected.

## Communities (65 total, 22 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.09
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

### Community 6 - "AdminUser"
Cohesion: 0.14
Nodes (34): admin_documents(), admin_materials(), admin_settings(), assign_material(), _cancel_program_reminders(), clients(), consultation_change_requests(), consultation_detail() (+26 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "User"
Cohesion: 0.14
Nodes (32): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+24 more)

### Community 10 - "dna-loader.js"
Cohesion: 0.31
Nodes (6): begin(), create(), DnaLoader, end(), restoreButton(), setButton()

### Community 11 - "login.js"
Cohesion: 0.40
Nodes (3): errorMessage, form, submitButton

### Community 12 - "Anar Telegram Mini App"
Cohesion: 0.18
Nodes (10): Anar Telegram Mini App, HTTPS через Nginx на хосте, PostgreSQL backup и restore, Локальная подготовка, Локальный запуск, Проверки, Развёртывание на Ubuntu VPS, Резервное копирование и обновление (+2 more)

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

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_program_lifecycle.py"
Cohesion: 0.14
Nodes (5): main(), CoreSettings, main(), CalendarBoundsTest, MiniAppRenewalFilterTestCase

### Community 22 - "worker.py"
Cohesion: 0.08
Nodes (44): paid_program_condition(), paid_programs(), PauseInterval, Program, ProgramHistory, ProgramPeriod, TaskInstance, add_period() (+36 more)

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 24 - "app"
Cohesion: 0.05
Nodes (44): build, depends_on, env_file, environment, healthcheck, init, networks, ports (+36 more)

### Community 25 - "habit-components.js"
Cohesion: 0.15
Nodes (25): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes() (+17 more)

### Community 27 - "main.py"
Cohesion: 0.12
Nodes (11): listen_address(), main(), ManagedServer, serve_components(), shutdown_signals(), main(), _open_app_keyboard(), run_bot() (+3 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.12
Nodes (27): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+19 more)

### Community 31 - "booking.py"
Cohesion: 0.20
Nodes (14): availability(), _available_slots_query(), create_order(), get_order(), list_documents(), list_services(), list_slots(), _local_bounds() (+6 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 36 - "browser_intake.py"
Cohesion: 0.15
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
Nodes (9): create_engine(), create_session_factory(), apply_migrations(), _dsn(), migration_files(), HistoryMigrationTest, MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase (+1 more)

### Community 44 - "finish_job"
Cohesion: 0.17
Nodes (5): finish_job(), _AsyncTransaction, _FakeWorkerSession, factory(), MiniAppWorkerFinishTestCase

### Community 46 - ".load"
Cohesion: 0.08
Nodes (9): run(), create_app(), _dotenv_values(), _integer(), MiniAppConfigurationTestCase, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase, signed_init_data() (+1 more)

### Community 47 - "ServiceRequestIntegrationTest"
Cohesion: 0.10
Nodes (12): available_consultation(), complete_booking_followup(), _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), get_session(), enqueue_job() (+4 more)

### Community 48 - "worker.py"
Cohesion: 0.18
Nodes (17): BackgroundJob, NotificationDelivery, client_webapp_markup(), clinic_zone(), _client_chat_markup(), execute_job(), expire_due_programs(), _notification_text() (+9 more)

### Community 49 - "Service"
Cohesion: 0.17
Nodes (10): admin_services(), archive_service(), create_service(), ServiceCreatePayload, ServicePayload, update_service(), Service, ServiceVersion (+2 more)

### Community 51 - "admin.py"
Cohesion: 0.13
Nodes (28): ChangeRequestStatusPayload, _dialog_url(), ManualOrderPayload, OrderStatusPayload, ProgramReviewPayload, ScheduleOrderPayload, SettingsPayload, SlotStatusPayload (+20 more)

### Community 52 - "auth.py"
Cohesion: 0.19
Nodes (20): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+12 more)

### Community 55 - "Order"
Cohesion: 0.19
Nodes (16): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), _cancel_consultation(), _check_consultation_duration(), ConsultationStatusPayload, create_manual_order(), _flush_booking() (+8 more)

### Community 56 - "createLiquidNav"
Cohesion: 0.16
Nodes (18): compileShader(), createGlassRenderer(), drawBackground(), render(), QUAD, texture(), UNIFORMS, createLiquidNav() (+10 more)

### Community 57 - "test_miniapp_core.py"
Cohesion: 0.12
Nodes (8): ConsentSelection, CreateOrderPayload, _order_fingerprint(), check_password_hash(), generate_password_hash(), ConsultationIntakeTest, MiniAppOrderFingerprintTestCase, MiniAppSchemaInvariantTestCase

### Community 58 - "Consultation"
Cohesion: 0.27
Nodes (18): client_detail(), _clinic_zone(), create_program_task(), create_slots_bulk(), dashboard(), _enqueue_task_reminder(), legacy_admin_appointment_detail(), legacy_admin_appointments() (+10 more)

### Community 60 - "LocalLauncherTestCase"
Cohesion: 0.16
Nodes (3): LocalLauncherTestCase, worker(), WorkerReconnectTestCase

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 294 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **22 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `User` to `habits_api.py`, `AdminUser`, `booking_followup.py`, `test_program_lifecycle.py`, `worker.py`, `booking.py`, `_dsn`, `ServiceRequestIntegrationTest`, `worker.py`, `Service`, `admin.py`, `auth.py`, `Order`, `Consultation`?**
  _High betweenness centrality (0.047) - this node is a cross-community bridge._
- **Are the 72 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 72 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09081081081081081 - nodes in this community are weakly interconnected._
- **Why does `_dsn()` connect `_dsn` to `booking_followup.py`, `test_program_lifecycle.py`, `worker.py`, `main.py`, `browser_intake.py`, `.load`, `ServiceRequestIntegrationTest`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Are the 64 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 64 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.10909090909090909 - nodes in this community are weakly interconnected._