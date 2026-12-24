-- Only for the disposable anar_test_browser database created by run_browser_qa.ps1.
SET client_encoding TO 'UTF8';
WITH slot AS (
    INSERT INTO availability_slots (starts_at, ends_at, status)
    VALUES ('2045-06-13 10:00:00+03', '2045-06-13 11:00:00+03', 'free')
    RETURNING id, starts_at, ends_at
), reservation AS (
    INSERT INTO booking_reservations (id, slot_id, starts_at, ends_at, status)
    SELECT gen_random_uuid(), id, starts_at, ends_at, 'booked' FROM slot
    RETURNING id
)
INSERT INTO consultations (id, reservation_id, patient_name, status)
SELECT gen_random_uuid(), id, 'Тестовый клиент', 'scheduled' FROM reservation;

INSERT INTO availability_slots (starts_at, ends_at, status)
VALUES (date_trunc('day', now()) + interval '3 days 12 hours',
        date_trunc('day', now()) + interval '3 days 13 hours', 'free');
