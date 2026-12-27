# Graph Report - anar  (2026-12-27)

## Corpus Check
- 110 files · ~112,233 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 18 file(s) not represented in the graph (top: .woff2 11, (none) 5, .LICENSE 1)

## Summary
- 1481 nodes · 5280 edges · 66 communities (45 shown, 21 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 367 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `61eb2aa2`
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
- test_program_lifecycle.py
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
- program_admin.py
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
- ProgramLifecycleIntegrationTests
- asyncpg
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- ClientNavigationBrowserTests
- HabitPostgresTestCase
- finish_job
- paid_programs
- create_app
- worker.py
- auth.py
- models.py
- backup-postgres.sh
- StartupGuardTest
- startup-guard.js
- MiniAppSchemaInvariantTestCase
- createLiquidNav
- Program
- create_app
- signed_init_data
- enqueue_job
- hashlib
- main
- StaticMiniApp
- PaidAccessBrowserTests

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 88 edges
2. `User` - 74 edges
3. `execute_job()` - 52 edges
4. `Order` - 50 edges
5. `_dsn()` - 48 edges
6. `_owner()` - 47 edges
7. `Program` - 46 edges
8. `ProgramLifecycleIntegrationTests` - 42 edges
9. `Base` - 42 edges
10. `create_app()` - 41 edges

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

## Communities (66 total, 21 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.09
Nodes (47): require_accompaniment(), archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled() (+39 more)

### Community 2 - "app.js"
Cohesion: 0.11
Nodes (63): accompanimentCard(), bindIntakeField(), bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone(), formatDate() (+55 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.19
Nodes (30): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), ensureTelegramAdminSession(), initialize(), loadAppointments() (+22 more)

### Community 6 - "admin.py"
Cohesion: 0.06
Nodes (89): admin_documents(), admin_materials(), admin_services(), admin_settings(), archive_service(), assign_material(), _cancel_consultation(), _cancel_program_reminders() (+81 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "test_program_lifecycle.py"
Cohesion: 0.11
Nodes (33): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+25 more)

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

### Community 16 - "habit_browser_playwright.py"
Cohesion: 0.12
Nodes (17): use_mock_telegram_sdk(), capture(), check_date_recovery(), check_stats_loader(), geometry(), main(), make_context(), run_flow() (+9 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.06
Nodes (64): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+56 more)

### Community 19 - "booking_followup.py"
Cohesion: 0.14
Nodes (10): available_consultation(), BookingActivityPayload, complete_booking_followup(), _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), get_session() (+2 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 22 - "program_admin.py"
Cohesion: 0.21
Nodes (18): PauseInterval, ProgramHistory, add_period(), admin_programs(), finish_program(), locked_program(), owner(), pause_program() (+10 more)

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
Nodes (12): listen_address(), main(), ManagedServer, run(), serve_components(), shutdown_signals(), main(), _open_app_keyboard() (+4 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.15
Nodes (22): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+14 more)

### Community 30 - "api.py"
Cohesion: 0.10
Nodes (3): AssetBundle, LocalAssetBundleTest, AssetCacheTest

### Community 31 - "ServiceRequestIntegrationTest"
Cohesion: 0.08
Nodes (19): availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, list_documents(), list_services(), list_slots() (+11 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.33
Nodes (8): Telegram SDK, Локальные ресурсы интерфейса, Шрифты, expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "ProgramLifecycleIntegrationTests"
Cohesion: 0.19
Nodes (6): extend_program(), ExtendProgramPayload, PeriodPaymentPayload, update_period_payment(), ProgramLifecycleIntegrationTests, events()

### Community 36 - "asyncpg"
Cohesion: 0.19
Nodes (12): database_url(), exercise(), main(), seed(), telegram_script(), verify_row(), telegram_init_data(), telegram_script() (+4 more)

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
Cohesion: 0.08
Nodes (13): _dotenv_values(), _integer(), create_engine(), create_session_factory(), apply_migrations(), _dsn(), main(), migration_files() (+5 more)

### Community 47 - "worker.py"
Cohesion: 0.15
Nodes (21): BackgroundJob, NotificationDelivery, admin_card_button(), client_webapp_markup(), webapp_link(), clinic_zone(), claim_job(), _client_chat_markup() (+13 more)

### Community 48 - "auth.py"
Cohesion: 0.17
Nodes (23): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+15 more)

### Community 49 - "models.py"
Cohesion: 0.13
Nodes (23): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), get_order(), _order_payload(), AccessGrant, Base, CheckIn (+15 more)

### Community 51 - "StartupGuardTest"
Cohesion: 0.22
Nodes (3): StartupGuardTest, RepeatBookingTest, TelegramShellTest

### Community 52 - "startup-guard.js"
Cohesion: 0.70
Nodes (4): fail(), ready(), showFailure(), started()

### Community 56 - "createLiquidNav"
Cohesion: 0.16
Nodes (18): compileShader(), createGlassRenderer(), drawBackground(), render(), QUAD, texture(), UNIFORMS, createLiquidNav() (+10 more)

### Community 57 - "Program"
Cohesion: 0.27
Nodes (16): ProgramPeriod, TaskInstance, activate(), cancel_scheduled_jobs(), complete(), confirmed_period(), current_period(), cycle_period() (+8 more)

### Community 58 - "create_app"
Cohesion: 0.07
Nodes (4): create_app(), LocalResourcesBrowserTest, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase

### Community 60 - "signed_init_data"
Cohesion: 0.25
Nodes (4): MiniAppTelegramVerificationTestCase, signed_init_data(), login(), login()

### Community 62 - "hashlib"
Cohesion: 0.60
Nodes (3): main(), check_password_hash(), generate_password_hash()

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 310 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **21 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `habits_api.py` to `admin.py`, `test_program_lifecycle.py`, `booking_followup.py`, `test_program_lifecycle.py`, `program_admin.py`, `ServiceRequestIntegrationTest`, `create_app`, `worker.py`, `auth.py`, `models.py`, `Program`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Are the 18 inferred relationships involving `AdminUser` (e.g. with `admin_me()` and `current_admin()`) actually correct?**
  _`AdminUser` has 18 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08519793459552495 - nodes in this community are weakly interconnected._
- **Why does `AdminUser` connect `admin.py` to `habits_api.py`, `test_program_lifecycle.py`, `program_admin.py`, `ServiceRequestIntegrationTest`, `ProgramLifecycleIntegrationTests`, `create_app`, `worker.py`, `auth.py`, `models.py`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._
- **Are the 31 inferred relationships involving `User` (e.g. with `current_client()` and `logout()`) actually correct?**
  _`User` has 31 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.10673903211216644 - nodes in this community are weakly interconnected._