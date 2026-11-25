-- Final sprint: remember when each set was logged, so a workout left open for days
-- gets a realistic duration when it is finally finished.
ALTER TABLE session_sets ADD COLUMN logged_at TIMESTAMP;
