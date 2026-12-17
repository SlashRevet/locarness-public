"""The store's SQL schema and its migrations (split out of store.py, D-047 a)."""

SCHEMA_VERSION = 7

SCHEMA_SQL = """
CREATE TABLE domains (
    tag         TEXT PRIMARY KEY,
    kind        TEXT NOT NULL CHECK (kind IN ('code', 'meta')),
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'active',
    ask_first   INTEGER NOT NULL DEFAULT 0,
    next_n      INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL
);
CREATE TABLE domain_links (
    from_tag TEXT NOT NULL REFERENCES domains(tag),
    to_tag   TEXT NOT NULL REFERENCES domains(tag),
    type     TEXT NOT NULL CHECK (type IN ('split_into', 'merged_into', 'parent')),
    PRIMARY KEY (from_tag, to_tag, type)
);
CREATE TABLE exchanges (
    id         INTEGER PRIMARY KEY,
    started    TEXT NOT NULL,
    ended      TEXT,
    end_reason TEXT
);
CREATE TABLE steps (
    id                TEXT PRIMARY KEY,           -- T-0001
    exchange_id       INTEGER REFERENCES exchanges(id),
    run_id            INTEGER REFERENCES runs(id),
    mode              TEXT NOT NULL CHECK (mode IN ('plan', 'code')),
    prompt            TEXT NOT NULL,              -- exactly what was sent (FEED-3), as JSON
    output            TEXT NOT NULL,              -- exactly what came back
    call              TEXT NOT NULL DEFAULT '',   -- D-201: the read step as JSON (either reply form); '' when invalid
    result            TEXT NOT NULL DEFAULT '',   -- what the harness did with it (action result)
    reasoning         TEXT NOT NULL DEFAULT '',   -- never enters the chat (MOD-5)
    action            TEXT NOT NULL DEFAULT '',
    valid             INTEGER NOT NULL DEFAULT 1,
    prompt_tokens     INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    seconds           REAL NOT NULL DEFAULT 0,
    created_at        TEXT NOT NULL
);
CREATE TABLE runs (
    id          INTEGER PRIMARY KEY,
    item_id     TEXT NOT NULL REFERENCES records(id),
    exchange_id INTEGER REFERENCES exchanges(id),
    started     TEXT NOT NULL,
    ended       TEXT,
    end_reason  TEXT CHECK (end_reason IN ('accepted', 'to_plan', 'budget', 'interrupted', 'blocked', 'error')),
    commit_sha  TEXT,
    branch      TEXT                              -- failed attempt saved here (D-031)
);
CREATE TABLE blocks (
    seq         INTEGER PRIMARY KEY AUTOINCREMENT,
    tag         TEXT NOT NULL REFERENCES domains(tag),   -- current domain; history is in anchors
    kind        TEXT NOT NULL,
    text        TEXT NOT NULL,
    important   INTEGER NOT NULL DEFAULT 0,
    author      TEXT NOT NULL CHECK (author IN ('user', 'model', 'tool')),
    exchange_id INTEGER REFERENCES exchanges(id),
    step_id     TEXT REFERENCES steps(id),
    created_at  TEXT NOT NULL
);
CREATE TABLE anchors (
    anchor     TEXT PRIMARY KEY,                  -- 'auth.47', lower case
    seq        INTEGER NOT NULL REFERENCES blocks(seq),
    tag        TEXT NOT NULL REFERENCES domains(tag),
    n          INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (tag, n)
);
CREATE INDEX anchors_seq ON anchors(seq);
CREATE TABLE records (
    id           TEXT PRIMARY KEY,                -- D-001, EV-012, P-003
    kind         TEXT NOT NULL,
    title        TEXT NOT NULL,
    body         TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL,
    author       TEXT NOT NULL CHECK (author IN ('user', 'model', 'code')),
    supersedes   TEXT REFERENCES records(id),
    created_step TEXT REFERENCES steps(id),
    created_at   TEXT NOT NULL
);
CREATE TABLE record_events (                      -- append-only status history
    record_id TEXT NOT NULL REFERENCES records(id),
    status    TEXT NOT NULL,
    step_id   TEXT REFERENCES steps(id),
    note      TEXT NOT NULL DEFAULT '',
    at        TEXT NOT NULL
);
CREATE TABLE record_domains (
    record_id TEXT NOT NULL REFERENCES records(id),
    tag       TEXT NOT NULL REFERENCES domains(tag),
    PRIMARY KEY (record_id, tag)
);
CREATE TABLE links (                              -- targets: record ids, or '#<seq>' for blocks
    from_id TEXT NOT NULL,
    to_id   TEXT NOT NULL,
    type    TEXT NOT NULL,
    PRIMARY KEY (from_id, to_id, type)
);
CREATE INDEX links_to ON links(to_id);
CREATE TABLE plan_items (
    record_id    TEXT PRIMARY KEY REFERENCES records(id),
    primary_tag  TEXT NOT NULL REFERENCES domains(tag),
    accept_cmd   TEXT NOT NULL,
    budget_steps INTEGER NOT NULL DEFAULT 30,
    parent_id    TEXT REFERENCES records(id),
    frame        TEXT NOT NULL DEFAULT '',       -- PLAN-5: task type + what to watch (D-037)
    hooks        TEXT NOT NULL DEFAULT '[]',     -- opt-in moment hooks by name, a JSON list (D-049)
    goals        TEXT NOT NULL DEFAULT ''        -- D-124: the item's own goals file, workspace-relative; '' = none named
);
CREATE TABLE item_touches (
    record_id TEXT NOT NULL REFERENCES records(id),
    tag       TEXT NOT NULL REFERENCES domains(tag),
    PRIMARY KEY (record_id, tag)
);
CREATE TABLE pins (
    target_id   TEXT NOT NULL,
    pinned_at   TEXT NOT NULL,
    unpinned_at TEXT
);
CREATE TABLE file_domain (
    path TEXT PRIMARY KEY,
    tag  TEXT NOT NULL REFERENCES domains(tag)
);
CREATE TABLE summaries (
    target_id   TEXT NOT NULL,
    level       TEXT NOT NULL CHECK (level IN ('sym', 'file', 'dom')),
    text        TEXT NOT NULL,
    source_hash TEXT NOT NULL,
    model       TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE provenance (                         -- ANC-9: what a step saw, by code, not by claim
    step_id   TEXT NOT NULL REFERENCES steps(id),
    target_id TEXT NOT NULL,
    how       TEXT NOT NULL CHECK (how IN ('fed', 'queried', 'cited')),
    PRIMARY KEY (step_id, target_id, how)
);
CREATE TABLE metrics (
    step_id TEXT REFERENCES steps(id),
    name    TEXT NOT NULL,
    value   REAL NOT NULL
);
CREATE TABLE counters (
    kind TEXT PRIMARY KEY,
    n    INTEGER NOT NULL
);
CREATE VIRTUAL TABLE blocks_fts USING fts5(text, content='blocks', content_rowid='seq');
CREATE TRIGGER blocks_ai AFTER INSERT ON blocks BEGIN
    INSERT INTO blocks_fts(rowid, text) VALUES (new.seq, new.text);
END;
CREATE VIRTUAL TABLE records_fts USING fts5(id UNINDEXED, title, body);
CREATE TRIGGER records_ai AFTER INSERT ON records BEGIN
    INSERT INTO records_fts(id, title, body) VALUES (new.id, new.title, new.body);
END;
"""


# Migrations: version n -> n+1. New stores are created at SCHEMA_VERSION directly.
MIGRATIONS = {
    1: "ALTER TABLE steps ADD COLUMN result TEXT NOT NULL DEFAULT ''",
    2: "ALTER TABLE runs ADD COLUMN branch TEXT",
    3: "ALTER TABLE plan_items ADD COLUMN frame TEXT NOT NULL DEFAULT ''",
    4: "ALTER TABLE plan_items ADD COLUMN hooks TEXT NOT NULL DEFAULT '[]'",
    5: "ALTER TABLE plan_items ADD COLUMN goals TEXT NOT NULL DEFAULT ''",
    6: "ALTER TABLE steps ADD COLUMN call TEXT NOT NULL DEFAULT ''",  # D-201
}
