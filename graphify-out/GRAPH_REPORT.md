# Graph Report - anar  (2026-12-23)

## Corpus Check
- 67 files · ~82,234 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: (none) 6, .patch 1, .lock 1)

## Summary
- 1136 nodes · 3370 edges · 56 communities (49 shown, 7 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 134 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- create_public_app
- open_connection
- app.js
- AGENTS.md — правила работы Codex в проекте anar
- admin/routes.py
- admin.js
- admin.py
- site.js
- createGlassRenderer
- initBookingPage
- Анар · Замена фоновой анимации ДНК
- login.js
- Развёртывание публичного сайта и административной панели
- anar
- admin-console.js
- 001_initial.sql
- Product
- miniapp/migrations/001_initial.sql
- verify_telegram_init_data
- miniapp/auth.py
- admin/service.py
- worker.py
- Техническое задание — Telegram Mini App Anar Suleymanov
- hashlib
- execute_job
- payments.py
- booking/service.py
- database.py
- test_miniapp_core.py
- import_legacy.py
- bot.py
- miniapp/config.py
- path
- services
- public
- Settings
- api
- migrate
- caddy
- db
- MiniAppPaymentIdempotencyTestCase
- admin
- import-legacy
- healthcheck
- bot
- worker
- Развёртывание Mini App v2
- booking.py
- backup-postgres.sh
- legacy_booking.py
- models.py
- config.py
- enqueue_job
- MiniAppPaymentHelperTestCase

## God Nodes (most connected - your core abstractions)
1. `AdminUser` - 59 edges
2. `_owner()` - 51 edges
3. `open_connection()` - 47 edges
4. `CoreSettings` - 37 edges
5. `Base` - 34 edges
6. `User` - 33 edges
7. `create_public_app()` - 33 edges
8. `_audit()` - 33 edges
9. `BookingSystemTestCase` - 31 edges
10. `_utcnow()` - 27 edges

## Surprising Connections (you probably didn't know these)
- `Текущее состояние` --references--> `initDnaBackground()`  [INFERRED]
  docs/implementation-plan.md → fronted/site.js
- `BookingSystemTestCase` --uses--> `Settings`  [INFERRED]
  tests/test_booking_system.py → config.py
- `MiniAppConfigurationTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_miniapp_core.py → miniapp/config.py
- `MiniAppHealthTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_miniapp_core.py → miniapp/config.py
- `MiniAppPaymentIdempotencyTestCase` --uses--> `CoreSettings`  [INFERRED]
  tests/test_miniapp_core.py → miniapp/config.py

## Import Cycles
- None detected.

## Communities (56 total, 7 thin omitted)

### Community 0 - "create_public_app"
Cohesion: 0.06
Nodes (25): create_admin_app(), admin_home(), admin_login_page(), api_error(), has_core_admin_session(), http_error(), internal_error(), not_found() (+17 more)

### Community 1 - "open_connection"
Cohesion: 0.15
Nodes (5): open_connection(), BookingSystemTestCase, book_now(), delayed_call(), submit()

### Community 2 - "app.js"
Cohesion: 0.21
Nodes (36): button(), checkPayment(), createCheckoutForm(), dateValue(), formatDate(), formatDateTime(), formatMoney(), header() (+28 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.05
Nodes (40): 10. Безопасность и персональные данные, 11. API и согласованность компонентов, 12. Стратегия тестирования, 13. Защита от повторных регрессий, 14. Работа в Windows и экономия контекста, 15. Запрещённые действия без прямого запроса, 16. Формат итогового ответа, 17. OpenSpec для существенных изменений (+32 more)

### Community 4 - "admin/routes.py"
Cohesion: 0.16
Nodes (27): create_admin_session(), find_admin_session(), login_csrf_token(), revoke_admin_session(), token_hash(), valid_login_csrf(), add_slot(), add_slots_bulk() (+19 more)

### Community 5 - "admin.js"
Cohesion: 0.16
Nodes (33): addDays(), api(), clearSlotError(), dateLabel(), dateParts(), initialize(), loadAppointments(), loadDashboard() (+25 more)

### Community 6 - "admin.py"
Cohesion: 0.11
Nodes (77): admin_documents(), admin_materials(), admin_programs(), admin_services(), admin_settings(), assign_material(), _audit(), audit_log() (+69 more)

### Community 7 - "site.js"
Cohesion: 0.06
Nodes (30): 1. Спецификация и архитектурные границы, 2. PostgreSQL core и SQL-миграции, 3. Авторизация, каталог, заказы и общий календарь, 4. ЮKassa и финансовый жизненный цикл, 5. Кастомный worker и Telegram bot, 6. Кабинет клиента и сопровождение, 7. Административная панель и аналитика, 8. Mini App frontend и визуальная преемственность (+22 more)

### Community 8 - "createGlassRenderer"
Cohesion: 0.17
Nodes (18): compileShader(), createGlassRenderer(), contextLost(), destroy(), render(), setPointer(), uploadLayers(), opaqueSurface() (+10 more)

### Community 9 - "initBookingPage"
Cohesion: 0.35
Nodes (13): initBookingPage(), applyConfig(), clinicToday(), dateText(), initialize(), loadMonth(), monthBounds(), moveMonth() (+5 more)

### Community 10 - "Анар · Замена фоновой анимации ДНК"
Cohesion: 0.33
Nodes (5): fronted/site.js, fronted/styles.css, Анар · Замена фоновой анимации ДНК, Как применить, Проверки перед сдачей

### Community 11 - "login.js"
Cohesion: 0.40
Nodes (3): errorMessage, form, submitButton

### Community 12 - "Развёртывание публичного сайта и административной панели"
Cohesion: 0.40
Nodes (4): Production на одном VPS, SQLite и резервные копии, Локальная настройка, Развёртывание публичного сайта и административной панели

### Community 15 - "admin-console.js"
Cohesion: 0.25
Nodes (34): action(), api(), checkField(), dateTimeInput(), dateTimeToISO(), displayDate(), displayDateTime(), ensureServices() (+26 more)

### Community 16 - "001_initial.sql"
Cohesion: 0.35
Nodes (10): admin_sessions, admin_users, appointment_slots, appointments, idx_admin_sessions_expires_at, idx_appointment_slots_starts_at, idx_appointments_slot, idx_appointments_status_created (+2 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

### Community 18 - "miniapp/migrations/001_initial.sql"
Cohesion: 0.10
Nodes (46): access_grants, admin_sessions, admin_users, app_settings, audit_log, availability_slots, background_jobs, booking_reservations (+38 more)

### Community 19 - "verify_telegram_init_data"
Cohesion: 0.35
Nodes (4): TelegramIdentity, verify_telegram_init_data(), MiniAppTelegramVerificationTestCase, signed_init_data()

### Community 20 - "miniapp/auth.py"
Cohesion: 0.09
Nodes (45): _access_state(), admin_csrf(), _admin_csrf_hash(), admin_me(), AdminLoginPayload, authenticate_telegram(), current_admin(), current_client() (+37 more)

### Community 21 - "admin/service.py"
Cohesion: 0.19
Nodes (21): appointment_detail(), _appointment_item(), _appointment_select(), cancel_appointment(), _conflicts(), create_slots(), dashboard(), delete_slot() (+13 more)

### Community 22 - "worker.py"
Cohesion: 0.24
Nodes (3): create_engine(), create_session_factory(), get_session()

### Community 23 - "Техническое задание — Telegram Mini App Anar Suleymanov"
Cohesion: 0.06
Nodes (30): 10. Административная панель, 11. Кастомный воркер фоновых задач, 12. Финансовые показатели и аналитика, 13. Минимальная модель данных, 14. Безопасность и обработка данных, 15. Приёмочные сценарии, 16. Что передать по завершении разработки, 1. Цель проекта (+22 more)

### Community 24 - "hashlib"
Cohesion: 0.20
Nodes (8): main(), CoreSettings, main(), apply_migrations(), _dsn(), main(), migration_files(), MiniAppMigrationHelperTestCase

### Community 25 - "execute_job"
Cohesion: 0.12
Nodes (11): claim_job(), execute_job(), finish_job(), _notification_text(), _reservation_expire(), _send_notification(), _utcnow(), _FakeWorkerSession (+3 more)

### Community 26 - "payments.py"
Cohesion: 0.14
Nodes (22): AccessGrant, Consultation, Order, PaymentAttempt, Program, _amount_cents(), _attempt_payload(), create_payment() (+14 more)

### Community 27 - "booking/service.py"
Cohesion: 0.16
Nodes (16): book_appointment(), available_dates(), available_slots(), CancelledAppointmentRequest, create_appointment(), _fingerprint(), parse_idempotency(), PolicyVersionChanged (+8 more)

### Community 28 - "database.py"
Cohesion: 0.11
Nodes (7): _enable_wal_when_unlocked(), migrate_database(), _statements(), connect(), enable_wal(), main(), main()

### Community 29 - "test_miniapp_core.py"
Cohesion: 0.22
Nodes (5): ConsentSelection, CreateOrderPayload, _order_fingerprint(), MiniAppOrderFingerprintTestCase, MiniAppSchemaInvariantTestCase

### Community 30 - "import_legacy.py"
Cohesion: 0.21
Nodes (4): import_legacy(), _read_source(), _utc(), MiniAppLegacyImporterTestCase

### Community 31 - "bot.py"
Cohesion: 0.21
Nodes (5): main(), _open_app_keyboard(), run_bot(), main(), run_worker()

### Community 32 - "miniapp/config.py"
Cohesion: 0.15
Nodes (4): create_app(), _integer(), MiniAppConfigurationTestCase, MiniAppHealthTestCase

### Community 33 - "path"
Cohesion: 0.21
Nodes (13): env_file, entrypoint, env_file, image, networks, restart, volumes, path (+5 more)

### Community 34 - "services"
Cohesion: 0.18
Nodes (10): driver, networks, internal, services, volumes, caddy_config, caddy_data, postgres_backups (+2 more)

### Community 35 - "public"
Cohesion: 0.18
Nodes (11): condition, depends_on, api, build, command, depends_on, networks, restart (+3 more)

### Community 36 - "Settings"
Cohesion: 0.22
Nodes (7): booking_availability(), booking_config(), booking_slots(), _rate_limit(), parse_date(), Settings, _valid_domain()

### Community 37 - "api"
Cohesion: 0.20
Nodes (10): build, command, depends_on, networks, restart, volumes, migrate, depends_on (+2 more)

### Community 38 - "migrate"
Cohesion: 0.20
Nodes (10): depends_on, condition, db, build, command, depends_on, env_file, networks (+2 more)

### Community 39 - "caddy"
Cohesion: 0.20
Nodes (10): depends_on, environment, image, networks, ports, restart, volumes, ADMIN_DOMAIN (+2 more)

### Community 40 - "db"
Cohesion: 0.22
Nodes (9): environment, image, networks, restart, volumes, POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER (+1 more)

### Community 42 - "admin"
Cohesion: 0.29
Nodes (7): build, command, env_file, networks, restart, volumes, admin

### Community 43 - "import-legacy"
Cohesion: 0.29
Nodes (7): build, command, networks, profiles, restart, volumes, import-legacy

### Community 44 - "healthcheck"
Cohesion: 0.53
Nodes (6): healthcheck, healthcheck, interval, retries, test, timeout

### Community 45 - "bot"
Cohesion: 0.33
Nodes (6): build, command, env_file, networks, restart, bot

### Community 46 - "worker"
Cohesion: 0.33
Nodes (6): worker, build, command, networks, restart, volumes

### Community 47 - "Развёртывание Mini App v2"
Cohesion: 0.33
Nodes (5): Команды проверки и обновления, Конфигурация, Первый запуск, Процессы и резервные копии, Развёртывание Mini App v2

### Community 48 - "booking.py"
Cohesion: 0.20
Nodes (15): availability(), _available_slots_query(), create_order(), get_order(), list_documents(), list_services(), list_slots(), _local_bounds() (+7 more)

### Community 51 - "legacy_booking.py"
Cohesion: 0.23
Nodes (15): _available(), booking_availability(), booking_config(), booking_slots(), _bounds(), _configured(), create_site_appointment(), _rate_limit() (+7 more)

### Community 52 - "models.py"
Cohesion: 0.21
Nodes (14): AppSetting, AuditLog, BackgroundJob, Base, ConsentAcceptance, NotificationDelivery, PauseInterval, PaymentEvent (+6 more)

### Community 53 - "config.py"
Cohesion: 0.28
Nodes (4): _dotenv_values(), _integer(), _port(), _proxy_cidrs()

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 275 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **7 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `open_connection()` connect `open_connection` to `admin/routes.py`, `admin/service.py`, `booking/service.py`, `database.py`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Are the 19 inferred relationships involving `CoreSettings` (e.g. with `create_app()` and `main()`) actually correct?**
  _`CoreSettings` has 19 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `create_public_app` be split into smaller, more focused modules?**
  _Cohesion score 0.0649895178197065 - nodes in this community are weakly interconnected._
- **Why does `CoreSettings` connect `hashlib` to `miniapp/auth.py`, `worker.py`, `execute_job`, `payments.py`, `test_miniapp_core.py`, `bot.py`, `miniapp/config.py`, `MiniAppPaymentIdempotencyTestCase`, `legacy_booking.py`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.04878048780487805 - nodes in this community are weakly interconnected._
- **Why does `create_public_app()` connect `create_public_app` to `open_connection`, `admin/routes.py`, `database.py`, `Settings`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._