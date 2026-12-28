# Graph Report - anar  (2026-12-28)

## Corpus Check
- 119 files · ~118,545 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 18 file(s) not represented in the graph (top: .woff2 11, (none) 5, .LICENSE 1)

## Summary
- 1567 nodes · 5708 edges · 70 communities (48 shown, 22 thin omitted)
- Extraction: 90% EXTRACTED · 10% INFERRED · 0% AMBIGUOUS · INFERRED: 588 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `ef6b88cd`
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
- cabinet.py
- dna-loader.js
- login.js
- Anar Telegram Mini App
- Архитектура проекта
- anar
- admin-console.js
- use_mock_telegram_sdk
- Product
- miniapp/migrations/001_initial.sql
- Order
- browser_smoke.cjs
- test_program_lifecycle.py
- auth.py
- Telegram Mini App Anar Suleymanov
- app
- habit-components.js
- LocalLauncherTestCase
- main.py
- browser_playwright.py
- telegram-admin.md
- api.py
- ServiceRequestIntegrationTest
- telegram-shell.js
- AdminUser
- browser_client_navigation.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- AdminServiceEditorIntegrationTest
- HabitPostgresTestCase
- finish_job
- create_app
- test_program_lifecycle.py
- Consultation
- models.py
- backup-postgres.sh
- StartupGuardTest
- startup-guard.js
- generate_slot_candidates
- createLiquidNav
- booking.py
- booking_followup.py
- PostgreSQLDefectIntegrationTestCase
- PaidAccessBrowserTests
- main
- asyncpg
- CalendarBoundsTest
- MiniAppSchemaInvariantTestCase
- browser_intake.py
- LocalResourcesBrowserTest

## God Nodes (most connected - your core abstractions)
1. `User` - 91 edges
2. `AdminUser` - 90 edges
3. `Order` - 72 edges
4. `Program` - 57 edges
5. `execute_job()` - 52 edges
6. `_dsn()` - 49 edges
7. `_owner()` - 48 edges
8. `Service` - 48 edges
9. `ServiceVersion` - 47 edges
10. `Consultation` - 43 edges

## Surprising Connections (you probably didn't know these)
- `Локальные ресурсы интерфейса` --references--> `AssetBundle`  [INFERRED]
  docs/frontend-assets.md → miniapp/assets.py
- `Telegram SDK` --references--> `expand()`  [INFERRED]
  docs/frontend-assets.md → fronted/miniapp/telegram-shell.js
- `ServiceRequestIntegrationTest` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `ScheduleOrderPayload`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/admin.py
- `ProgramLifecycleIntegrationTests` --uses--> `ConsultationStatusPayload`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/admin.py

## Import Cycles
- None detected.

## Communities (70 total, 22 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.07
Nodes (50): ConsultationPaymentPayload, habit_access_conditions(), habit_access_sources(), require_habit_access(), archive_habit(), create_habit(), Frequency, habit_status() (+42 more)

### Community 2 - "app.js"
Cohesion: 0.09
Nodes (67): accompanimentCard(), bindIntakeField(), bindServiceTap(), bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone() (+59 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.19
Nodes (30): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), ensureTelegramAdminSession(), initialize(), loadAppointments() (+22 more)

### Community 6 - "admin.py"
Cohesion: 0.14
Nodes (40): _cancel_consultation(), _cancel_program_reminders(), ChangeRequestStatusPayload, _check_consultation_duration(), create_document(), create_material(), create_program_task(), create_slot() (+32 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "cabinet.py"
Cohesion: 0.15
Nodes (31): require_accompaniment(), require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary() (+23 more)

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
Cohesion: 0.15
Nodes (54): action(), api(), checkField(), clientPicker(), load(), dateTimeInput(), dateTimeToISO(), displayDate() (+46 more)

### Community 16 - "use_mock_telegram_sdk"
Cohesion: 0.06
Nodes (6): ClientNavigationBrowserTests, ClientHapticsBrowserTest, ManagerRequestBrowserTest, ServiceCardsBrowserTest, ServiceDescriptionsBrowserTest, use_mock_telegram_sdk()

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.06
Nodes (64): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+56 more)

### Community 19 - "Order"
Cohesion: 0.15
Nodes (13): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), client_detail(), create_manual_order(), _material_recipient_orders(), _order_data(), update_order_status() (+5 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_program_lifecycle.py"
Cohesion: 0.14
Nodes (6): main(), create_engine(), create_session_factory(), apply_migrations(), migration_files(), MiniAppRenewalFilterTestCase

### Community 22 - "auth.py"
Cohesion: 0.13
Nodes (23): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+15 more)

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 24 - "app"
Cohesion: 0.05
Nodes (44): build, depends_on, env_file, environment, healthcheck, init, networks, ports (+36 more)

### Community 25 - "habit-components.js"
Cohesion: 0.15
Nodes (25): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes() (+17 more)

### Community 26 - "LocalLauncherTestCase"
Cohesion: 0.16
Nodes (3): LocalLauncherTestCase, worker(), WorkerReconnectTestCase

