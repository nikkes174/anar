ALTER TABLE program_periods ADD COLUMN payment_paid_at TIMESTAMPTZ;
UPDATE program_periods SET payment_paid_at = payment_marked_at
WHERE payment_status = 'paid' AND payment_source = 'manual';

INSERT INTO background_jobs (id, job_type, payload, run_at, status, idempotency_key)
SELECT gen_random_uuid(), 'program_legacy_reminders', jsonb_build_object('program_id', p.id::text),
       now(), 'pending', 'program-legacy-reminders:v1:' || p.id::text
FROM programs p
WHERE p.status = 'active' AND p.schedule_revision = 0
  AND EXISTS (SELECT 1 FROM program_periods pp WHERE pp.program_id = p.id AND pp.payment_source = 'legacy')
ON CONFLICT (idempotency_key) DO NOTHING;
