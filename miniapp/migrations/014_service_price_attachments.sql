CREATE TABLE service_attachments (
    id UUID PRIMARY KEY,
    storage_key TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes BETWEEN 1 AND 15728640),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE service_versions ALTER COLUMN price_cents DROP NOT NULL;
ALTER TABLE service_versions ADD COLUMN attachment_id UUID
    REFERENCES service_attachments(id) ON DELETE RESTRICT;
ALTER TABLE orders ADD COLUMN price_set BOOLEAN NOT NULL DEFAULT true;
ALTER TABLE program_periods ADD COLUMN price_set BOOLEAN NOT NULL DEFAULT true;
