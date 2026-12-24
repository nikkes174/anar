# Graph Report - anar  (2026-12-24)

## Corpus Check
- 60 files · ~67,431 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 2, .lock 1)

## Summary
- 889 nodes · 2837 edges · 44 communities (30 shown, 14 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 62 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `bed5c9ec`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- initDnaBackground
- RetryableTelegramError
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
- CoreSettings
- browser_smoke.cjs
- test_miniapp_core.py
- .test_checks_database_then_migrates_and_stops_components
- Техническое задание — Telegram Mini App Anar Suleymanov
- admin-schedule.js
- _FakeWorkerSession
- worker.py
- bot.py
- browser_playwright.py
- telegram-admin.md
- generate_slot_candidates
- test_telegram_shell.py
- telegram-shell.js
- _dsn
- .load
- PostgreSQLDefectIntegrationTestCase
- admin-controls.js
- signed_init_data
- mobile-shell.md
- payments.py
- backup-postgres.sh
- test_miniapp_core.py

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 64 edges
2. `_owner()` - 53 edges
3. `_dsn()` - 38 edges
4. `CoreSettings` - 37 edges
5. `User` - 35 edges
6. `Base` - 35 edges
7. `_audit()` - 34 edges
8. `create_app()` - 30 edges
9. `_utcnow()` - 29 edges
10. `enqueue_job()` - 26 edges

## Surprising Connections (you probably didn't know these)
- `PostgreSQLAdminNotificationIntegrationTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_postgres_admin_notifications.py → miniapp/config.py
- `PostgreSQLIntegrationTestCase` --uses--> `ConsultationChangePayload`  [INFERRED]
  tests/test_postgres_integration.py → miniapp/cabinet.py
- `PostgreSQLDefectIntegrationTestCase` --uses--> `AdminUser`  [INFERRED]
  tests/test_postgres_defect_integration.py → miniapp/models.py
- `AssetCacheTest` --uses--> `AssetBundle`  [INFERRED]
  tests/test_schedule_assets.py → miniapp/assets.py
- `run()` --calls--> `create_app()`  [EXTRACTED]
  main.py → miniapp/api.py

## Import Cycles
- None detected.

## Communities (44 total, 14 thin omitted)

### Community 0 - "initDnaBackground"
Cohesion: 0.29
Nodes (8): initDnaBackground(), layout(), paint(), point(), rails(), render(), sync(), tick()

### Community 2 - "app.js"
Cohesion: 0.21
Nodes (39): button(), checkPayment(), createCheckoutForm(), dateValue(), formatDate(), formatDateTime(), formatMoney(), header() (+31 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.12
Nodes (15): 10. Команды разработки, 11. Завершение, 17. OpenSpec для существенных изменений, 18. Impeccable и установленные субагенты, 1. Назначение проекта, 2. Технологический стек, 3. Текущая архитектура, 4. Общие правила (+7 more)

### Community 5 - "admin.js"
Cohesion: 0.19
Nodes (25): addDays(), api(), dateLabel(), dateParts(), initialize(), loadAppointments(), loadDashboard(), loadSchedule() (+17 more)

### Community 6 - "admin.py"
Cohesion: 0.11
Nodes (81): admin_documents(), admin_materials(), admin_programs(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log() (+73 more)

### Community 7 - "План самостоятельного Telegram Mini App"
Cohesion: 0.33
Nodes (5): Выполнение, Ограничения и сохранность, План самостоятельного Telegram Mini App, Проверки, требующие окружения, Этапы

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
Cohesion: 0.25
Nodes (36): action(), api(), checkField(), dateTimeInput(), dateTimeToISO(), displayDate(), displayDateTime(), ensureServices() (+28 more)

### Community 16 - "cabinet.py"
Cohesion: 0.06
Nodes (65): require_cabinet(), availability(), _available_slots_query(), ConsentSelection, create_order(), CreateOrderPayload, get_order(), list_documents() (+57 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.08
Nodes (51): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+43 more)

### Community 19 - "CoreSettings"
Cohesion: 0.20
Nodes (5): main(), CoreSettings, apply_migrations(), main(), MiniAppRenewalFilterTestCase

### Community 20 - "browser_smoke.cjs"
Cohesion: 0.12
Nodes (9): chrome, crypto, fields, fs, initData, os, path, profile (+1 more)

### Community 21 - "test_miniapp_core.py"
Cohesion: 0.08
Nodes (4): AssetBundle, WorkerReconnectTestCase, MiniAppSchemaInvariantTestCase, AssetCacheTest

### Community 23 - "Техническое задание — Telegram Mini App Anar Suleymanov"
Cohesion: 0.06
Nodes (30): 10. Административная панель, 11. Кастомный воркер фоновых задач, 12. Финансовые показатели и аналитика, 13. Минимальная модель данных, 14. Безопасность и обработка данных, 15. Приёмочные сценарии, 16. Что передать по завершении разработки, 1. Цель проекта (+22 more)

### Community 24 - "admin-schedule.js"
Cohesion: 0.38
Nodes (8): busy(), calculate(), changed(), open(), render(), renderDates(), renderPreview(), renderTimes()

### Community 25 - "_FakeWorkerSession"
Cohesion: 0.11
Nodes (6): _AsyncTransaction, _FakeWorkerSession, MiniAppPaymentIdempotencyTestCase, MiniAppWorkerClaimTestCase, factory(), MiniAppWorkerFinishTestCase

### Community 26 - "worker.py"
Cohesion: 0.31
Nodes (11): NotificationDelivery, claim_job(), execute_job(), expire_due_programs(), finish_job(), _notification_text(), _reservation_expire(), run_worker() (+3 more)

### Community 27 - "bot.py"
Cohesion: 0.20
Nodes (6): main(), run(), main(), _open_app_keyboard(), run_bot(), main()

### Community 28 - "browser_playwright.py"
Cohesion: 0.17
Nodes (18): auth_failure(), browser_without_telegram(), client_calendar(), console_forms(), db_rows(), geometry(), guard_environment(), interact() (+10 more)

### Community 32 - "telegram-shell.js"
Cohesion: 0.73
Nodes (5): expand(), positive(), setPixels(), updateInsets(), updateViewport()

### Community 35 - "_dsn"
Cohesion: 0.17
Nodes (5): create_engine(), create_session_factory(), _dsn(), PostgreSQLAdminNotificationIntegrationTestCase, PostgreSQLIntegrationTestCase

### Community 36 - ".load"
Cohesion: 0.27
Nodes (3): _dotenv_values(), _integer(), MiniAppConfigurationTestCase

### Community 38 - "admin-controls.js"
Cohesion: 0.53
Nodes (4): confirmAction(), openCalendar(), openDialog(), renderCalendar()

### Community 39 - "signed_init_data"
Cohesion: 0.33
Nodes (3): MiniAppTelegramVerificationTestCase, signed_init_data(), login()

### Community 48 - "payments.py"
Cohesion: 0.10
Nodes (25): enqueue_job(), Consultation, PaymentAttempt, Refund, _amount_cents(), _attempt_payload(), create_payment(), _format_amount() (+17 more)

### Community 52 - "test_miniapp_core.py"
Cohesion: 0.11
Nodes (27): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+19 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 198 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **14 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CoreSettings` connect `CoreSettings` to `create_app`, `test_miniapp_core.py`, `worker.py`, `bot.py`, `_dsn`, `.load`, `PostgreSQLDefectIntegrationTestCase`, `payments.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Are the 9 inferred relationships involving `CoreSettings` (e.g. with `main()` and `main()`) actually correct?**
  _`CoreSettings` has 9 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `create_app` to `CoreSettings`, `test_miniapp_core.py`, `bot.py`, `_dsn`, `.load`, `signed_init_data`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Should `admin.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10661175932280943 - nodes in this community are weakly interconnected._
- **Why does `User` connect `cabinet.py` to `admin.py`, `worker.py`, `payments.py`, `test_miniapp_core.py`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._