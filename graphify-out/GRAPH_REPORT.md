# Graph Report - anar  (2026-12-27)

## Corpus Check
- 108 files · ~110,210 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 18 file(s) not represented in the graph (top: .woff2 11, (none) 5, .LICENSE 1)

## Summary
- 1449 nodes · 5256 edges · 63 communities (44 shown, 19 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 594 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `68d49093`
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
- BookingFollowupTests
- browser_smoke.cjs
- test_program_lifecycle.py
- program_admin.py
- Telegram Mini App Anar Suleymanov
- app
- habit-components.js
- clinic_tz
- main.py
- browser_playwright.py
- telegram-admin.md
- api.py
- booking.py
- telegram-shell.js
- ProgramLifecycleIntegrationTests
- browser_intake.py
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- _dsn
- HabitPostgresTestCase
- finish_job
- ClientNavigationBrowserTests
- create_app
- worker.py
- auth.py
- models.py
- backup-postgres.sh
- startup-guard.js
- MiniAppSchemaInvariantTestCase
- createLiquidNav
- Program
- .load
- program_browser_playwright.py
- main
- browser_client_navigation.py
- playwright_sync_api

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
10. `create_app()` - 41 edges

## Surprising Connections (you probably didn't know these)
- `Локальные ресурсы интерфейса` --references--> `AssetBundle`  [INFERRED]
  docs/frontend-assets.md → miniapp/assets.py
- `Telegram SDK` --references--> `expand()`  [INFERRED]
  docs/frontend-assets.md → fronted/miniapp/telegram-shell.js
- `BookingFollowupTests` --uses--> `BackgroundJob`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py
- `BookingFollowupTests` --uses--> `Consultation`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py
- `BookingFollowupTests` --uses--> `Order`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py

## Import Cycles
- None detected.

## Communities (63 total, 19 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.09
Nodes (46): require_accompaniment(), archive_habit(), create_habit(), Frequency, habit_status(), habit_view(), is_active(), is_scheduled() (+38 more)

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
Cohesion: 0.07
Nodes (100): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), admin_documents(), admin_materials(), admin_services(), admin_settings(), archive_service() (+92 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "test_program_lifecycle.py"
Cohesion: 0.16
Nodes (31): require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary(), cabinet_tasks() (+23 more)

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
Nodes (16): capture(), check_date_recovery(), check_stats_loader(), geometry(), main(), make_context(), run_flow(), telegram_script() (+8 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.06
Nodes (64): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+56 more)

### Community 19 - "BookingFollowupTests"
Cohesion: 0.18
Nodes (9): available_consultation(), BookingActivityPayload, complete_booking_followup(), _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), BookingFollowup (+1 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_program_lifecycle.py"
Cohesion: 0.14
Nodes (8): main(), CoreSettings, apply_migrations(), main(), migration_files(), HistoryMigrationTest, CalendarBoundsTest, MiniAppRenewalFilterTestCase

### Community 22 - "program_admin.py"
Cohesion: 0.23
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

### Community 27 - "main.py"
Cohesion: 0.08
Nodes (15): listen_address(), main(), ManagedServer, run(), serve_components(), shutdown_signals(), main(), _open_app_keyboard() (+7 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.15
Nodes (22): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+14 more)

### Community 30 - "api.py"
Cohesion: 0.07
Nodes (8): AssetBundle, generate_slot_candidates(), LocalAssetBundleTest, StartupGuardTest, RepeatBookingTest, AssetCacheTest, ScheduleCandidatesTest, TelegramShellTest

### Community 31 - "booking.py"
Cohesion: 0.08
Nodes (22): availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order(), list_documents(), list_services() (+14 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.33
Nodes (8): Telegram SDK, Локальные ресурсы интерфейса, Шрифты, expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "ProgramLifecycleIntegrationTests"
Cohesion: 0.19
Nodes (6): extend_program(), ExtendProgramPayload, PeriodPaymentPayload, update_period_payment(), ProgramLifecycleIntegrationTests, events()

### Community 36 - "browser_intake.py"
Cohesion: 0.25
Nodes (8): database_url(), exercise(), main(), seed(), telegram_script(), verify_row(), telegram_init_data(), telegram_script()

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
Cohesion: 0.09
Nodes (8): _dsn(), MiniAppMigrationHelperTestCase, MiniAppTelegramVerificationTestCase, signed_init_data(), PostgreSQLDefectIntegrationTestCase, PostgreSQLIntegrationTestCase, login(), login()

### Community 44 - "finish_job"
Cohesion: 0.14
Nodes (6): finish_job(), _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 46 - "create_app"
Cohesion: 0.07
Nodes (4): create_app(), LocalResourcesBrowserTest, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase

### Community 47 - "worker.py"
Cohesion: 0.14
Nodes (21): BackgroundJob, NotificationDelivery, ProgramRenewalRequest, admin_card_button(), client_webapp_markup(), webapp_link(), clinic_zone(), claim_job() (+13 more)

### Community 48 - "auth.py"
Cohesion: 0.15
Nodes (25): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+17 more)

### Community 49 - "models.py"
Cohesion: 0.12
Nodes (5): paid_program_condition(), paid_programs(), enqueue_job(), ConsentAcceptance, RefundEvent

### Community 52 - "startup-guard.js"
Cohesion: 0.70
Nodes (4): fail(), ready(), showFailure(), started()

### Community 56 - "createLiquidNav"
Cohesion: 0.16
Nodes (18): compileShader(), createGlassRenderer(), drawBackground(), render(), QUAD, texture(), UNIFORMS, createLiquidNav() (+10 more)

### Community 57 - "Program"
Cohesion: 0.26
Nodes (17): Program, ProgramPeriod, activate(), cancel_scheduled_jobs(), complete(), confirmed_period(), current_period(), cycle_period() (+9 more)

### Community 58 - ".load"
Cohesion: 0.17
Nodes (5): _dotenv_values(), _integer(), create_engine(), create_session_factory(), MiniAppConfigurationTestCase

### Community 62 - "program_browser_playwright.py"
Cohesion: 0.33
Nodes (4): database_url(), run(), seed(), verify()

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 307 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `habits_api.py` to `admin.py`, `test_program_lifecycle.py`, `BookingFollowupTests`, `test_program_lifecycle.py`, `program_admin.py`, `booking.py`, `ProgramLifecycleIntegrationTests`, `worker.py`, `auth.py`, `models.py`, `Program`, `.load`?**
  _High betweenness centrality (0.036) - this node is a cross-community bridge._
- **Are the 72 inferred relationships involving `AdminUser` (e.g. with `admin_documents()` and `admin_materials()`) actually correct?**
  _`AdminUser` has 72 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09368421052631579 - nodes in this community are weakly interconnected._
- **Why does `AssetBundle` connect `api.py` to `telegram-shell.js`, `create_app`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 64 inferred relationships involving `User` (e.g. with `assign_material()` and `client_detail()`) actually correct?**
  _`User` has 64 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.10673903211216644 - nodes in this community are weakly interconnected._