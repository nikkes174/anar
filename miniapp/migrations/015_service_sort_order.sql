ALTER TABLE services ADD COLUMN sort_order INTEGER;

WITH numbered AS (
    SELECT id, row_number() OVER (ORDER BY id) AS position FROM services
)
UPDATE services SET sort_order = numbered.position
FROM numbered WHERE services.id = numbered.id;

ALTER TABLE services
    ALTER COLUMN sort_order SET DEFAULT 1,
    ALTER COLUMN sort_order SET NOT NULL,
    ADD CONSTRAINT services_sort_order_positive CHECK (sort_order >= 1);
