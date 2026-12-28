-- Existing service versions keep the standard in-app ordering flow.
ALTER TABLE service_versions
    ADD COLUMN manager_request_enabled BOOLEAN NOT NULL DEFAULT false;
