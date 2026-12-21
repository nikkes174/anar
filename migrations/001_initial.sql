CREATE TABLE admin_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    CHECK (length(username) BETWEEN 3 AND 64)
);

CREATE TABLE appointment_slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    starts_at INTEGER NOT NULL,
    ends_at INTEGER NOT NULL,
    is_available INTEGER NOT NULL DEFAULT 1 CHECK (is_available IN (0, 1)),
    created_by_admin_id INTEGER NOT NULL REFERENCES admin_users(id) ON DELETE RESTRICT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    CHECK (starts_at < ends_at),
    UNIQUE (starts_at, ends_at)
);

CREATE INDEX idx_appointment_slots_starts_at ON appointment_slots(starts_at, ends_at);

CREATE TABLE appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    slot_id INTEGER NOT NULL REFERENCES appointment_slots(id) ON DELETE RESTRICT,
    patient_name TEXT NOT NULL CHECK (length(patient_name) BETWEEN 2 AND 100),
    patient_phone TEXT NOT NULL CHECK (length(patient_phone) BETWEEN 7 AND 20),
    status TEXT NOT NULL DEFAULT 'booked' CHECK (status IN ('booked', 'cancelled')),
    idempotency_key TEXT NOT NULL UNIQUE,
    request_fingerprint TEXT NOT NULL,
    consent_at INTEGER NOT NULL,
    consent_version TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    cancelled_at INTEGER,
    cancelled_by_admin_id INTEGER REFERENCES admin_users(id) ON DELETE RESTRICT,
    CHECK (
        (status = 'booked' AND cancelled_at IS NULL AND cancelled_by_admin_id IS NULL)
        OR (status = 'cancelled' AND cancelled_at IS NOT NULL AND cancelled_by_admin_id IS NOT NULL)
    )
);

CREATE UNIQUE INDEX uq_appointments_active_slot
ON appointments(slot_id)
WHERE status = 'booked';

CREATE INDEX idx_appointments_status_created ON appointments(status, created_at DESC);
CREATE INDEX idx_appointments_slot ON appointments(slot_id);

CREATE TABLE admin_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    admin_id INTEGER NOT NULL REFERENCES admin_users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    csrf_token TEXT NOT NULL,
    expires_at INTEGER NOT NULL,
    created_at INTEGER NOT NULL
);

CREATE INDEX idx_admin_sessions_expires_at ON admin_sessions(expires_at);

CREATE TABLE rate_limits (
    scope TEXT NOT NULL,
    subject_hash TEXT NOT NULL,
    window_start INTEGER NOT NULL,
    attempts INTEGER NOT NULL CHECK (attempts >= 0),
    PRIMARY KEY (scope, subject_hash)
);
