CREATE TABLE booking_followups (
    user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE RESTRICT,
    generation UUID NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    last_activity_at TIMESTAMPTZ NOT NULL,
    last_attempt_at TIMESTAMPTZ,
    last_job_id UUID,
    status TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'sent'))
);

-- The worker replaces future reminders under the program lock after deployment.
INSERT INTO background_jobs (id, job_type, payload, run_at, status, idempotency_key)
SELECT gen_random_uuid(), 'program_notification_upgrade', jsonb_build_object('program_id', p.id::text),
       now(), 'pending', 'program-notification-upgrade:v1:' || p.id::text
FROM programs p WHERE p.status = 'active' AND p.ends_on IS NOT NULL
ON CONFLICT (idempotency_key) DO NOTHING;
