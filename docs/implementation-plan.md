# План реализации Telegram Mini App v2

## Текущее состояние

- [x] Проверены ветка и исходное состояние: `mini_app`; ТЗ `docs/telegram-miniapp-v2.md` было единственным пользовательским незакоммиченным файлом.
- [x] Прочитано ТЗ v2 целиком и изучен проектный `AGENTS.md`.
- [x] Архитектура изучена через Graphify и адресное чтение исходников.
- [x] Запущена базовая проверка: `uv run python -m unittest discover -s tests` — 23 теста прошли.
- [x] Определены переиспользуемые компоненты: публичный сайт `fronted/`, его бело-фиолетовые токены/типографика в `fronted/styles.css`, booking calendar UI в `fronted/assets/booking/`, админ-интерфейс в `admin_frontend/`, проверенная логика текущей записи в `backend/booking/`, миграционный каркас SQLite и регрессионные тесты.
- [x] Найдена фактическая анимация ДНК: `initDnaBackground()` в `fronted/site.js` рисует canvas-мотивы, учитывает движение указателя, видимость, мобильный FPS и `prefers-reduced-motion`; её реализация будет переиспользована, а не заменена имитацией.

## Этапы

### 1. Спецификация и архитектурные границы

- [x] Создать русскоязычный OpenSpec change с proposal, спецификациями, design и задачами по ТЗ.
- [x] Разместить Mini App API, bot, PostgreSQL и worker в отдельных модулях/процессах; сохранить существующие страницы и Flask-приложения.
- [x] Подключить legacy booking/admin API к одному PostgreSQL календарю через Flask gateway; добавить явный SQLite импорт.
- [x] Зафиксировать конфигурационные границы: секреты и production credentials только через окружение; тестовые интеграции — синтетические.

### 2. PostgreSQL core и SQL-миграции

- [x] Добавить FastAPI, SQLAlchemy 2.x и PostgreSQL driver через `uv`; определить async session и модели.
- [x] Реализовать SQL migration runner с advisory lock, checksum и `schema_migrations`; runtime не применяет `create_all()`.
- [x] Создать модели/ограничения/индексы для пользователей, сессий, согласий, услуг, заказов, оплат/возвратов, прав, слотов/резервов, консультаций/истории, программ, задач, материалов, очереди, уведомлений и audit log.
- [x] Добавить read-only SQLite importer с dry-run, повторным запуском и backup инструкцией.
- [x] Добавить проверки migration state/checksum и импорта SQLite на синтетической БД; локальный запуск against PostgreSQL остаётся отдельной проверкой, так как Docker daemon недоступен.

### 3. Авторизация, каталог, заказы и общий календарь

- [x] Проверять Telegram `initData` на сервере, ограничивать срок/повторное использование и создавать серверную сессию по Telegram user ID.
- [x] Реализовать каталог, версионированные условия, актуальные документы/согласия и серверный snapshot цены.
- [x] Реализовать доступные слоты и атомарную idempotent резервацию при оформлении заказа.
- [x] Добавить PostgreSQL exclusion constraint для активных и пересекающихся броней.
- [x] Подключить существующие Flask booking/admin операции к общему API без изменения HTML/CSS сайта.
- [x] Проверять владельца, cabinet/accompaniment grant, публикацию материала и доступ к PDF на каждом protected route.

### 4. ЮKassa и финансовый жизненный цикл

- [x] Реализовать YooKassa client с timeout, сохранённым idempotence key, серверной суммой и metadata.
- [x] Реализовать проверку текущего provider state для платежей и возвратов, идемпотентные event rows, сверку и `return_url` status flow.
- [x] Реализовать grant issuance, полный/частичный refund и late-payment согласование без второй брони.
- [x] Добавить mock HTTP tests для платежа/возврата и проверок суммы/key; не использовать production credentials.

### 5. Кастомный worker и Telegram bot

- [x] Реализовать отдельный worker с PostgreSQL queue, `SKIP LOCKED`, bounded lease, stale reclaim, backoff и dedupe.
- [x] Добавить проверку резервов, оплат/возвратов, напоминания о встречах/программах/задачах и обработку pause/resume.
- [x] Добавить delivery tracking и fail-closed поведение для неопределённой доставки; уведомления не содержат пациентских сведений.
- [x] Реализовать aiogram `/start`, Web App button/menu и нейтральные уведомления.
- [x] Проверить lease claim/finish/backoff, идемпотентность платежей/возвратов и YooKassa payload через тестовые doubles; живой PostgreSQL/Telegram/YooKassa restart сценарий остаётся непроверенным без сервисов и credentials.

### 6. Кабинет клиента и сопровождение

- [x] Реализовать кабинет API для услуг/записей, статусов заказа, профиля, задач, чек-инов и прогресса.
- [x] Реализовать периоды сопровождения, календарные сроки, pause history, snapshots шаблонов, задачи и защищённые материалы.
- [x] Не запускать период автоматически оплатой; сохранять snapshot шаблона в созданных задачах; частичный возврат не отзывает права автоматически.
- [x] Реализовать серверные проверки доступа до/после оплаты, срока/паузы программы и изоляции клиента; интеграционные проверки против PostgreSQL ещё ожидают тестового сервиса.

