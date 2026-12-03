-- Sprint 4: weekly repeats for schedules, archived preset exercises, cardio (PostgreSQL)
ALTER TABLE scheduled_workouts ADD COLUMN repeat_weekly BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE scheduled_workouts ADD COLUMN end_date DATE;
ALTER TABLE exercises ADD COLUMN archived_at TIMESTAMP;

CREATE TABLE cardio_sessions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    activity VARCHAR(30) NOT NULL,
    performed_on DATE NOT NULL,
    duration_minutes REAL NOT NULL,
    distance_km REAL,
    calories INTEGER,
    created_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_cardio_user_date ON cardio_sessions (user_id, performed_on);
