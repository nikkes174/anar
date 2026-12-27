# Graph Report - anar  (2026-12-27)

## Corpus Check
- 117 files · ~115,398 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 18 file(s) not represented in the graph (top: .woff2 11, (none) 5, .LICENSE 1)

## Summary
- 1532 nodes · 5481 edges · 68 communities (44 shown, 24 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 353 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `03527c89`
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
- worker.py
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
- _dsn
- use_mock_telegram_sdk
- admin-controls.js
- admin-habits.js
- mobile-shell.md
- habits.js
- ClientNavigationBrowserTests
- HabitPostgresTestCase
- finish_job
- create_app
- ProgramLifecycleIntegrationTests
- hashlib
- test_program_lifecycle.py
- backup-postgres.sh
- StartupGuardTest
- startup-guard.js
- program_admin.py
- createLiquidNav
- booking.py
- booking_followup.py
- accompaniment_access.py
- ClientHapticsBrowserTest
- main
- asyncpg
- MiniAppAccessGateTestCase
- PaidAccessBrowserTests
- MiniAppSchemaInvariantTestCase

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
- `BookingFollowupTests` --uses--> `BackgroundJob`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py
- `BookingFollowupTests` --uses--> `Consultation`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py
- `BookingFollowupTests` --uses--> `Order`  [INFERRED]
  tests/test_booking_followup.py → miniapp/models.py

## Import Cycles
- None detected.

## Communities (68 total, 24 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 1 - "habits_api.py"
Cohesion: 0.07
Nodes (50): ConsultationPaymentPayload, habit_access_conditions(), habit_access_sources(), require_habit_access(), archive_habit(), create_habit(), Frequency, habit_status() (+42 more)

### Community 2 - "app.js"
Cohesion: 0.10
Nodes (64): accompanimentCard(), bindIntakeField(), bookingConfirmation(), button(), createCheckoutForm(), dateValue(), displayTimezone(), formatDate() (+56 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.19
Nodes (30): addDays(), api(), compactSchedule(), dateLabel(), dateParts(), ensureTelegramAdminSession(), initialize(), loadAppointments() (+22 more)

### Community 6 - "admin.py"
Cohesion: 0.06
Nodes (90): admin_documents(), admin_materials(), admin_services(), admin_settings(), archive_service(), assign_material(), _cancel_consultation(), _cancel_program_reminders() (+82 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

### Community 9 - "cabinet.py"
Cohesion: 0.18
Nodes (29): require_accompaniment(), require_cabinet(), _appointments(), cabinet_appointments(), cabinet_materials(), cabinet_orders(), cabinet_progress(), cabinet_summary() (+21 more)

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

### Community 16 - "worker.py"
Cohesion: 0.15
Nodes (20): BackgroundJob, NotificationDelivery, admin_card_button(), client_webapp_markup(), webapp_link(), clinic_zone(), claim_job(), _client_chat_markup() (+12 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.06
Nodes (64): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+56 more)

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 22 - "auth.py"
Cohesion: 0.13
Nodes (24): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+16 more)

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
Cohesion: 0.11
Nodes (12): listen_address(), main(), ManagedServer, run(), serve_components(), shutdown_signals(), main(), _open_app_keyboard() (+4 more)

### Community 28 - "browser_playwright.py"
Cohesion: 0.14
Nodes (24): admin_calendar(), auth_failure(), browser_without_telegram(), calendar_screenshot(), client_calendar(), console_forms(), count_reservations(), db_rows() (+16 more)

### Community 30 - "api.py"
Cohesion: 0.12
Nodes (3): AssetBundle, LocalAssetBundleTest, AssetCacheTest

### Community 31 - "ServiceRequestIntegrationTest"
Cohesion: 0.13
Nodes (9): ConsentSelection, CreateOrderPayload, _order_fingerprint(), AppSetting, ConsultationIntakeTest, MiniAppOrderFingerprintTestCase, ServiceRequestIntegrationTest, login() (+1 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.33
Nodes (8): Telegram SDK, Локальные ресурсы интерфейса, Шрифты, expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "_dsn"
Cohesion: 0.07
Nodes (15): _integer(), create_engine(), create_session_factory(), apply_migrations(), _dsn(), main(), migration_files(), run_worker() (+7 more)

### Community 36 - "use_mock_telegram_sdk"
Cohesion: 0.10
Nodes (8): StaticMiniApp, ServiceCardsBrowserTest, ServiceDescriptionsBrowserTest, use_mock_telegram_sdk(), database_url(), run(), seed(), verify()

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
Cohesion: 0.14
Nodes (6): finish_job(), _AsyncTransaction, _FakeWorkerSession, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 46 - "create_app"
Cohesion: 0.06
Nodes (4): create_app(), LocalResourcesBrowserTest, MiniAppHealthTestCase, MiniAppRetiredPaymentRoutesTestCase

### Community 47 - "ProgramLifecycleIntegrationTests"
Cohesion: 0.12
Nodes (21): ProgramHistory, add_period(), extend_program(), ExtendProgramPayload, finish_program(), locked_program(), owner(), pause_program() (+13 more)

### Community 48 - "hashlib"
Cohesion: 0.60
Nodes (3): main(), check_password_hash(), generate_password_hash()

### Community 49 - "test_program_lifecycle.py"
Cohesion: 0.12
Nodes (25): ensure_pending_program(), grant_order_access(), unfinished_accompaniment_order(), AccessGrant, Base, BookingReservation, CheckIn, ConsentAcceptance (+17 more)

### Community 51 - "StartupGuardTest"
Cohesion: 0.22
Nodes (3): StartupGuardTest, RepeatBookingTest, TelegramShellTest

### Community 52 - "startup-guard.js"
Cohesion: 0.70
Nodes (4): fail(), ready(), showFailure(), started()

### Community 53 - "program_admin.py"
Cohesion: 0.23
Nodes (20): PauseInterval, Program, ProgramPeriod, TaskInstance, admin_programs(), activate(), cancel_scheduled_jobs(), complete() (+12 more)

### Community 56 - "createLiquidNav"
Cohesion: 0.16
Nodes (18): compileShader(), createGlassRenderer(), drawBackground(), render(), QUAD, texture(), UNIFORMS, createLiquidNav() (+10 more)

### Community 57 - "booking.py"
Cohesion: 0.17
Nodes (14): availability(), _available_slots_query(), create_order(), get_order(), list_documents(), list_services(), list_slots(), _local_bounds() (+6 more)

### Community 58 - "booking_followup.py"
Cohesion: 0.16
Nodes (9): available_consultation(), complete_booking_followup(), _enqueue(), prepare_booking_followup(), record_booking_activity(), _utcnow(), get_session(), enqueue_job() (+1 more)

### Community 64 - "asyncpg"
Cohesion: 0.11
Nodes (22): database_url(), exercise(), main(), seed(), telegram_script(), verify_row(), capture(), check_date_recovery() (+14 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 327 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **24 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `cabinet.py` to `habits_api.py`, `admin.py`, `worker.py`, `booking_followup.py`, `test_program_lifecycle.py`, `auth.py`, `ServiceRequestIntegrationTest`, `_dsn`, `test_program_lifecycle.py`, `program_admin.py`, `booking.py`, `booking_followup.py`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Are the 13 inferred relationships involving `AdminUser` (e.g. with `add_period()` and `admin_programs()`) actually correct?**
  _`AdminUser` has 13 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `habits_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07323883161512028 - nodes in this community are weakly interconnected._
- **Why does `AssetBundle` connect `api.py` to `telegram-shell.js`, `create_app`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Are the 25 inferred relationships involving `User` (e.g. with `prepare_booking_followup()` and `record_booking_activity()`) actually correct?**
  _`User` has 25 INFERRED edges - model-reasoned connections that need verification._
- **Should `app.js` be split into smaller, more focused modules?**
  _Cohesion score 0.10491659350307288 - nodes in this community are weakly interconnected._