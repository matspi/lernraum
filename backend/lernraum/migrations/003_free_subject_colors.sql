-- Subject colors: one of the named marker colors or any color as #rrggbb.
-- SQLite cannot change a CHECK constraint, so the table is rebuilt.

CREATE TABLE subjects_new (
  id INTEGER PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  color TEXT NOT NULL CHECK (
    color IN ('yellow', 'pink', 'green', 'blue', 'orange')
    OR (length(color) = 7 AND color GLOB '#[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]')
  ),
  course_type TEXT NOT NULL CHECK (course_type IN ('basic', 'advanced')),
  grade_level TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

INSERT INTO subjects_new (id, slug, name, color, course_type, grade_level, created_at)
SELECT id, slug, name, color, course_type, grade_level, created_at FROM subjects;

DROP TABLE subjects;

ALTER TABLE subjects_new RENAME TO subjects;
