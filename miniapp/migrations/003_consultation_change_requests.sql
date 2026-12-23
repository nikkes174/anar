CREATE TABLE consultation_change_requests (
    id UUID PRIMARY KEY,
    consultation_id UUID NOT NULL REFERENCES consultations(id) ON DELETE RESTRICT,
    order_id UUID NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    client_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    request_type TEXT NOT NULL CHECK (request_type IN ('reschedule', 'cancel')),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewed_by_admin_id BIGINT REFERENCES admin_users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX uq_consultation_change_requests_pending
    ON consultation_change_requests (consultation_id)
    WHERE status = 'pending';

CREATE INDEX idx_consultation_change_requests_status
    ON consultation_change_requests (status, created_at);