### 7. Административная панель и аналитика

- [x] Реализовать admin sessions/owner role, login CSRF/rate limit и серверную проверку всех write routes.
- [x] Добавить admin APIs для overview, клиентов/заявок/консультаций, расписания, услуг, сопровождения, материалов, платежей/возвратов, настроек, audit log и финансов/CSV.
- [x] Блокировать административную ручную установку оплаченного статуса без подтверждения провайдера; записывать значимые ручные действия и экспорты в audit log.
- [x] Добавить CSV без медицинских сведений и серверную проверку owner role для admin API; live авторизационный сценарий против PostgreSQL ещё не запускался.

### 8. Mini App frontend и визуальная преемственность

- [x] Добавить отдельный mobile-first frontend на существующих HTML/CSS/JS, палитре и типографике сайта.
- [x] Подключить фактический canvas renderer ДНК сайта и сохранить `pointer-events`, reduced-motion, safe-area и анимацию на всех экранах Mini App.
- [x] Реализовать вход из Telegram, услуги, календарь, заказ, оплату/ожидание, кабинет, задачи, чек-ин, профиль, материалы и переход к продлению; закрытые данные защищены на API.
- [x] Проверить экран входа на 390×844 и широком размере, а также открыть существующую главную страницу; Telegram-authenticated flow требует Telegram и PostgreSQL окружение.

### 9. Развёртывание, документация и приёмка

- [x] Добавить Docker Compose для API, bot, worker, PostgreSQL, Flask public/admin, Caddy и PostgreSQL backup; health checks и отдельный migration service.
- [x] Обновить `.env.example` и руководство запуска/импорта/backup, BotFather, HTTPS и YooKassa test mode без реальных секретов.
- [x] Добавить синтетические unit/API tests для auth, платежей, доступов, worker lease, importer, migration state и YooKassa; PostgreSQL concurrency acceptance cases остаются к запуску в тестовом окружении.
- [x] После этапов запускались относящиеся тесты; ниже зафиксированы текущие результаты.
- [ ] Завершить полный runtime acceptance и браузерную проверку авторизованной админки/Mini App в тестовом PostgreSQL окружении; Graphify, OpenSpec, JS и главная страница сайта уже проверены.

## Выполнение

| Этап | Статус | Проверка |
|---|---|---|
| Анализ текущего проекта и ТЗ | Выполнен | Graphify queries и чтение связанных модулей; базовый unittest: 23/23 |
| Спецификация и границы | Выполнен | `openspec validate telegram-miniapp-v2 --strict` |
| PostgreSQL core, API и интеграции | Реализованы; общий unittest: 66/66 | Migration/overlap/transaction runtime tests требуют PostgreSQL; Docker daemon сейчас недоступен |
| YooKassa, worker, bot, admin API и Flask gateways | Реализованы; unittest 66/66 | Live provider/bot credentials не предоставлены; PostgreSQL недоступен без Docker daemon |
| Mini App и анимация | Frontend и кабинет реализованы; фирменная DNA canvas анимация подключена | Проверены экран входа на 390×844 и широком экране; Telegram-authenticated flow требует тестовой среды |
| Административная web console | Разделы клиентов, заказов, консультаций, услуг, сопровождения, материалов, платежей, настроек, аналитики и журнала добавлены | JS и owner/CSRF API проверки прошли; браузерная проверка авторизованных данных требует PostgreSQL |
| Развёртывание и приёмка | Compose config, OpenAPI и синтаксис проверены | Нельзя выполнить контейнерный запуск, платежи ЮKassa, конкуренцию брони и рестарт worker без тестового окружения |

## Зафиксированные проверки

- `uv run python -m unittest discover -s tests` — 66/66 passed; в том числе 5 mock-тестов gateway и admin auth/CSRF (запуск через временный `UV_CACHE_DIR`, потому что системный uv cache недоступен для записи).
- `uv run python -c "from miniapp.api import app; ..."` — OpenAPI построен, 73 paths, включая program review/settings.
- `docker compose --env-file .env.example config --quiet` — успешно; запуск контейнеров не состоялся, Docker Desktop daemon недоступен.
- `git diff --check` — успешно, только предупреждения Git о нормализации CRLF.
- Impeccable `doctor --json` не нашёл drift; Graphify hook и Impeccable hooks сохранены. Скриншотный CLI на Windows не смог открыть локальную вкладку, поэтому responsive review выполнен через браузер Codex.
- Детектор Impeccable показал предупреждения о существующих marquee/палитре сайта; основное оформление не менялось. Дополнительная проверка кода админки не изменила дизайн существующей панели.
- `graphify update .` — 1136 узлов, 3370 связей; `openspec validate telegram-miniapp-v2 --strict` — успешно.
