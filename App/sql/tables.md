# Database tables

The app's SQLite database has 9 tables. This page shows each one as a table: its columns, their type, and the
links between tables. It is made from the SQL in [`App/python/database.py`](../python/database.py), the same SQL
as [`schema.sql`](schema.sql).

**Primary key** = the column that identifies each row. **Link →** = this column points to a row in another table.

| # | Table | What it stores |
| --- | --- | --- |
| 1 | [`learner`](#learner) | The child's profile and settings. Every other child table links here. |
| 2 | [`board_cards`](#board_cards) | The picture cards on the communication board. |
| 3 | [`communication_log`](#communication_log) | One row for every tap on a board card. |
| 4 | [`activities`](#activities) | The game questions and how hard each one is. |
| 5 | [`attempts`](#attempts) | One row for every answer the child gives (the activity dataset). |
| 6 | [`skill_ratings`](#skill_ratings) | The child's current score (Elo rating) in each skill. |
| 7 | [`model_versions`](#model_versions) | Each trained AI model and how well it did. |
| 8 | [`recommendations`](#recommendations) | Every next activity the AI chose, and why. |
| 9 | [`break_events`](#break_events) | Every break the app suggested. |

## Relationships

Each line is a link: one row on the left can have **many** rows on the right. `learner` (the child) is the
center of the database; `activities` and `model_versions` are shared and do not belong to one child.

```mermaid
erDiagram
    learner ||--o{ board_cards : "has"
    board_cards ||--o{ communication_log : "is tapped in"
    learner ||--o{ communication_log : "taps"
    activities ||--o{ attempts : "is answered in"
    learner ||--o{ attempts : "answers"
    learner ||--o{ skill_ratings : "has a score in"
    model_versions ||--o{ recommendations : "makes"
    activities ||--o{ recommendations : "is chosen in"
    learner ||--o{ recommendations : "receives"
    learner ||--o{ break_events : "is offered"
```

| From (one) | To (many) | Linked by | In words |
| --- | --- | --- | --- |
| [`learner`](#learner) | [`board_cards`](#board_cards) | `board_cards.learner_id` → `learner.learner_id` | A child has many picture cards on the board |
| [`board_cards`](#board_cards) | [`communication_log`](#communication_log) | `communication_log.card_id` → `board_cards.card_id` | A card can be tapped many times |
| [`learner`](#learner) | [`communication_log`](#communication_log) | `communication_log.learner_id` → `learner.learner_id` | A child makes many taps |
| [`activities`](#activities) | [`attempts`](#attempts) | `attempts.activity_id` → `activities.activity_id` | A question can be answered many times |
| [`learner`](#learner) | [`attempts`](#attempts) | `attempts.learner_id` → `learner.learner_id` | A child gives many answers |
| [`learner`](#learner) | [`skill_ratings`](#skill_ratings) | `skill_ratings.learner_id` → `learner.learner_id` | A child has one score per skill (5 skills) |
| [`model_versions`](#model_versions) | [`recommendations`](#recommendations) | `recommendations.model_id` → `model_versions.model_id` | A trained model makes many choices |
| [`activities`](#activities) | [`recommendations`](#recommendations) | `recommendations.activity_id` → `activities.activity_id` | A question can be chosen many times |
| [`learner`](#learner) | [`recommendations`](#recommendations) | `recommendations.learner_id` → `learner.learner_id` | A child receives many choices from the AI |
| [`learner`](#learner) | [`break_events`](#break_events) | `break_events.learner_id` → `learner.learner_id` | A child can be offered many breaks |

## learner

The child's profile and settings. Every other child table links here.

| Column | Type | Key / rule | Meaning |
| --- | --- | --- | --- |
| `learner_id` | INTEGER | **Primary key** | Number of the child |
| `display_name` | TEXT | required | Child's name |
| `language` | TEXT | required, default `'en'` | en or ar |
| `preferred_activities` | TEXT | required, default `''` | Favorite skills, separated by commas |
| `calm_mode` | INTEGER | required, default `0` | 1 = no animations, softer colors |
| `picture_style` | TEXT | required, default `'symbols'` | symbols or photos on the board |
| `created_at` | TEXT | required, default `datetime('now', 'localtime')` | When the profile was made |

## board_cards

The picture cards on the communication board.

| Column | Type | Key / rule | Meaning |
| --- | --- | --- | --- |
| `card_id` | INTEGER | **Primary key** | Number of the card |
| `learner_id` | INTEGER | **Link →** [`learner`](#learner), required | Whose board it is |
| `category` | TEXT | required | Group, such as food or feelings |
| `label_ar` | TEXT | required | Arabic word |
| `label_en` | TEXT | required | English word |
| `image` | TEXT | required | Picture file |
| `is_visible` | INTEGER | required, default `1` | 1 = shown, 0 = hidden by the parent |
| `sort_order` | INTEGER | required, default `0` | Position on the board |

## communication_log

One row for every tap on a board card.

| Column | Type | Key / rule | Meaning |
| --- | --- | --- | --- |
| `log_id` | INTEGER | **Primary key** | Number of the tap |
| `learner_id` | INTEGER | **Link →** [`learner`](#learner), required | Which child tapped |
| `card_id` | INTEGER | **Link →** [`board_cards`](#board_cards), required | Which card was tapped |
| `created_at` | TEXT | required, default `datetime('now', 'localtime')` | When |

## activities

The game questions and how hard each one is.

| Column | Type | Key / rule | Meaning |
| --- | --- | --- | --- |
| `activity_id` | INTEGER | **Primary key** | Number of the question |
| `activity_type` | TEXT | required | matching, odd_one_out, listen or memory |
| `skill` | TEXT | required | colors, shapes, animals, emotions or numbers |
| `item_id` | TEXT | required | Unique name that rebuilds the question |
| `difficulty_level` | INTEGER | required | Level 1, 2, 3 ... |
| `item_rating` | REAL | required | How hard it is (Elo rating) |
| `answer_count` | INTEGER | required, default `0` | How many times it was answered |

## attempts

One row for every answer the child gives (the activity dataset).

| Column | Type | Key / rule | Meaning |
| --- | --- | --- | --- |
| `attempt_id` | INTEGER | **Primary key** | Number of the answer |
| `learner_id` | INTEGER | **Link →** [`learner`](#learner), required | Which child answered |
| `activity_id` | INTEGER | **Link →** [`activities`](#activities), required | Which question |
| `learner_rating` | REAL | required | Child's score before answering |
| `item_rating` | REAL | required | Question's difficulty before answering |
| `correct` | INTEGER | required | 1 = right, 0 = wrong |
| `score` | REAL | required | 0 to 1, lower with hints or slow answers |
| `response_time_ms` | INTEGER | required | Time to answer, in milliseconds |
| `hints_used` | INTEGER | required, default `0` | Number of hints |
| `session_minute` | REAL | required, default `0` | Minutes since the session started |
| `recent_accuracy` | REAL | required, default `0.5` | Share right in the last answers |
| `language` | TEXT | required, default `'en'` | en or ar |
| `timestamp` | TEXT | required | When |
| `source` | TEXT | required, default `'real'` | real (child) or demo (scripted) |

## skill_ratings

The child's current score (Elo rating) in each skill.

| Column | Type | Key / rule | Meaning |
| --- | --- | --- | --- |
| `learner_id` | INTEGER | **Primary key**, **Link →** [`learner`](#learner) | Which child |
| `skill` | TEXT | **Primary key** | Which skill |
| `elo_rating` | REAL | required, default `1200` | Current score (starts at 1200) |
| `attempt_count` | INTEGER | required, default `0` | Answers in this skill |
| `updated_at` | TEXT | required, default `datetime('now', 'localtime')` | Last change |

## model_versions

Each trained AI model and how well it did.

| Column | Type | Key / rule | Meaning |
| --- | --- | --- | --- |
| `model_id` | INTEGER | **Primary key** | Number of the model |
| `trained_at` | TEXT | required, default `datetime('now', 'localtime')` | When it was trained |
| `rows_used` | INTEGER | required | Answers used to train |
| `learners` | INTEGER | required | Learners in the training data |
| `auc` | REAL | required | Accuracy measure (higher is better) |
| `log_loss` | REAL | required | Error measure (lower is better) |
| `brier` | REAL | required | Error measure (lower is better) |
| `baseline_auc` | REAL | required | AUC of the Elo rating alone, for comparison |
| `baseline_log_loss` | REAL | required | Log loss of the Elo rating alone |
| `baseline_brier` | REAL | required | Brier score of the Elo rating alone |
| `band_rows` | INTEGER | required, default `0` | Answers the model placed in the 70-85 % band |
| `band_success` | REAL | required, default `0` | How many of them were really right |
| `training_data` | TEXT | required, default `''` | Which data files were used |
| `file_path` | TEXT | required | Saved model file |
| `is_active` | INTEGER | required, default `0` | 1 = the model in use |

## recommendations

Every next activity the AI chose, and why.

| Column | Type | Key / rule | Meaning |
| --- | --- | --- | --- |
| `rec_id` | INTEGER | **Primary key** | Number of the choice |
| `learner_id` | INTEGER | **Link →** [`learner`](#learner), required | For which child |
| `activity_id` | INTEGER | **Link →** [`activities`](#activities), required | Chosen question |
| `predicted_p` | REAL | required | Predicted chance the child gets it right |
| `method` | TEXT | required | model or elo |
| `reason` | TEXT | required, default `''` | start, level_up, same, easier or after_break |
| `model_id` | INTEGER | **Link →** [`model_versions`](#model_versions) | Which model chose it (empty for elo) |
| `elo_p` | REAL | optional | The Elo-only chance, for comparison |
| `created_at` | TEXT | required, default `datetime('now', 'localtime')` | When |

## break_events

Every break the app suggested.

| Column | Type | Key / rule | Meaning |
| --- | --- | --- | --- |
| `event_id` | INTEGER | **Primary key** | Number of the break |
| `learner_id` | INTEGER | **Link →** [`learner`](#learner), required | Which child |
| `reason` | TEXT | required | long_session or tired |
| `session_minute` | REAL | required, default `0` | Minute of the session |
| `created_at` | TEXT | required, default `datetime('now', 'localtime')` | When |
