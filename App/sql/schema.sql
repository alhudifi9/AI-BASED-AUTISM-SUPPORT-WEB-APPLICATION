-- =====================================================================================================
-- AI-Based Autism Support Web Application: database tables (SQLite)
--
-- These are the 9 tables of the database App/instance/autism_app.db.
-- Copied exactly from App/python/database.py (the SCHEMA text, lines 19-108). The app runs that SQL each
-- time it starts, so the database is created automatically.
--
-- To see the tables: open DB Browser for SQLite -> New Database -> Execute SQL -> paste this file -> Execute.
-- =====================================================================================================

-- 1. learner: the child's profile and settings
CREATE TABLE IF NOT EXISTS learner (
    learner_id INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en',
    preferred_activities TEXT NOT NULL DEFAULT '',     -- skills, separated by commas
    calm_mode INTEGER NOT NULL DEFAULT 0,              -- 1 = no animations, softer colors (set by the parent)
    picture_style TEXT NOT NULL DEFAULT 'symbols',     -- talk board pictures: symbols or photos (set by the parent)
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));

-- 2. board_cards: picture cards on the communication board
CREATE TABLE IF NOT EXISTS board_cards (
    card_id INTEGER PRIMARY KEY,
    learner_id INTEGER NOT NULL REFERENCES learner(learner_id),
    category TEXT NOT NULL,
    label_ar TEXT NOT NULL,
    label_en TEXT NOT NULL,
    image TEXT NOT NULL,                               -- picture file in data/Tawasol_Symbols
    is_visible INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0);

-- 3. communication_log: every tap on a board card
CREATE TABLE IF NOT EXISTS communication_log (
    log_id INTEGER PRIMARY KEY,
    learner_id INTEGER NOT NULL REFERENCES learner(learner_id),
    card_id INTEGER NOT NULL REFERENCES board_cards(card_id),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));

-- 4. activities: game questions and their difficulty
CREATE TABLE IF NOT EXISTS activities (
    activity_id INTEGER PRIMARY KEY,
    activity_type TEXT NOT NULL,                       -- matching, odd_one_out, listen or memory
    skill TEXT NOT NULL,
    item_id TEXT NOT NULL UNIQUE,
    difficulty_level INTEGER NOT NULL,
    item_rating REAL NOT NULL,
    answer_count INTEGER NOT NULL DEFAULT 0);

-- 5. attempts: every answer the child gives
CREATE TABLE IF NOT EXISTS attempts (                  -- the activity dataset: one row per answer
    attempt_id INTEGER PRIMARY KEY,
    learner_id INTEGER NOT NULL REFERENCES learner(learner_id),
    activity_id INTEGER NOT NULL REFERENCES activities(activity_id),
    learner_rating REAL NOT NULL,
    item_rating REAL NOT NULL,
    correct INTEGER NOT NULL,
    score REAL NOT NULL,
    response_time_ms INTEGER NOT NULL,
    hints_used INTEGER NOT NULL DEFAULT 0,
    session_minute REAL NOT NULL DEFAULT 0,
    recent_accuracy REAL NOT NULL DEFAULT 0.5,
    language TEXT NOT NULL DEFAULT 'en',
    timestamp TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'real');

-- 6. skill_ratings: the child's Elo score in each skill
CREATE TABLE IF NOT EXISTS skill_ratings (
    learner_id INTEGER NOT NULL REFERENCES learner(learner_id),
    skill TEXT NOT NULL,
    elo_rating REAL NOT NULL DEFAULT 1200,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    PRIMARY KEY (learner_id, skill));

-- 7. model_versions: each trained AI model and its results
CREATE TABLE IF NOT EXISTS model_versions (
    model_id INTEGER PRIMARY KEY,
    trained_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    rows_used INTEGER NOT NULL,
    learners INTEGER NOT NULL,
    auc REAL NOT NULL, log_loss REAL NOT NULL, brier REAL NOT NULL,
    baseline_auc REAL NOT NULL, baseline_log_loss REAL NOT NULL, baseline_brier REAL NOT NULL,
    band_rows INTEGER NOT NULL DEFAULT 0,               -- answers the model placed in the 70-85 % band
    band_success REAL NOT NULL DEFAULT 0,               -- how many of them were really correct
    training_data TEXT NOT NULL DEFAULT '',
    file_path TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 0);

-- 8. recommendations: every next activity the AI chose
CREATE TABLE IF NOT EXISTS recommendations (
    rec_id INTEGER PRIMARY KEY,
    learner_id INTEGER NOT NULL REFERENCES learner(learner_id),
    activity_id INTEGER NOT NULL REFERENCES activities(activity_id),
    predicted_p REAL NOT NULL,
    method TEXT NOT NULL,                              -- model or elo
    reason TEXT NOT NULL DEFAULT '',                   -- start, level_up, same, easier or after_break
    model_id INTEGER REFERENCES model_versions(model_id),
    elo_p REAL,                                        -- the Elo-only chance, shown next to the model's
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));

-- 9. break_events: every break the app suggested
CREATE TABLE IF NOT EXISTS break_events (              -- every break the AI suggested (for the parent report)
    event_id INTEGER PRIMARY KEY,
    learner_id INTEGER NOT NULL REFERENCES learner(learner_id),
    reason TEXT NOT NULL,                              -- long_session or tired
    session_minute REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));
