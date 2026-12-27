-- Permit manual consultation payment changes in the order history.
ALTER TABLE order_history DROP CONSTRAINT order_history_event_type_check;
ALTER TABLE order_history ADD CONSTRAINT order_history_event_type_check
    CHECK (event_type IN ('order.manual_create', 'order.status', 'consultation.schedule', 'order.payment_state'));
