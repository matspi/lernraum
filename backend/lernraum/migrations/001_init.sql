-- Subjects and their exam dates.
-- Content (uploads, extracted text, topic texts) lives on disk below
-- <data_dir>/subjects/<slug>/ and is not stored here.

CREATE TABLE subjects (
  id INTEGER PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  color TEXT NOT NULL CHECK (color IN ('yellow', 'pink', 'green', 'blue', 'orange')),
  course_type TEXT NOT NULL CHECK (course_type IN ('basic', 'advanced')),
  grade_level TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE exams (
  id INTEGER PRIMARY KEY,
  subject_id INTEGER NOT NULL REFERENCES subjects (id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  exam_date TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX exams_subject_date ON exams (subject_id, exam_date);
