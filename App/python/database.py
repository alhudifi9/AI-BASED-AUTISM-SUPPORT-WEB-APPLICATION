"""The SQLite database: the tables (Figure 29 of the report), opening the database and the demo data."""
import csv
import sqlite3
from datetime import date, datetime
from pathlib import Path

from flask import current_app, g

import games

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "instance" / "autism_app.db"
DATASET_DIR = BASE_DIR / "data"                         # datasets and picture-symbol content
START_RATING = 1200          # every learner skill starts here
FIRST_LEVEL_RATING = 1000    # level 1 items start here: a new learner has a 76 % chance at level 1
LEVEL_STEP = 50              # each level is 50 points harder

# ===== TABLES =====
SCHEMA = """
CREATE TABLE IF NOT EXISTS learner (
    learner_id INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en',
    preferred_activities TEXT NOT NULL DEFAULT '',     -- skills, separated by commas
    calm_mode INTEGER NOT NULL DEFAULT 0,              -- 1 = no animations, softer colors (set by the parent)
    picture_style TEXT NOT NULL DEFAULT 'symbols',     -- talk board pictures: symbols or photos (set by the parent)
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));

CREATE TABLE IF NOT EXISTS board_cards (
    card_id INTEGER PRIMARY KEY,
    learner_id INTEGER NOT NULL REFERENCES learner(learner_id),
    category TEXT NOT NULL,
    label_ar TEXT NOT NULL,
    label_en TEXT NOT NULL,
    image TEXT NOT NULL,                               -- picture file in data/Tawasol_Symbols
    is_visible INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0);

CREATE TABLE IF NOT EXISTS communication_log (
    log_id INTEGER PRIMARY KEY,
    learner_id INTEGER NOT NULL REFERENCES learner(learner_id),
    card_id INTEGER NOT NULL REFERENCES board_cards(card_id),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));

CREATE TABLE IF NOT EXISTS activities (
    activity_id INTEGER PRIMARY KEY,
    activity_type TEXT NOT NULL,                       -- matching, odd_one_out, listen or memory
    skill TEXT NOT NULL,
    item_id TEXT NOT NULL UNIQUE,
    difficulty_level INTEGER NOT NULL,
    item_rating REAL NOT NULL,
    answer_count INTEGER NOT NULL DEFAULT 0);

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

CREATE TABLE IF NOT EXISTS skill_ratings (
    learner_id INTEGER NOT NULL REFERENCES learner(learner_id),
    skill TEXT NOT NULL,
    elo_rating REAL NOT NULL DEFAULT 1200,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    PRIMARY KEY (learner_id, skill));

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

CREATE TABLE IF NOT EXISTS break_events (              -- every break the AI suggested (for the parent report)
    event_id INTEGER PRIMARY KEY,
    learner_id INTEGER NOT NULL REFERENCES learner(learner_id),
    reason TEXT NOT NULL,                              -- long_session or tired
    session_minute REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));
"""
# Columns added after the first version: an older database file gets them on the next start
NEW_COLUMNS = {"learner": [("calm_mode", "INTEGER NOT NULL DEFAULT 0"), ("picture_style", "TEXT NOT NULL DEFAULT 'symbols'")], "recommendations": [("elo_p", "REAL")]}

# ===== DEMO DATA =====
# The communication board uses real AAC picture symbols (Tawasol, CC BY-SA 4.0), listed in data/Tawasol_Symbols/symbols.csv
SYMBOLS_DIR = DATASET_DIR / "Tawasol_Symbols"
AUDIO_DIR = DATASET_DIR / "Arabic_Audio"                 # recorded Arabic words (work without an Arabic voice)


def load_cards():
    """(category, English, Arabic, image file) for every card in symbols.csv."""
    with open(SYMBOLS_DIR / "symbols.csv", encoding="utf-8") as f:
        return [(r["category"], r["label_en"], r["label_ar"], r["file"]) for r in csv.DictReader(f)]


def get_db() -> sqlite3.Connection:
    """One database connection per web request; rows can be read like dictionaries (row["name"])."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def setup_database(database_file: str, add_demo: bool) -> None:
    """Create the tables, and on the first run add the child's profile, picture cards and games."""
    Path(database_file).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(database_file)
    db.executescript(SCHEMA)
    add_missing_columns(db)
    if add_demo and db.execute("SELECT COUNT(*) FROM learner").fetchone()[0] == 0:
        add_demo_data(db)
    add_missing_activities(db)
    db.commit()
    db.close()


def add_missing_columns(db: sqlite3.Connection) -> None:
    """Upgrade an older database file in place (the table and column names are fixed here, not user input)."""
    for table, columns in NEW_COLUMNS.items():
        present = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
        for name, definition in columns:
            if name not in present:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


def add_missing_activities(db: sqlite3.Connection) -> None:
    """Add game items that were added after the first version (e.g. level 6), keeping the existing ones."""
    for activity_type, skill, item_id, level in games.catalog():
        db.execute("INSERT OR IGNORE INTO activities (activity_type, skill, item_id, difficulty_level, item_rating) "
                   "VALUES (?, ?, ?, ?, ?)", (activity_type, skill, item_id, level, FIRST_LEVEL_RATING + LEVEL_STEP * (level - 1)))


def add_demo_data(db: sqlite3.Connection) -> None:
    learner_id = db.execute("INSERT INTO learner (display_name, language) VALUES ('', 'en')").lastrowid
    for order, (category, english, arabic, picture) in enumerate(load_cards()):
        db.execute("INSERT INTO board_cards (learner_id, category, label_en, label_ar, image, sort_order) "
                   "VALUES (?, ?, ?, ?, ?, ?)", (learner_id, category, english, arabic, picture, order))


def backup_database(database_file: str) -> Path:
    """Daily backup (NFR-08): one copy per day in instance/backups."""
    folder = Path(database_file).parent / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"autism_app_{date.today().isoformat()}.db"
    if not target.exists():
        source = sqlite3.connect(database_file)
        copy = sqlite3.connect(target)
        source.backup(copy)  # safe copy even while the website is running
        copy.close()
        source.close()
    return target


def reset_progress(db: sqlite3.Connection, learner_id: int, everything: bool) -> Path:
    """Start the levels again (everything=False keeps the answers) or delete all progress. A copy is saved first."""
    database_file = db.execute("PRAGMA database_list").fetchone()[2]
    backup = Path(database_file).parent / "backups" / f"autism_app_before_reset_{datetime.now():%Y-%m-%d_%H%M%S}.db"
    backup.parent.mkdir(exist_ok=True)
    copy = sqlite3.connect(backup)
    db.backup(copy)
    copy.close()
    db.execute("UPDATE skill_ratings SET elo_rating = ?, attempt_count = 0 WHERE learner_id = ?", (START_RATING, learner_id))
    db.execute("UPDATE activities SET item_rating = ? + ? * (difficulty_level - 1), answer_count = 0",
               (FIRST_LEVEL_RATING, LEVEL_STEP))
    db.execute("DELETE FROM recommendations WHERE learner_id = ?", (learner_id,))      # "Continue" starts at level 1
    if everything:
        for table in ("attempts", "communication_log", "break_events"):              # fixed names, not user input
            db.execute(f"DELETE FROM {table} WHERE learner_id = ?", (learner_id,))
    db.commit()
    return backup


def latest_backup(database_file: str) -> str:
    backups = sorted((Path(database_file).parent / "backups").glob("autism_app_*.db"))
    return backups[-1].stem.replace("autism_app_", "") if backups else "none yet"
