# Graph Report - anar  (2026-12-23)

## Corpus Check
- 38 files · ~42,344 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: (none) 3, .patch 1, .lock 1)

## Summary
- 413 nodes · 1051 edges · 18 communities (16 shown, 2 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 35 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- create_public_app
- open_connection
- admin/routes.py
- AGENTS.md — правила работы Codex в проекте anar
- booking/routes.py
- admin.js
- admin/service.py
- site.js
- createGlassRenderer
- initBookingPage
- Анар · Замена фоновой анимации ДНК
- login.js
- Развёртывание публичного сайта и административной панели
- anar
- test_booking_system.py
- 001_initial.sql
- Product

## God Nodes (most connected - your core abstractions)
1. `open_connection()` - 47 edges
2. `BookingSystemTestCase` - 31 edges
3. `APIError` - 27 edges
4. `create_public_app()` - 27 edges
5. `Settings` - 24 edges
6. `create_admin_app()` - 19 edges
7. `utc_now()` - 19 edges
8. `create_appointment()` - 16 edges
9. `json_error()` - 15 edges
10. `require_admin()` - 15 edges

## Surprising Connections (you probably didn't know these)
- `_zone()` --uses--> `Settings`  [INFERRED]
  backend/admin/routes.py → config.py
- `book_appointment()` --uses--> `Settings`  [INFERRED]
  backend/booking/routes.py → config.py
- `booking_availability()` --uses--> `Settings`  [INFERRED]
  backend/booking/routes.py → config.py
- `booking_config()` --uses--> `Settings`  [INFERRED]
  backend/booking/routes.py → config.py
- `booking_slots()` --uses--> `Settings`  [INFERRED]
  backend/booking/routes.py → config.py

## Import Cycles
- None detected.

## Communities (18 total, 2 thin omitted)

### Community 0 - "create_public_app"
Cohesion: 0.08
Nodes (21): create_admin_app(), admin_home(), admin_login_page(), api_error(), http_error(), internal_error(), not_found(), request_too_large() (+13 more)

### Community 1 - "open_connection"
Cohesion: 0.17
Nodes (3): BookingSystemTestCase, book_now(), submit()

### Community 2 - "admin/routes.py"
Cohesion: 0.16
Nodes (26): create_admin_session(), find_admin_session(), login_csrf_token(), revoke_admin_session(), token_hash(), valid_login_csrf(), add_slot(), add_slots_bulk() (+18 more)

### Community 3 - "AGENTS.md — правила работы Codex в проекте anar"
Cohesion: 0.05
Nodes (40): 10. Безопасность и персональные данные, 11. API и согласованность компонентов, 12. Стратегия тестирования, 13. Защита от повторных регрессий, 14. Работа в Windows и экономия контекста, 15. Запрещённые действия без прямого запроса, 16. Формат итогового ответа, 17. OpenSpec для существенных изменений (+32 more)

### Community 4 - "booking/routes.py"
Cohesion: 0.13
Nodes (24): book_appointment(), booking_availability(), booking_config(), booking_slots(), _rate_limit(), available_dates(), available_slots(), CancelledAppointmentRequest (+16 more)

### Community 5 - "admin.js"
Cohesion: 0.16
Nodes (33): addDays(), api(), clearSlotError(), dateLabel(), dateParts(), initialize(), loadAppointments(), loadDashboard() (+25 more)

### Community 6 - "admin/service.py"
Cohesion: 0.21
Nodes (20): appointment_detail(), _appointment_item(), _appointment_select(), cancel_appointment(), _conflicts(), create_slots(), dashboard(), delete_slot() (+12 more)

### Community 7 - "site.js"
Cohesion: 0.12
Nodes (16): aboutPage(), faq(), home(), initDnaBackground(), layout(), paint(), point(), rails() (+8 more)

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

### Community 15 - "test_booking_system.py"
Cohesion: 0.07
Nodes (13): _enable_wal_when_unlocked(), migrate_database(), _statements(), _dotenv_values(), _integer(), _port(), _proxy_cidrs(), Settings (+5 more)

### Community 16 - "001_initial.sql"
Cohesion: 0.35
Nodes (10): admin_sessions, admin_users, appointment_slots, appointments, idx_admin_sessions_expires_at, idx_appointment_slots_starts_at, idx_appointments_slot, idx_appointments_status_created (+2 more)

### Community 17 - "Product"
Cohesion: 0.18
Nodes (10): Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product, Product Principles (+2 more)

## Knowledge Gaps
- **1 isolated node(s):** `anar`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 117 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `open_connection()` connect `admin/service.py` to `create_public_app`, `open_connection`, `admin/routes.py`, `booking/routes.py`, `test_booking_system.py`?**
  _High betweenness centrality (0.063) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `APIError` (e.g. with `create_admin_app()` and `create_public_app()`) actually correct?**
  _`APIError` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `anar` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `create_public_app` be split into smaller, more focused modules?**
  _Cohesion score 0.07575757575757576 - nodes in this community are weakly interconnected._
- **Why does `create_public_app()` connect `create_public_app` to `open_connection`, `admin/routes.py`, `test_booking_system.py`?**
  _High betweenness centrality (0.043) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `create_public_app()` (e.g. with `APIError` and `Settings`) actually correct?**
  _`create_public_app()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `AGENTS.md — правила работы Codex в проекте anar` be split into smaller, more focused modules?**
  _Cohesion score 0.04878048780487805 - nodes in this community are weakly interconnected._