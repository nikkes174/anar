# Graph Report - anar  (2026-12-28)

## Corpus Check
- 126 files · ~122,724 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 18 file(s) not represented in the graph (top: .woff2 11, (none) 5, .LICENSE 1)

## Summary
- 1637 nodes · 6089 edges · 72 communities (43 shown, 29 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 652 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `5947e5bf`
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
- ManagerRequestBrowserTest
- Product
- miniapp/migrations/001_initial.sql
- browser_local_resources.py
- browser_smoke.cjs
- test_program_lifecycle.py
- auth.py
- Telegram Mini App Anar Suleymanov
- app
- habit-components.js
- ServiceAttachmentRegressionTest
- main.py
- browser_playwright.py
- telegram-admin.md
- api.py
- booking.py
- telegram-shell.js
- StartupGuardTest
- browser_client_navigation.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- ServiceCardsBrowserTest
- HabitPostgresTestCase
- finish_job
- .load
- test_program_lifecycle.py
- ServiceAttachmentBrowserTest
- ServiceDescriptionsBrowserTest
- backup-postgres.sh
- _dsn
- startup-guard.js
- generate_slot_candidates
- createLiquidNav
- MiniAppRenewalFilterTestCase
- booking_followup.py
- PaidAccessBrowserTests
- main
- asyncpg
- test_miniapp_core.py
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
5. `Service` - 54 edges
6. `ServiceVersion` - 53 edges
7. `execute_job()` - 53 edges
8. `_dsn()` - 51 edges
9. `_owner()` - 49 edges
10. `CoreSettings` - 44 edges

## Surprising Connections (you probably didn't know these)
- `Локальные ресурсы интерфейса` --references--> `AssetBundle`  [INFERRED]
  docs/frontend-assets.md → miniapp/assets.py
- `Telegram SDK` --references--> `expand()`  [INFERRED]
  docs/frontend-assets.md → fronted/miniapp/telegram-shell.js
- `ProgramLifecycleIntegrationTests` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_program_lifecycle.py → miniapp/admin.py
- `ServiceRequestIntegrationTest` --uses--> `OrderStatusPayload`  [INFERRED]
  tests/test_service_requests.py → miniapp/admin.py
- `AdminServiceEditorIntegrationTest` --uses--> `ServicePayload`  [INFERRED]
  tests/test_admin_service_editor.py → miniapp/admin.py

## Import Cycles
- None detected.

## Communities (72 total, 29 thin omitted)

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
Cohesion: 0.06
Nodes (114): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), admin_documents(), admin_materials(), admin_services(), admin_settings(), archive_service() (+106 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "User"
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
Cohesion: 0.14
Nodes (56): action(), api(), checkField(), clientPicker(), load(), dateTimeInput(), dateTimeToISO(), displayDate() (+48 more)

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
Cohesion: 0.18
Nodes (3): create_engine(), create_session_factory(), apply_migrations()

### Community 22 - "auth.py"
Cohesion: 0.14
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

### Community 26 - "ServiceAttachmentRegressionTest"
Cohesion: 0.15
Nodes (10): ServiceCreatePayload, ServicePayload, eligible_attachment(), queue_attachment(), queue_consultation_attachment(), queue_program_attachment(), _version(), ServiceAttachmentRegressionTest (+2 more)

### Community 27 - "main.py"
Cohesion: 0.08
Nodes (16): listen_address(), main(), ManagedServer, run(), serve_components(), shutdown_signals(), main(), _open_app_keyboard() (+8 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.16
Nodes (22): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+14 more)

### Community 30 - "api.py"
Cohesion: 0.12
Nodes (3): AssetBundle, LocalAssetBundleTest, AssetCacheTest

### Community 31 - "booking.py"
Cohesion: 0.06
Nodes (23): availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order(), list_documents(), list_services() (+15 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.33
Nodes (8): Telegram SDK, Локальные ресурсы интерфейса, Шрифты, expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "StartupGuardTest"
Cohesion: 0.22
Nodes (3): StartupGuardTest, RepeatBookingTest, TelegramShellTest

### Community 36 - "browser_client_navigation.py"
Cohesion: 0.17
Nodes (3): StaticMiniApp, StaticAdmin, use_mock_telegram_sdk()

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "admin-habits.js"
Cohesion: 0.21
Nodes (20): addMore(), appendClientCard(), archive(), attachClient(), choose(), clientState(), edit(), fillSummary() (+12 more)

### Community 41 - "habits.js"
Cohesion: 0.42
Nodes (12): archive(), card(), edit(), empty(), flush(), load(), loadStats(), mark() (+4 more)

### Community 44 - "finish_job"
Cohesion: 0.13
Nodes (5): _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 46 - ".load"
Cohesion: 0.07
Nodes (9): create_app(), _dotenv_values(), _integer(), main(), MiniAppConfigurationTestCase, MiniAppRetiredPaymentRoutesTestCase, signed_init_data(), PostgreSQLIntegrationTestCase (+1 more)

### Community 47 - "test_program_lifecycle.py"
Cohesion: 0.06
Nodes (66): paid_program_condition(), paid_programs(), BackgroundJob, NotificationDelivery, PauseInterval, Program, ProgramHistory, ProgramPeriod (+58 more)

### Community 51 - "_dsn"
Cohesion: 0.16
Nodes (5): _dsn(), migration_files(), HistoryMigrationTest, MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 52 - "startup-guard.js"
Cohesion: 0.70
Nodes (4): fail(), ready(), showFailure(), started()

### Community 56 - "createLiquidNav"
Cohesion: 0.16
Nodes (19): compileShader(), createGlassRenderer(), drawBackground(), render(), QUAD, texture(), UNIFORMS, createLiquidNav() (+11 more)

### Community 58 - "booking_followup.py"
Cohesion: 0.15
Nodes (11): available_consultation(), BookingActivityPayload, complete_booking_followup(), _enqueue(), manager_request_enabled(), prepare_booking_followup(), record_booking_activity(), _utcnow() (+3 more)

### Community 64 - "asyncpg"
Cohesion: 0.18
Nodes (16): capture(), check_date_recovery(), check_stats_loader(), geometry(), main(), make_context(), run_flow(), telegram_script() (+8 more)

### Community 67 - "test_miniapp_core.py"
Cohesion: 0.11
Nodes (5): main(), check_password_hash(), generate_password_hash(), MiniAppHealthTestCase, MiniAppSchemaInvariantTestCase

### Community 68 - "browser_intake.py"
Cohesion: 0.23
Nodes (8): database_url(), exercise(), main(), seed(), telegram_script(), verify_row(), telegram_init_data(), telegram_script()

### Community 71 - "service_attachments.py"
Cohesion: 0.21
Nodes (8): attachment_filename(), attachment_path(), store_service_attachment(), valid_attachment(), database_url(), run(), seed(), verify()

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 359 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **29 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `use_mock_telegram_sdk()` connect `browser_client_navigation.py` to `ManagerRequestBrowserTest`, `browser_playwright.py`, `ServiceCardsBrowserTest`, `ServiceAttachmentBrowserTest`, `ServiceDescriptionsBrowserTest`, `asyncpg`, `browser_intake.py`, `ClientNavigationBrowserTests`, `ClientHapticsBrowserTest`, `service_attachments.py`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._
- **Are the 66 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 66 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06811881188118812 - nodes in this community are weakly interconnected._
- **Why does `User` connect `User` to `habits_api.py`, `admin.py`, `test_program_lifecycle.py`, `auth.py`, `ServiceAttachmentRegressionTest`, `booking.py`, `test_program_lifecycle.py`, `booking_followup.py`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Are the 75 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 75 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.09181784524250278 - nodes in this community are weakly interconnected._