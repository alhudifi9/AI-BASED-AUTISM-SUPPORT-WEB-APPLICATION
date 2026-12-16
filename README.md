# AI-Based Autism Support Web Application

A bilingual (English / Arabic) web application that helps autistic children learn and communicate, and helps
parents follow their progress. It runs fully offline on one computer, and tablets or phones on the same Wi-Fi
can open it too.

> **Database and SQL:** see [Database (SQL)](#database-sql) for the tables, their SQL and where every query is.

## Features

- **Communication board**: 29 picture cards (Tawasol symbols or real photos) with recorded Arabic speech. The AI
  suggests the card the child is likely to need next.
- **Learning games**: Matching, Odd one out, Listen and find, and Memory, for 5 skills (colors, shapes, animals,
  emotions, numbers) over several levels.
- **Adaptive difficulty**: an Elo rating plus a trained model picks the next question so the child succeeds about
  75 % of the time, and suggests a break when the child seems tired.
- **Parent area**: progress dashboard, printable AI insights report, child profile, board settings, data export
  and model retraining.

## Quick start

### Windows 10 or 11 (64-bit): download and run

Nothing needs to be installed, and no internet is needed after the download. The repository carries its own
Python 3.10 and all libraries in `App/runtime`.

1. On this page, click **Code -> Download ZIP** (the extracted folder is about 340 MB).
2. Right-click the ZIP file, choose **Extract All**, and open the extracted folder.
3. Double-click `Start_App.bat`. The browser opens <http://127.0.0.1:5000>.

Close the black console window to stop the app.

### Other systems (macOS, Linux) or your own Python

Requires Python 3.10 or newer.

```bash
cd App
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
python app.py --open-browser
```

Then open <http://127.0.0.1:5000>. A tablet or phone on the same Wi-Fi uses the address printed in the console.

**Parent area:** the Parent button on the home screen. The default password is `admin`. Set the
`PARENT_PASSWORD` environment variable to change it.

On the first run, the app creates the `App/instance/` folder with the database, a secret key and daily backups.
To train the AI model, open **Parent area -> How the AI works -> Retrain model** (about a minute). Until a model
exists, the app uses the Elo rating alone.

The real training data (ASSISTments) is not in this repository, because its terms do not allow passing it on.
Retraining uses the simulated learners in `App/data/synthetic_attempts.csv`, plus the answers the child gives in
the app.

## Database (SQL)

The application stores all its data in one **SQLite** database, `App/instance/autism_app.db`, which it creates
automatically on the first run. There are no separate `.sql` files: the tables are written in SQL inside
[`App/python/database.py`](App/python/database.py) (the `SCHEMA` text, lines 19-108), and every query is
written in SQL inside the Python files listed below. All values are passed as `?` parameters, never joined into
the SQL text, which prevents SQL injection.

### Tables

The database has 9 tables. `learner` (the child) is the center: most tables link to it through `learner_id`.

```mermaid
erDiagram
    learner ||--o{ board_cards : owns
    learner ||--o{ communication_log : taps
    learner ||--o{ attempts : answers
    learner ||--o{ skill_ratings : "rated in"
    learner ||--o{ recommendations : receives
    learner ||--o{ break_events : "is offered"
    board_cards ||--o{ communication_log : "tapped in"
    activities ||--o{ attempts : "answered in"
    activities ||--o{ recommendations : "chosen in"
    model_versions ||--o{ recommendations : "made by"
```

| Table | What it stores | Main columns |
| --- | --- | --- |
| `learner` | The child's profile and settings | `display_name`, `language`, `preferred_activities`, `calm_mode`, `picture_style` |
| `board_cards` | Picture cards on the communication board | `category`, `label_en`, `label_ar`, `image`, `is_visible`, `sort_order` |
| `communication_log` | Every tap on a board card | `learner_id`, `card_id`, `created_at` |
| `activities` | Game questions and their difficulty | `activity_type`, `skill`, `item_id`, `difficulty_level`, `item_rating` |
| `attempts` | Every answer the child gives (the activity dataset) | `correct`, `score`, `response_time_ms`, `hints_used`, `learner_rating`, `item_rating`, `source` |
| `skill_ratings` | The child's Elo rating per skill | `skill`, `elo_rating`, `attempt_count` |
| `model_versions` | Each trained AI model and its results | `auc`, `log_loss`, `brier`, `baseline_auc`, `file_path`, `is_active` |
| `recommendations` | Every activity the AI chose, and why | `activity_id`, `predicted_p`, `method`, `reason`, `elo_p` |
| `break_events` | Every break the AI suggested | `reason`, `session_minute`, `created_at` |

<details>
<summary><b>Full SQL of the tables</b> (from <code>App/python/database.py</code>)</summary>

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

### Where the SQL queries are

| File | What its SQL does |
| --- | --- |
| [`database.py`](App/python/database.py) | Creates the tables (`CREATE TABLE`), upgrades older database files (`ALTER TABLE`), adds the first child and board cards (`INSERT`), makes backups, and resets progress (`UPDATE`, `DELETE`) |
| [`learner_pages.py`](App/python/learner_pages.py) | Saves each answer (`INSERT INTO attempts`), board taps and breaks; updates the Elo ratings (`UPDATE skill_ratings`, `UPDATE activities`) |
| [`parent_pages.py`](App/python/parent_pages.py) | Dashboard totals (`COUNT`, `AVG`, `GROUP BY`), child profile and card settings (`UPDATE`), CSV export of the answers (`JOIN`) |
| [`ai_model.py`](App/python/ai_model.py) | Reads the answers to train the model, saves each model version, and saves every recommendation |
| [`ai_insights.py`](App/python/ai_insights.py) | The parent report: a subquery for each skill's current level and a window function (`COUNT(*) OVER ()`) for rating trends |
| [`ai_board.py`](App/python/ai_board.py) | Reads the board taps to suggest the next card |

To look inside the database, start the app once, then open `App/instance/autism_app.db` with a free viewer such
as [DB Browser for SQLite](https://sqlitebrowser.org/).

## Project structure

```
Start_App.bat          one double-click start file (Windows, portable copy)
README.md
App/
  app.py               main file: settings and starting the server
  requirements.txt     exact library versions
  python/              application code
    database.py          SQLite tables (SCHEMA), connection, backups, reset
    learner_pages.py     child pages: home, board, games, answer API
    parent_pages.py      parent pages: dashboard, report, profile, data
    ai_scoring.py        Elo rating and the break rule
    ai_model.py          trained recommendation model (scikit-learn)
    ai_insights.py       plain-language findings for parents
    ai_board.py          next-card suggestions on the board
    games.py, texts.py, security.py
  website/             HTML pages, CSS, JavaScript and fonts
  data/                datasets, picture symbols, photos, Arabic audio (see data/README.md)
  instance/            created on first run: database, models, backups (not in Git)
  runtime/             bundled Python 3.10 and libraries (Windows 64-bit), used by Start_App.bat
```

## Technology

Python 3.10, Flask 3.1, SQLite, scikit-learn 1.7 (HistGradientBoostingClassifier), pandas, NumPy.

## Data and credits

- **Picture symbols**: Tawasol Symbols, Mada Assistive Technology Center (Qatar), CC BY-SA 4.0.
- **Photos**: Wikimedia Commons and Flickr (CC0, CC BY, CC BY-SA, public domain). See `data/Photos/photos.csv`
  and the in-app **Photo credits** page.
- **Training data**: ASSISTments 2009-2010 skill-builder data (Feng, Heffernan & Koedinger, 2009). Neither
  the raw nor the prepared file is included. See `App/data/ASSISTments_2009_2010/README.md` for the terms and
  download link.
- **Arabic audio**: generated offline with Piper (voice ar_JO-kareem-medium), for non-commercial education use
  only.

This is a non-commercial academic project. Some of the content licenses above allow non-commercial use only.
