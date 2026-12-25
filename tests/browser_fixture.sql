-- Only for the disposable anar_test_browser database created by run_browser_qa.ps1.
SET client_encoding TO 'UTF8';
-- Fractional amounts exercise the same formatting in the client and admin views.
UPDATE service_versions SET price_cents = 123456
WHERE service_id = (SELECT id FROM services WHERE slug = 'consultation') AND version = 1;

WITH seeded_order AS (
    INSERT INTO orders (id, service_id, service_version, source, payment_state, amount_cents, currency,
                        terms_version, idempotency_key, request_fingerprint)
    SELECT gen_random_uuid(), id, 1, 'manual', 'partial_refund', 123456, 'RUB', 'initial-v1',
           'synthetic-calendar-qa', repeat('a', 64) FROM services WHERE slug = 'consultation'
    RETURNING id
), seeded_payment AS (
    INSERT INTO payment_attempts (id, order_id, idempotence_key, provider_payment_id, status, amount_cents, currency)
    SELECT gen_random_uuid(), id, gen_random_uuid(), 'synthetic-calendar-payment', 'succeeded', 123456, 'RUB'
    FROM seeded_order RETURNING id, order_id
)
INSERT INTO refunds (id, order_id, payment_attempt_id, idempotence_key, provider_refund_id, amount_cents, currency, status)
SELECT gen_random_uuid(), order_id, id, gen_random_uuid(), 'synthetic-calendar-refund', 12345, 'RUB', 'succeeded'
FROM seeded_payment;

INSERT INTO availability_slots (starts_at, ends_at, status)
VALUES (
    (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') + interval '3 days 14 hours') AT TIME ZONE 'Europe/Moscow',
    (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') + interval '3 days 15 hours') AT TIME ZONE 'Europe/Moscow',
    'closed'
);

WITH slot AS (
    INSERT INTO availability_slots (starts_at, ends_at, status)
    VALUES (
        (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') + interval '3 days 16 hours') AT TIME ZONE 'Europe/Moscow',
        (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') + interval '3 days 17 hours') AT TIME ZONE 'Europe/Moscow',
        'closed'
    ) RETURNING id, starts_at, ends_at
), reservation AS (
    INSERT INTO booking_reservations (id, slot_id, starts_at, ends_at, status)
    SELECT gen_random_uuid(), id, starts_at, ends_at, 'canceled' FROM slot RETURNING id
)
INSERT INTO consultations (id, reservation_id, patient_name, status)
SELECT gen_random_uuid(), id, 'Отменённая тестовая запись', 'canceled' FROM reservation;

INSERT INTO availability_slots (starts_at, ends_at, status)
VALUES (
    (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') - interval '1 day' + interval '10 hours') AT TIME ZONE 'Europe/Moscow',
    (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') - interval '1 day' + interval '11 hours') AT TIME ZONE 'Europe/Moscow',
    'closed'
);
WITH slot AS (
    INSERT INTO availability_slots (starts_at, ends_at, status)
    VALUES (
        (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') + interval '4 days 10 hours') AT TIME ZONE 'Europe/Moscow',
        (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') + interval '4 days 11 hours') AT TIME ZONE 'Europe/Moscow',
        'free'
    )
    RETURNING id, starts_at, ends_at
), reservation AS (
    INSERT INTO booking_reservations (id, slot_id, starts_at, ends_at, status)
    SELECT gen_random_uuid(), id, starts_at, ends_at, 'booked' FROM slot
    RETURNING id
)
INSERT INTO consultations (id, reservation_id, patient_name, status)
SELECT gen_random_uuid(), id, 'Тестовый клиент', 'scheduled' FROM reservation;

INSERT INTO availability_slots (starts_at, ends_at, status)
VALUES (
    (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') + interval '3 days 12 hours') AT TIME ZONE 'Europe/Moscow',
    (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') + interval '3 days 13 hours') AT TIME ZONE 'Europe/Moscow',
    'free'
);

-- Independent slots for the Chromium and WebKit booking confirmations.
INSERT INTO availability_slots (starts_at, ends_at, status)
SELECT (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') + interval '5 days' + h * interval '1 hour') AT TIME ZONE 'Europe/Moscow',
       (date_trunc('day', now() AT TIME ZONE 'Europe/Moscow') + interval '5 days' + (h + 1) * interval '1 hour') AT TIME ZONE 'Europe/Moscow',
       'free'
FROM unnest(ARRAY[10, 12]) AS h;
