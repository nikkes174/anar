ALTER TABLE programs ADD COLUMN schedule_revision INTEGER NOT NULL DEFAULT 0 CHECK (schedule_revision >= 0);
ALTER TABLE programs DROP CONSTRAINT programs_duration_days_check;
ALTER TABLE programs ADD CONSTRAINT programs_duration_days_check CHECK (duration_days BETWEEN 1 AND 36500);
ALTER TABLE pause_intervals ADD COLUMN counts_as_pause BOOLEAN NOT NULL DEFAULT TRUE;

CREATE TABLE program_periods (
    id UUID PRIMARY KEY,
    program_id UUID NOT NULL REFERENCES programs(id) ON DELETE RESTRICT,
    starts_on DATE NOT NULL,
    ends_on DATE NOT NULL CHECK (ends_on >= starts_on),
    amount_cents BIGINT NOT NULL CHECK (amount_cents >= 0),
    payment_status TEXT NOT NULL DEFAULT 'unpaid' CHECK (payment_status IN ('paid', 'unpaid')),
    payment_marked_at TIMESTAMPTZ,
    payment_marked_by BIGINT REFERENCES admin_users(id) ON DELETE RESTRICT,
    payment_source TEXT NOT NULL DEFAULT 'manual' CHECK (payment_source IN ('manual', 'legacy')),
    created_by BIGINT REFERENCES admin_users(id) ON DELETE RESTRICT,
    request_key TEXT,
    request_fingerprint CHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (program_id, request_key)
);
CREATE INDEX idx_program_periods_program ON program_periods(program_id, starts_on DESC, created_at DESC);

INSERT INTO program_periods (id, program_id, starts_on, ends_on, amount_cents, payment_status, payment_source, created_at)
SELECT gen_random_uuid(), p.id, p.starts_on, p.ends_on, o.amount_cents,
       CASE WHEN o.payment_state = 'paid' THEN 'paid' ELSE 'unpaid' END, 'legacy', p.created_at
FROM programs p JOIN orders o ON o.id = p.order_id
WHERE p.starts_on IS NOT NULL AND p.ends_on IS NOT NULL;

CREATE TABLE program_renewal_requests (
    id UUID PRIMARY KEY,
    program_id UUID NOT NULL REFERENCES programs(id) ON DELETE RESTRICT,
    period_id UUID NOT NULL REFERENCES program_periods(id) ON DELETE RESTRICT,
    client_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (period_id)
);

ALTER TABLE check_ins ADD COLUMN period_id UUID REFERENCES program_periods(id) ON DELETE RESTRICT;
UPDATE check_ins c SET period_id = p.id FROM program_periods p WHERE p.program_id = c.program_id;
ALTER TABLE check_ins DROP CONSTRAINT check_ins_program_id_week_number_key;
ALTER TABLE check_ins ADD CONSTRAINT check_ins_program_period_week_key UNIQUE (program_id, period_id, week_number);
ALTER TABLE task_instances ADD COLUMN period_id UUID REFERENCES program_periods(id) ON DELETE RESTRICT;
UPDATE task_instances t SET period_id = p.id FROM program_periods p WHERE p.program_id = t.program_id;
