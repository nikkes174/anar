# Graph Report - anar  (2026-12-28)

## Corpus Check
- 117 files · ~117,196 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 18 file(s) not represented in the graph (top: .woff2 11, (none) 5, .LICENSE 1)

## Summary
- 1547 nodes · 5511 edges · 70 communities (45 shown, 25 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 357 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `92290acc`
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
- booking_followup.py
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
- browser_playwright.py
- browser_client_navigation.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- ClientNavigationBrowserTests
- HabitPostgresTestCase
- finish_job
- create_app
- test_program_lifecycle.py
- clinic_tz
- models.py
- backup-postgres.sh
- StartupGuardTest
- startup-guard.js
- enqueue_job
- createLiquidNav
- booking.py
- booking_followup.py
- PostgreSQLDefectIntegrationTestCase
- ClientHapticsBrowserTest
- main
- asyncpg
- MiniAppAccessGateTestCase
- program_browser_playwright.py
- MiniAppSchemaInvariantTestCase
- browser_intake.py
- LocalResourcesBrowserTest

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 90 edges
2. `User` - 76 edges
3. `Order` - 53 edges
4. `execute_job()` - 52 edges
5. `Program` - 48 edges
6. `_owner()` - 48 edges
7. `_dsn()` - 48 edges
8. `ProgramLifecycleIntegrationTests` - 42 edges
9. `Base` - 42 edges
10. `CoreSettings` - 41 edges

## Surprising Connections (you probably didn't know these)
- `Локальные ресурсы интерфейса` --references--> `AssetBundle`  [INFERRED]
  docs/frontend-assets.md → miniapp/assets.py
- `Telegram SDK` --references--> `expand()`  [INFERRED]
  docs/frontend-assets.md → fronted/miniapp/telegram-shell.js
- `AdminServiceEditorIntegrationTest` --uses--> `AccessGrant`  [INFERRED]
  tests/test_admin_service_editor.py → miniapp/models.py
- `AdminServiceEditorIntegrationTest` --uses--> `Service`  [INFERRED]
  tests/test_admin_service_editor.py → miniapp/models.py
- `BookingFollowupTests` --uses--> `Service`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py

## Import Cycles
- None detected.

## Communities (70 total, 25 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.08
Nodes (47): require_habit_access(), archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled() (+39 more)

### Community 2 - "app.js"
Cohesion: 0.09
Nodes (66): accompanimentCard(), bindIntakeField(), bindServiceTap(), bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone() (+58 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.19
Nodes (30): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), ensureTelegramAdminSession(), initialize(), loadAppointments() (+22 more)

### Community 6 - "admin.py"
Cohesion: 0.06
Nodes (91): admin_documents(), admin_materials(), admin_services(), admin_settings(), archive_service(), assign_material(), _cancel_consultation(), _cancel_program_reminders() (+83 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "cabinet.py"
Cohesion: 0.21
Nodes (27): require_accompaniment(), require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary() (+19 more)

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
Cohesion: 0.12
Nodes (3): ServiceCardsBrowserTest, ServiceDescriptionsBrowserTest, use_mock_telegram_sdk()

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
Cohesion: 0.15
Nodes (6): main(), CoreSettings, apply_migrations(), main(), migration_files(), MiniAppRenewalFilterTestCase

### Community 22 - "auth.py"
Cohesion: 0.11
Nodes (27): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+19 more)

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
Cohesion: 0.15
Nodes (12): listen_address(), main(), ManagedServer, run(), serve_components(), shutdown_signals(), main(), _open_app_keyboard() (+4 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.25
Nodes (14): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), console_forms(), geometry(), interact(), navigate_section() (+6 more)

### Community 30 - "api.py"
Cohesion: 0.11
Nodes (3): AssetBundle, LocalAssetBundleTest, AssetCacheTest

### Community 31 - "ServiceRequestIntegrationTest"
Cohesion: 0.14
Nodes (8): ConsentSelection, CreateOrderPayload, _order_fingerprint(), AppSetting, ConsultationIntakeTest, MiniAppOrderFingerprintTestCase, ServiceRequestIntegrationTest, login()

### Community 32 - "telegram-shell.js"
Cohesion: 0.33
Nodes (8): Telegram SDK, Локальные ресурсы интерфейса, Шрифты, expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "browser_playwright.py"
Cohesion: 0.19
Nodes (10): client_calendar(), count_reservations(), db_rows(), guard_environment(), main(), normalized_money(), reservation_count(), rows_at() (+2 more)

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

### Community 46 - "create_app"
Cohesion: 0.06
Nodes (12): create_app(), ConsultationChangePayload, _dotenv_values(), _integer(), create_engine(), create_session_factory(), MiniAppConfigurationTestCase, MiniAppHealthTestCase (+4 more)

### Community 47 - "test_program_lifecycle.py"
Cohesion: 0.05
Nodes (70): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), paid_program_condition(), paid_programs(), CheckInPayload, TaskResultPayload, BackgroundJob (+62 more)

### Community 49 - "models.py"
Cohesion: 0.15
Nodes (18): AccessGrant, Base, BookingReservation, CheckIn, ConsentAcceptance, ConsentVersion, Consultation, ConsultationChangeRequest (+10 more)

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
Cohesion: 0.19
Nodes (13): availability(), _available_slots_query(), create_order(), get_order(), list_documents(), list_services(), list_slots(), _local_bounds() (+5 more)

### Community 58 - "booking_followup.py"
Cohesion: 0.19
Nodes (10): available_consultation(), BookingActivityPayload, complete_booking_followup(), _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), get_session() (+2 more)

### Community 61 - "PostgreSQLDefectIntegrationTestCase"
Cohesion: 0.18
Nodes (4): _dsn(), HistoryMigrationTest, MiniAppMigrationHelperTestCase, PostgreSQLDefectIntegrationTestCase

### Community 64 - "asyncpg"
Cohesion: 0.18
Nodes (16): capture(), check_date_recovery(), check_stats_loader(), geometry(), main(), make_context(), run_flow(), telegram_script() (+8 more)

### Community 66 - "program_browser_playwright.py"
Cohesion: 0.46
Nodes (4): database_url(), run(), seed(), verify()

### Community 68 - "browser_intake.py"
Cohesion: 0.31
Nodes (6): database_url(), exercise(), main(), seed(), telegram_script(), verify_row()

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 334 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **25 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `cabinet.py` to `habits_api.py`, `admin.py`, `booking_followup.py`, `test_program_lifecycle.py`, `auth.py`, `ServiceRequestIntegrationTest`, `create_app`, `test_program_lifecycle.py`, `models.py`, `booking.py`, `booking_followup.py`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Are the 13 inferred relationships involving `AdminUser` (e.g. with `add_period()` and `admin_programs()`) actually correct?**
  _`AdminUser` has 13 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07890137328339576 - nodes in this community are weakly interconnected._
- **Why does `AdminUser` connect `admin.py` to `habits_api.py`, `test_program_lifecycle.py`, `auth.py`, `ServiceRequestIntegrationTest`, `create_app`, `test_program_lifecycle.py`, `models.py`, `PostgreSQLDefectIntegrationTestCase`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Are the 25 inferred relationships involving `User` (e.g. with `prepare_booking_followup()` and `record_booking_activity()`) actually correct?**
  _`User` has 25 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.09360730593607305 - nodes in this community are weakly interconnected._