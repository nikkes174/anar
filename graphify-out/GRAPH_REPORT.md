# Graph Report - anar  (2026-12-28)

## Corpus Check
- 124 files · ~122,105 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 18 file(s) not represented in the graph (top: .woff2 11, (none) 5, .LICENSE 1)

## Summary
- 1623 nodes · 6028 edges · 73 communities (47 shown, 26 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 646 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `7558c048`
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
- use_mock_telegram_sdk
- Product
- miniapp/migrations/001_initial.sql
- assign_material
- browser_smoke.cjs
- test_service_attachment_regressions.py
- auth.py
- Telegram Mini App Anar Suleymanov
- app
- habit-components.js
- ServiceAttachmentRegressionTest
- main.py
- browser_playwright.py
- telegram-admin.md
- api.py
- ServiceRequestIntegrationTest
- telegram-shell.js
- .load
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
- AdminUser
- admin.py
- backup-postgres.sh
- PostgreSQLDefectIntegrationTestCase
- startup-guard.js
- generate_slot_candidates
- createLiquidNav
- Order
- booking_followup.py
- PostgreSQLDefectIntegrationTestCase
- PaidAccessBrowserTests
- main
- asyncpg
- calendar_bounds
- MiniAppSchemaInvariantTestCase
- browser_intake.py
- ClientNavigationBrowserTests
- ClientHapticsBrowserTest
- service_attachments.py
- 014_service_price_attachments.sql

## God Nodes (most connected - your core abstractions)
1. `User` - 96 edges
2. `AdminUser` - 95 edges
3. `Order` - 79 edges
4. `Program` - 63 edges
5. `execute_job()` - 53 edges
6. `Service` - 52 edges
7. `ServiceVersion` - 51 edges
8. `_owner()` - 49 edges
9. `_dsn()` - 49 edges
10. `Base` - 43 edges

## Surprising Connections (you probably didn't know these)
- `Локальные ресурсы интерфейса` --references--> `AssetBundle`  [INFERRED]
  docs/frontend-assets.md → miniapp/assets.py
- `Telegram SDK` --references--> `expand()`  [INFERRED]
  docs/frontend-assets.md → fronted/miniapp/telegram-shell.js
- `ProgramLifecycleIntegrationTests` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py
- `ServiceAttachmentRegressionTest` --uses--> `ServicePayload`  [INFERRED]
  tests/test_service_attachment_regressions.py → miniapp/admin.py

## Import Cycles
- None detected.

## Communities (73 total, 26 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.06
Nodes (51): paid_program_condition(), ConsultationPaymentPayload, habit_access_conditions(), habit_access_sources(), require_habit_access(), archive_habit(), create_habit(), Frequency (+43 more)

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
Cohesion: 0.10
Nodes (31): _cancel_program_reminders(), ChangeRequestStatusPayload, _check_consultation_duration(), create_material(), create_program_task(), create_task_template(), _enqueue_task_reminder(), _flush_booking() (+23 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "User"
Cohesion: 0.15
Nodes (30): paid_programs(), require_accompaniment(), require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress() (+22 more)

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
Cohesion: 0.14
Nodes (56): action(), api(), checkField(), clientPicker(), load(), dateTimeInput(), dateTimeToISO(), displayDate() (+48 more)

### Community 16 - "use_mock_telegram_sdk"
Cohesion: 0.08
Nodes (5): ManagerRequestBrowserTest, ServiceAttachmentBrowserTest, ServiceCardsBrowserTest, ServiceDescriptionsBrowserTest, use_mock_telegram_sdk()

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.06
Nodes (64): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+56 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_service_attachment_regressions.py"
Cohesion: 0.16
Nodes (4): CoreSettings, get_session(), main(), MiniAppRenewalFilterTestCase

### Community 22 - "auth.py"
Cohesion: 0.15
Nodes (26): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+18 more)

### Community 23 - "Telegram Mini App Anar Suleymanov"
Cohesion: 0.17
Nodes (11): Telegram Mini App Anar Suleymanov, Авторизация и доступ, Административная панель, Данные и безопасность, Запись, Интерфейс, Личный кабинет и сопровождение, Назначение (+3 more)

### Community 24 - "app"
Cohesion: 0.05
Nodes (44): build, depends_on, env_file, environment, healthcheck, init, networks, ports (+36 more)

### Community 25 - "habit-components.js"
Cohesion: 0.15
Nodes (25): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes() (+17 more)

### Community 26 - "ServiceAttachmentRegressionTest"
Cohesion: 0.23
Nodes (5): eligible_attachment(), queue_attachment(), queue_consultation_attachment(), _version(), ServiceAttachmentRegressionTest

### Community 27 - "main.py"
Cohesion: 0.08
Nodes (14): listen_address(), main(), ManagedServer, run(), serve_components(), shutdown_signals(), main(), _open_app_keyboard() (+6 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.16
Nodes (22): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+14 more)

### Community 30 - "api.py"
Cohesion: 0.08
Nodes (6): AssetBundle, LocalAssetBundleTest, StartupGuardTest, RepeatBookingTest, AssetCacheTest, TelegramShellTest

### Community 31 - "ServiceRequestIntegrationTest"
Cohesion: 0.14
Nodes (7): ConsentSelection, CreateOrderPayload, _order_fingerprint(), ConsultationIntakeTest, MiniAppOrderFingerprintTestCase, ServiceRequestIntegrationTest, fail()

### Community 32 - "telegram-shell.js"
Cohesion: 0.33
Nodes (8): Telegram SDK, Локальные ресурсы интерфейса, Шрифты, expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - ".load"
Cohesion: 0.14
Nodes (7): _dotenv_values(), _integer(), create_engine(), create_session_factory(), apply_migrations(), migration_files(), MiniAppConfigurationTestCase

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
Cohesion: 0.18
Nodes (12): admin_services(), archive_service(), _check_service_attachment(), create_service(), ServiceCreatePayload, ServicePayload, update_service(), list_services() (+4 more)

### Community 44 - "finish_job"
Cohesion: 0.10
Nodes (7): admin_card_button(), webapp_link(), _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 46 - "create_app"
Cohesion: 0.07
Nodes (4): create_app(), LocalResourcesBrowserTest, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase

### Community 47 - "test_program_lifecycle.py"
Cohesion: 0.07
Nodes (66): CheckInPayload, TaskResultPayload, BackgroundJob, NotificationDelivery, PauseInterval, Program, ProgramHistory, ProgramPeriod (+58 more)

### Community 48 - "AdminUser"
Cohesion: 0.22
Nodes (31): admin_documents(), admin_materials(), admin_settings(), client_detail(), clients(), _clinic_zone(), consultation_change_requests(), consultation_detail() (+23 more)

### Community 49 - "admin.py"
Cohesion: 0.15
Nodes (27): _cancel_consultation(), ConsultationStatusPayload, create_document(), _dialog_url(), DocumentPayload, legacy_admin_cancel(), MoveConsultationPayload, OrderStatusPayload (+19 more)

### Community 52 - "startup-guard.js"
Cohesion: 0.70
Nodes (4): fail(), ready(), showFailure(), started()

### Community 56 - "createLiquidNav"
Cohesion: 0.16
Nodes (19): compileShader(), createGlassRenderer(), drawBackground(), render(), QUAD, texture(), UNIFORMS, createLiquidNav() (+11 more)

### Community 57 - "Order"
Cohesion: 0.14
Nodes (20): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), create_manual_order(), _material_recipient_orders(), _order_data(), update_order_status(), availability() (+12 more)

