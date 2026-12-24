ALTER TABLE notification_deliveries
    DROP CONSTRAINT notification_deliveries_job_id_channel_key;

ALTER TABLE notification_deliveries
    ADD COLUMN admin_telegram_id BIGINT;

CREATE UNIQUE INDEX uq_notification_deliveries_without_admin
    ON notification_deliveries(job_id, channel)
    WHERE admin_telegram_id IS NULL;

CREATE UNIQUE INDEX uq_notification_deliveries_per_admin
    ON notification_deliveries(job_id, channel, admin_telegram_id)
    WHERE admin_telegram_id IS NOT NULL;
