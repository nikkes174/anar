CREATE TABLE habits (
    id UUID PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    request_id UUID NOT NULL,
    request_fingerprint CHAR(64) NOT NULL CHECK (char_length(request_fingerprint) = 64),
    source TEXT NOT NULL CHECK (source IN ('self', 'doctor')),
    created_by_user_id BIGINT REFERENCES users(id) ON DELETE RESTRICT,
    created_by_admin_id BIGINT REFERENCES admin_users(id) ON DELETE RESTRICT,
    name TEXT NOT NULL CHECK (char_length(name) BETWEEN 1 AND 120),
    description TEXT NOT NULL DEFAULT '' CHECK (char_length(description) <= 1000),
    icon TEXT NOT NULL CHECK (icon IN ('water', 'walk', 'sleep', 'activity', 'meal', 'breath', 'book', 'check')),
    archived_on DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, request_id),
    CHECK ((source = 'self' AND created_by_user_id IS NOT NULL AND created_by_user_id = user_id AND created_by_admin_id IS NULL)
        OR (source = 'doctor' AND created_by_user_id IS NULL AND created_by_admin_id IS NOT NULL))
);
CREATE INDEX idx_habits_user ON habits(user_id);

CREATE TABLE habit_schedules (
    id UUID PRIMARY KEY,
    habit_id UUID NOT NULL REFERENCES habits(id) ON DELETE RESTRICT,
    revision INTEGER NOT NULL CHECK (revision > 0),
    effective_on DATE NOT NULL,
    frequency TEXT NOT NULL CHECK (frequency IN ('daily', 'weekdays', 'interval', 'once')),
    weekdays INTEGER[] NOT NULL DEFAULT '{}',
    interval_days INTEGER,
    start_date DATE NOT NULL,
    end_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (habit_id, revision),
    CHECK (end_date IS NULL OR end_date >= start_date),
    CHECK (weekdays <@ ARRAY[0,1,2,3,4,5,6]),
    CHECK ((frequency = 'weekdays' AND cardinality(weekdays) > 0) OR
           (frequency <> 'weekdays' AND cardinality(weekdays) = 0)),
    CHECK ((frequency = 'interval' AND interval_days IS NOT NULL AND interval_days >= 1) OR
           (frequency <> 'interval' AND interval_days IS NULL))
);
CREATE INDEX idx_habit_schedules_effective ON habit_schedules(habit_id, effective_on, revision);

CREATE TABLE habit_marks (
    habit_id UUID NOT NULL REFERENCES habits(id) ON DELETE RESTRICT,
    day DATE NOT NULL,
    completed BOOLEAN NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (habit_id, day)
);