### Community 58 - "booking_followup.py"
Cohesion: 0.12
Nodes (11): available_consultation(), BookingActivityPayload, complete_booking_followup(), _enqueue(), manager_request_enabled(), prepare_booking_followup(), record_booking_activity(), _utcnow() (+3 more)

### Community 61 - "PostgreSQLDefectIntegrationTestCase"
Cohesion: 0.09
Nodes (9): ConsultationChangePayload, _dsn(), HistoryMigrationTest, MiniAppMigrationHelperTestCase, MiniAppTelegramVerificationTestCase, signed_init_data(), PostgreSQLIntegrationTestCase, login() (+1 more)

### Community 64 - "asyncpg"
Cohesion: 0.16
Nodes (17): main(), capture(), check_date_recovery(), check_stats_loader(), geometry(), main(), make_context(), run_flow() (+9 more)

### Community 65 - "calendar_bounds"
Cohesion: 0.25
Nodes (4): _zone(), calendar_bounds(), clinic_tz(), CalendarBoundsTest

### Community 68 - "browser_intake.py"
Cohesion: 0.27
Nodes (7): database_url(), exercise(), main(), seed(), telegram_script(), verify_row(), telegram_init_data()

### Community 71 - "service_attachments.py"
Cohesion: 0.18
Nodes (9): attachment_filename(), attachment_path(), store_service_attachment(), valid_attachment(), telegram_script(), database_url(), run(), seed() (+1 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 354 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **26 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `use_mock_telegram_sdk()` connect `use_mock_telegram_sdk` to `browser_playwright.py`, `browser_client_navigation.py`, `asyncpg`, `browser_intake.py`, `ClientNavigationBrowserTests`, `ClientHapticsBrowserTest`, `service_attachments.py`?**
  _High betweenness centrality (0.046) - this node is a cross-community bridge._
- **Are the 66 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 66 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06064993564993565 - nodes in this community are weakly interconnected._
- **Why does `User` connect `User` to `habits_api.py`, `assign_material`, `test_service_attachment_regressions.py`, `auth.py`, `ServiceAttachmentRegressionTest`, `ServiceRequestIntegrationTest`, `.load`, `AdminServiceEditorIntegrationTest`, `test_program_lifecycle.py`, `AdminUser`, `admin.py`, `Order`, `booking_followup.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 75 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 75 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.09181784524250278 - nodes in this community are weakly interconnected._