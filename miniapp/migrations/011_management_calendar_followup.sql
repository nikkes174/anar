ALTER TABLE services ADD COLUMN archived_at TIMESTAMPTZ;
ALTER TABLE booking_followups ADD COLUMN service_id BIGINT REFERENCES services(id) ON DELETE RESTRICT;

-- Recalculate future reminders under the program lock after deployment.
INSERT INTO background_jobs (id, job_type, payload, run_at, status, idempotency_key)
SELECT gen_random_uuid(), 'program_notification_upgrade', jsonb_build_object('program_id', p.id::text),
       now(), 'pending', 'program-notification-moscow:v1:' || p.id::text
FROM programs p WHERE p.status = 'active' AND p.ends_on IS NOT NULL
ON CONFLICT (idempotency_key) DO NOTHING;