### Community 27 - "main.py"
Cohesion: 0.14
Nodes (12): listen_address(), main(), ManagedServer, run(), serve_components(), main(), _open_app_keyboard(), run_bot() (+4 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.12
Nodes (28): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+20 more)

### Community 30 - "api.py"
Cohesion: 0.10
Nodes (3): AssetBundle, LocalAssetBundleTest, AssetCacheTest

### Community 31 - "ServiceRequestIntegrationTest"
Cohesion: 0.13
Nodes (8): ConsultationStatusPayload, ConsentSelection, CreateOrderPayload, _order_fingerprint(), ConsultationIntakeTest, MiniAppOrderFingerprintTestCase, ServiceRequestIntegrationTest, login()

### Community 32 - "telegram-shell.js"
Cohesion: 0.33
Nodes (8): Telegram SDK, Локальные ресурсы интерфейса, Шрифты, expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "AdminUser"
Cohesion: 0.27
Nodes (17): admin_documents(), admin_materials(), admin_services(), admin_settings(), archive_service(), clients(), consultation_change_requests(), consultation_detail() (+9 more)

### Community 36 - "browser_client_navigation.py"
Cohesion: 0.13
Nodes (3): shutdown_signals(), StaticMiniApp, StaticAdmin

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "admin-habits.js"
Cohesion: 0.21
Nodes (20): addMore(), appendClientCard(), archive(), attachClient(), choose(), clientState(), edit(), fillSummary() (+12 more)

### Community 41 - "habits.js"
Cohesion: 0.42
Nodes (12): archive(), card(), edit(), empty(), flush(), load(), loadStats(), mark() (+4 more)

### Community 42 - "AdminServiceEditorIntegrationTest"
Cohesion: 0.21
Nodes (6): create_service(), ServiceCreatePayload, ServicePayload, update_service(), AdminServiceEditorIntegrationTest, ManagementPostgresTest

### Community 44 - "finish_job"
Cohesion: 0.17
Nodes (4): _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory()

### Community 46 - "create_app"
Cohesion: 0.06
Nodes (10): create_app(), _dotenv_values(), _integer(), main(), MiniAppConfigurationTestCase, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase, signed_init_data() (+2 more)

### Community 47 - "test_program_lifecycle.py"
Cohesion: 0.05
Nodes (68): paid_program_condition(), paid_programs(), OrderStatusPayload, enqueue_job(), BackgroundJob, NotificationDelivery, PauseInterval, Program (+60 more)

### Community 48 - "Consultation"
Cohesion: 0.18
Nodes (16): _clinic_zone(), consultations(), create_slots_bulk(), dashboard(), financials(), legacy_admin_appointment_detail(), legacy_admin_appointments(), _legacy_appointment() (+8 more)

### Community 49 - "models.py"
Cohesion: 0.15
Nodes (21): assign_material(), AdminSession, AppSetting, Base, CheckIn, ConsentAcceptance, ConsentVersion, ConsultationChangeRequest (+13 more)

### Community 51 - "StartupGuardTest"
Cohesion: 0.22
Nodes (3): StartupGuardTest, RepeatBookingTest, TelegramShellTest

### Community 52 - "startup-guard.js"
Cohesion: 0.70
Nodes (4): fail(), ready(), showFailure(), started()

### Community 56 - "createLiquidNav"
Cohesion: 0.16
Nodes (19): compileShader(), createGlassRenderer(), drawBackground(), render(), QUAD, texture(), UNIFORMS, createLiquidNav() (+11 more)

### Community 57 - "booking.py"
Cohesion: 0.21
Nodes (14): availability(), _available_slots_query(), create_order(), get_order(), list_documents(), list_services(), list_slots(), _local_bounds() (+6 more)

### Community 58 - "booking_followup.py"
Cohesion: 0.15
Nodes (11): available_consultation(), BookingActivityPayload, complete_booking_followup(), _enqueue(), manager_request_enabled(), prepare_booking_followup(), record_booking_activity(), _utcnow() (+3 more)

### Community 61 - "PostgreSQLDefectIntegrationTestCase"
Cohesion: 0.16
Nodes (4): _dsn(), HistoryMigrationTest, MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 64 - "asyncpg"
Cohesion: 0.17
Nodes (16): capture(), check_date_recovery(), check_stats_loader(), geometry(), main(), make_context(), run_flow(), telegram_script() (+8 more)

### Community 68 - "browser_intake.py"
Cohesion: 0.29
Nodes (6): database_url(), exercise(), main(), seed(), telegram_script(), verify_row()

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 341 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **22 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `cabinet.py` to `habits_api.py`, `admin.py`, `Order`, `test_program_lifecycle.py`, `auth.py`, `ServiceRequestIntegrationTest`, `AdminUser`, `AdminServiceEditorIntegrationTest`, `test_program_lifecycle.py`, `Consultation`, `models.py`, `booking.py`, `booking_followup.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 58 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 58 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06988934187536401 - nodes in this community are weakly interconnected._
- **Why does `use_mock_telegram_sdk()` connect `use_mock_telegram_sdk` to `browser_playwright.py`, `browser_client_navigation.py`, `asyncpg`, `browser_intake.py`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Are the 68 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 68 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.09181784524250278 - nodes in this community are weakly interconnected._