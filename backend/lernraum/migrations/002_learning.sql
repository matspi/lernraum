-- Everything a subject workspace needs beyond subjects and exam dates.
-- Content stays on disk (see lernraum/storage.py). These tables hold state and relations.

CREATE TABLE materials (
    id            INTEGER PRIMARY KEY,
    subject_id    INTEGER NOT NULL REFERENCES subjects (id) ON DELETE CASCADE,
    folder        TEXT NOT NULL DEFAULT '',
    title         TEXT NOT NULL,
    title_is_auto INTEGER NOT NULL DEFAULT 1,
    kind          TEXT NOT NULL DEFAULT 'other'
                  CHECK (kind IN ('notes', 'worksheet', 'exam', 'book', 'other')),
    source_type   TEXT NOT NULL CHECK (source_type IN ('photo', 'pdf')),
    status        TEXT NOT NULL DEFAULT 'queued'
                  CHECK (status IN ('queued', 'ready', 'failed')),
    error         TEXT NOT NULL DEFAULT '',
    page_count    INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE specs (
    id         INTEGER PRIMARY KEY,
    subject_id INTEGER NOT NULL REFERENCES subjects (id) ON DELETE CASCADE,
    folder     TEXT NOT NULL DEFAULT '',
    title      TEXT NOT NULL,
    source_url TEXT NOT NULL DEFAULT '',
    status     TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'ready', 'failed')),
    error      TEXT NOT NULL DEFAULT '',
    page_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE topics (
    id             INTEGER PRIMARY KEY,
    subject_id     INTEGER NOT NULL REFERENCES subjects (id) ON DELETE CASCADE,
    slug           TEXT NOT NULL,
    title          TEXT NOT NULL,
    spec_reference TEXT NOT NULL DEFAULT '',
    in_specs       INTEGER NOT NULL DEFAULT 0,
    text_status    TEXT NOT NULL DEFAULT 'none'
                   CHECK (text_status IN ('none', 'queued', 'ready', 'failed')),
    text_error     TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (subject_id, slug)
);

CREATE TABLE material_topics (
    material_id INTEGER NOT NULL REFERENCES materials (id) ON DELETE CASCADE,
    topic_id    INTEGER NOT NULL REFERENCES topics (id) ON DELETE CASCADE,
    PRIMARY KEY (material_id, topic_id)
);

CREATE TABLE exam_topics (
    exam_id  INTEGER NOT NULL REFERENCES exams (id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES topics (id) ON DELETE CASCADE,
    PRIMARY KEY (exam_id, topic_id)
);

-- Questions the learner asks about a marked passage of a topic text.
CREATE TABLE notes (
    id          INTEGER PRIMARY KEY,
    topic_id    INTEGER NOT NULL REFERENCES topics (id) ON DELETE CASCADE,
    user        TEXT NOT NULL,
    quote       TEXT NOT NULL,
    question    TEXT NOT NULL,
    answer      TEXT NOT NULL,
    block_index INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- payload is JSON. choice: options, explanation, source. text: instruction, word_target, criteria.
CREATE TABLE questions (
    id         INTEGER PRIMARY KEY,
    topic_id   INTEGER NOT NULL REFERENCES topics (id) ON DELETE CASCADE,
    kind       TEXT NOT NULL CHECK (kind IN ('choice', 'text')),
    prompt     TEXT NOT NULL,
    payload    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE quiz_sessions (
    id         INTEGER PRIMARY KEY,
    topic_id   INTEGER NOT NULL REFERENCES topics (id) ON DELETE CASCADE,
    user       TEXT NOT NULL,
    kind       TEXT NOT NULL CHECK (kind IN ('choice', 'text')),
    status     TEXT NOT NULL DEFAULT 'preparing'
               CHECK (status IN ('preparing', 'active', 'done', 'failed')),
    error      TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- answer: chosen option index (choice) or the written text (text).
-- feedback is JSON for text answers: criteria and annotations.
CREATE TABLE quiz_items (
    id          INTEGER PRIMARY KEY,
    session_id  INTEGER NOT NULL REFERENCES quiz_sessions (id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES questions (id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    answer      TEXT,
    result      TEXT CHECK (result IN ('correct', 'partial', 'wrong')),
    feedback    TEXT NOT NULL DEFAULT '',
    revision    INTEGER NOT NULL DEFAULT 0,
    answered_at TEXT,
    UNIQUE (session_id, position)
);

-- origin_id points at quiz_items.id or notes.id. Manual cards have no origin_id.
CREATE TABLE flashcards (
    id               INTEGER PRIMARY KEY,
    subject_id       INTEGER NOT NULL REFERENCES subjects (id) ON DELETE CASCADE,
    topic_id         INTEGER REFERENCES topics (id) ON DELETE SET NULL,
    user             TEXT NOT NULL,
    front            TEXT NOT NULL,
    back             TEXT NOT NULL,
    origin           TEXT NOT NULL CHECK (origin IN ('answer', 'note', 'manual')),
    origin_id        INTEGER,
    interval_days    INTEGER NOT NULL DEFAULT 1,
    due_date         TEXT NOT NULL,
    last_rating      TEXT CHECK (last_rating IN ('again', 'unsure', 'known')),
    last_reviewed_at TEXT,
    created_at       TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (origin, origin_id, user)
);

CREATE TABLE mock_exams (
    id               INTEGER PRIMARY KEY,
    subject_id       INTEGER NOT NULL REFERENCES subjects (id) ON DELETE CASCADE,
    number           INTEGER NOT NULL,
    user             TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL,
    status           TEXT NOT NULL DEFAULT 'queued'
                     CHECK (status IN ('queued', 'ready', 'submitted', 'corrected', 'failed')),
    error            TEXT NOT NULL DEFAULT '',
    created_at       TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (subject_id, number)
);

CREATE TABLE practice_days (
    user       TEXT NOT NULL,
    subject_id INTEGER NOT NULL REFERENCES subjects (id) ON DELETE CASCADE,
    day        TEXT NOT NULL,
    PRIMARY KEY (user, subject_id, day)
);

-- Background work: reading uploads, writing topic texts, preparing questions.
CREATE TABLE jobs (
    id          INTEGER PRIMARY KEY,
    kind        TEXT NOT NULL,
    payload     TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued', 'running', 'done', 'failed')),
    error       TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT
);

CREATE INDEX jobs_status ON jobs (status, id);

CREATE TABLE llm_calls (
    id          INTEGER PRIMARY KEY,
    task        TEXT NOT NULL,
    operation   TEXT NOT NULL,
    provider    TEXT NOT NULL,
    ok          INTEGER NOT NULL,
    duration_ms INTEGER NOT NULL,
    error       TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX llm_calls_created ON llm_calls (created_at);
