ALTER TABLE check_ins
    ADD COLUMN completion_status TEXT NOT NULL DEFAULT 'not_reported',
    ADD COLUMN obstacle_type TEXT NOT NULL DEFAULT 'not_reported',
    ADD CONSTRAINT ck_check_ins_completion_status
        CHECK (completion_status IN ('complete', 'partial', 'not_completed', 'not_reported')),
    ADD CONSTRAINT ck_check_ins_obstacle_type
        CHECK (obstacle_type IN ('none', 'time', 'clarity', 'access', 'other', 'not_reported'));
