# AI-Based Autism Support Web Application

A web application, in English and Arabic, that helps autistic children learn and communicate, and lets parents
follow their progress. It runs offline on one Windows computer.

## How to run

1. Click **Code -> Download ZIP**, then right-click the ZIP and choose **Extract All**.
2. Open the extracted folder and double-click `Start_App.bat`.
3. The app opens in the browser at <http://127.0.0.1:5000>.

Nothing needs to be installed. To stop the app, close the black window.

**Parent area:** click the **Parent** button on the home screen. Password: `admin`.

## Database (SQL)

The app uses one **SQLite** database: `App/instance/autism_app.db`. It is created automatically the first time the
app starts.

**Ready SQL files for review** are in [`App/sql/`](App/sql/):

| File | Content |
| --- | --- |
| [`tables.md`](App/sql/tables.md) | **View the tables:** each table drawn as a table, with its columns and links |
| [`schema.sql`](App/sql/schema.sql) | All 9 tables (`CREATE TABLE`) |
| [`queries.sql`](App/sql/queries.sql) | The main queries the app runs, each with its file and line |

In the app itself, the tables are written in [`App/python/database.py`](App/python/database.py) (lines 19-108)
and the queries inside the Python files listed below.

### Tables

| Table | What it stores | Linked to |
| --- | --- | --- |
| `learner` | The child's profile and settings | - |
| `board_cards` | Picture cards on the communication board | `learner` |
| `communication_log` | Every tap on a board card | `learner`, `board_cards` |
| `activities` | Game questions and their difficulty | - |
| `attempts` | Every answer the child gives | `learner`, `activities` |
| `skill_ratings` | The child's score in each skill | `learner` |
| `model_versions` | Each trained AI model and its results | - |
| `recommendations` | Every next activity the AI chose | `learner`, `activities`, `model_versions` |
| `break_events` | Every break the app suggested | `learner` |

<details>
<summary><b>Show the SQL of all tables</b></summary>

```sql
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
```

</details>

### Where the queries are

| File | What its SQL does |
| --- | --- |
| [`database.py`](App/python/database.py) | Creates the tables, adds the first data, backs up and resets progress |
| [`learner_pages.py`](App/python/learner_pages.py) | Saves answers, board taps and breaks; updates the child's scores |
| [`parent_pages.py`](App/python/parent_pages.py) | Parent dashboard, profile and card settings, data export |
| [`ai_model.py`](App/python/ai_model.py) | Reads answers to train the AI; saves models and recommendations |
| [`ai_insights.py`](App/python/ai_insights.py) | Builds the parent report |
| [`ai_board.py`](App/python/ai_board.py) | Reads board taps to suggest the next card |

## Folders

```
Start_App.bat      double-click to start
App/
  app.py           main file
  python/          application code (the SQL the app runs)
  sql/             tables.md, schema.sql and queries.sql, ready for review
  website/         web pages
  data/            pictures, sounds and datasets
  runtime/         built-in Python, so nothing needs to be installed
  instance/        database, created on first run
```

## Credits

Picture symbols: Tawasol Symbols (Mada, Qatar), CC BY-SA 4.0. Photo credits: `App/data/Photos/photos.csv`.
