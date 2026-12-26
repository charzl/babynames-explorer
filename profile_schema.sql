-- Name background information is separate from SSA birth-count observations.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS name_profiles (
    name TEXT PRIMARY KEY COLLATE NOCASE,
    summary TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS name_sources (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    accessed_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS name_profile_sources (
    name TEXT NOT NULL REFERENCES name_profiles(name) ON DELETE CASCADE,
    source_id TEXT NOT NULL REFERENCES name_sources(id),
    PRIMARY KEY (name, source_id)
);

CREATE TABLE IF NOT EXISTS name_origins (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL REFERENCES name_profiles(name) ON DELETE CASCADE,
    language TEXT NOT NULL,
    root TEXT NOT NULL DEFAULT '',
    meaning TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    certainty TEXT NOT NULL CHECK (certainty IN ('supported', 'uncertain')),
    source_id TEXT NOT NULL REFERENCES name_sources(id)
);
CREATE INDEX IF NOT EXISTS idx_origin_name ON name_origins(name);

CREATE TABLE IF NOT EXISTS name_relations (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL REFERENCES name_profiles(name) ON DELETE CASCADE,
    related_name TEXT NOT NULL COLLATE NOCASE,
    kind TEXT NOT NULL CHECK (kind IN ('short_form_of', 'diminutive', 'variant', 'feminine_form', 'masculine_form')),
    notes TEXT NOT NULL DEFAULT '',
    source_id TEXT NOT NULL REFERENCES name_sources(id)
);
CREATE INDEX IF NOT EXISTS idx_relation_name ON name_relations(name);
CREATE INDEX IF NOT EXISTS idx_relation_target ON name_relations(related_name);

CREATE TABLE IF NOT EXISTS name_stories (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL REFERENCES name_profiles(name) ON DELETE CASCADE,
    category TEXT NOT NULL CHECK (category IN ('history', 'mythology', 'literature', 'usage')),
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    source_id TEXT NOT NULL REFERENCES name_sources(id)
);
CREATE INDEX IF NOT EXISTS idx_story_name ON name_stories(name);

CREATE TABLE IF NOT EXISTS name_online_cache (
    name TEXT PRIMARY KEY COLLATE NOCASE REFERENCES name_profiles(name) ON DELETE CASCADE,
    provider TEXT NOT NULL DEFAULT 'Wiktionary',
    content_json TEXT NOT NULL DEFAULT '{}',
    source_url TEXT NOT NULL DEFAULT '',
    revision_id INTEGER,
    retrieved_at TEXT,
    checked_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ok', 'not_found', 'error')),
    error TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS name_catalog_imports (
    catalog TEXT PRIMARY KEY,
    digest TEXT NOT NULL,
    imported_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS name_tags (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS name_profile_tags (
    name TEXT NOT NULL COLLATE NOCASE REFERENCES name_profiles(name) ON DELETE CASCADE,
    tag_id TEXT NOT NULL REFERENCES name_tags(id),
    source_id TEXT NOT NULL REFERENCES name_sources(id),
    notes TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (name, tag_id)
);
CREATE INDEX IF NOT EXISTS idx_profile_tag ON name_profile_tags(tag_id, name);
