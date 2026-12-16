"""AI layer 2: the trained recommendation model (report Sections 3.5.3 and 5.3.2).

1. make_features()   turns answers into the 11 model inputs (Table 36)
2. evaluate()        checks the model against the Elo-only baseline with 5-fold cross-validation
   ... and draws the evidence for the "How the AI works" page: calibration, ROC curve, feature importance
3. train_and_save()  trains on all rows, saves the file and switches it on only if it beats the baseline
4. recommend()       picks the next activity with a chance of success closest to 75 %
5. next_in_path()    keeps the learner on one game and skill and moves the level up or down
"""
import json
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score, roc_curve
from sklearn.model_selection import GroupKFold

from ai_scoring import START_RATING, expected

SKILLS = ["colors", "shapes", "animals", "emotions", "numbers"]
GAME_TYPES = ["matching", "memory", "odd_one_out", "listen"]
FEATURES = ["learner_rating", "item_rating", "rating_gap", "elo_expected", "recent_accuracy",
            "recent_time_ratio", "recent_hint_rate", "session_minute", "hour_of_day", "game_code", "skill_code"]
TARGET, BAND = 0.75, (0.70, 0.85)
AFTER_BREAK_TARGET = 0.90
STREAK_UP, STREAK_DOWN = 3, 2      # 3 correct in a row: try a higher level; 2 wrong in a row: an easier one
UP_MIN_CHANCE = 0.60               # ...but only if the AI predicts at least 60 % success at the higher level
IMPORTANCE_ROWS = 20_000           # held-out answers used to measure what the model pays attention to
FEATURE_NAMES = {"learner_rating": "Child's skill rating", "item_rating": "Difficulty of the question",
                 "rating_gap": "Skill minus difficulty", "elo_expected": "Elo chance",
                 "recent_accuracy": "Last 5 answers correct", "recent_time_ratio": "Speed (vs usual)",
                 "recent_hint_rate": "Hints in last 5", "session_minute": "Minutes into the session",
                 "hour_of_day": "Time of day", "game_code": "Which game", "skill_code": "Which skill"}


# ===== 1. FEATURES =====
def make_features(answers: pd.DataFrame) -> pd.DataFrame:
    """Add the model inputs to a table of answers. Only earlier answers are used (no data leakage)."""
    # a stable sort keeps each learner's answers in the order they happened (files are stored in time order)
    df = answers.sort_values("learner_key", kind="mergesort").reset_index(drop=True)
    by_learner = df.groupby("learner_key")
    earlier_correct = by_learner["correct"].shift(1)           # shift(1) = the previous answers only
    earlier_time = by_learner["response_time_ms"].shift(1)
    earlier_hints = by_learner["hints_used"].shift(1)
    key = df["learner_key"]
    df["recent_accuracy"] = earlier_correct.groupby(key).transform(lambda s: s.rolling(5, 1).mean()).fillna(0.5)
    recent_time = earlier_time.groupby(key).transform(lambda s: s.rolling(5, 1).mean())
    usual_time = earlier_time.groupby(key).transform(lambda s: s.expanding().median())
    df["recent_time_ratio"] = (recent_time / usual_time).fillna(1.0)
    df["recent_hint_rate"] = earlier_hints.groupby(key).transform(lambda s: s.rolling(5, 1).mean()).fillna(0.0)
    return add_simple_features(df)


def add_simple_features(df: pd.DataFrame) -> pd.DataFrame:
    df["rating_gap"] = df["learner_rating"] - df["item_rating"]
    df["elo_expected"] = [expected(r, d) for r, d in zip(df["learner_rating"], df["item_rating"])]
    # an unknown time, game or skill (e.g. in the public dataset) is left empty, so the model simply ignores it
    df["hour_of_day"] = pd.to_datetime(df["timestamp"], errors="coerce").dt.hour
    df["game_code"] = df["activity_type"].map({g: i for i, g in enumerate(GAME_TYPES)}).fillna(-1)
    df["skill_code"] = df["skill"].map({s: i for i, s in enumerate(SKILLS)}).fillna(-1)
    return df


def load_answers(db, training_csv: Path | None) -> pd.DataFrame:
    """Real answers stored in the database (scripted demo answers are left out) plus a training file: the real
    ASSISTments answers (tools/prepare_real_data.py) or, if missing, the simulated learners (tools/make_synthetic_data.py)."""
    real = pd.read_sql_query(
        "SELECT 'real-' || a.learner_id AS learner_key, a.timestamp, a.learner_rating, a.item_rating, a.correct, "
        "a.response_time_ms, a.hints_used, a.session_minute, t.activity_type, t.skill "
        "FROM attempts a JOIN activities t ON t.activity_id = a.activity_id "
        "WHERE a.source = 'real' ORDER BY a.attempt_id", db)
    parts = [real] if len(real) else []
    if training_csv and Path(training_csv).exists():
        parts.append(pd.read_csv(training_csv, keep_default_na=False, na_values=[""]))
    if not parts:
        raise ValueError("There are no answers yet. Play some games or run tools/make_synthetic_data.py first.")
    return make_features(pd.concat(parts, ignore_index=True))


# ===== 2. EVALUATION =====
def new_model():
    return HistGradientBoostingClassifier(learning_rate=0.1, max_iter=200, max_leaf_nodes=15, early_stopping=True,
                                          categorical_features=[FEATURES.index("game_code"),
                                                                FEATURES.index("skill_code")], random_state=7)


def evaluate(df: pd.DataFrame) -> dict:
    """5-fold cross-validation grouped by learner: a learner is never in both the training and the test part."""
    x, y = df[FEATURES].to_numpy(float), df["correct"].to_numpy(int)
    predicted = np.zeros(len(df))
    for train_rows, test_rows in GroupKFold(n_splits=5).split(x, y, df["learner_key"]):
        fold_model = new_model().fit(x[train_rows], y[train_rows])
        predicted[test_rows] = fold_model.predict_proba(x[test_rows])[:, 1]
    baseline = df["elo_expected"].clip(1e-6, 1 - 1e-6).to_numpy()
    report = {"calibration": {"model": calibration(y, predicted), "elo": calibration(y, baseline)},
              "roc": {"model": roc_points(y, predicted), "elo": roc_points(y, baseline)},
              "importance": importance(fold_model, x[test_rows], y[test_rows])}   # last fold: learners it never saw
    return {"rows": len(df), "learners": int(df["learner_key"].nunique()),
            "auc": float(roc_auc_score(y, predicted)), "log_loss": float(log_loss(y, predicted)),
            "brier": float(brier_score_loss(y, predicted)),
            "baseline_auc": float(roc_auc_score(y, baseline)), "baseline_log_loss": float(log_loss(y, baseline)),
            "baseline_brier": float(brier_score_loss(y, baseline)),
            **band_check(y, predicted), "report": report}


def calibration(y, predicted, bins=10):
    """[predicted, really correct] per tenth of the predictions: a trustworthy model lies on the diagonal."""
    edges = np.minimum((predicted * bins).astype(int), bins - 1)
    return [[round(float(predicted[edges == b].mean()), 3), round(float(y[edges == b].mean()), 3)]
            for b in range(bins) if (edges == b).sum() >= 20]


def roc_points(y, predicted, points=21):
    """About 20 [false alarm rate, hit rate] points of the ROC curve (the area under it is the AUC)."""
    fpr, tpr, _ = roc_curve(y, predicted)
    keep = np.unique(np.linspace(0, len(fpr) - 1, points).astype(int))
    return [[round(float(fpr[i]), 3), round(float(tpr[i]), 3)] for i in keep]


def importance(model, x, y):
    """How much the AUC drops when one input is shuffled: a bigger drop = the model relies on it more."""
    rows = np.random.default_rng(7).permutation(len(x))[:IMPORTANCE_ROWS]
    result = permutation_importance(model, x[rows], y[rows], scoring="roc_auc", n_repeats=3, random_state=7)
    pairs = sorted(zip(FEATURES, result.importances_mean), key=lambda pair: -pair[1])
    return [[FEATURE_NAMES[name], round(max(float(drop), 0.0), 4)] for name, drop in pairs]


def band_check(y, predicted):
    """How often learners really succeeded when the model predicted a 70-85 % chance (the recommendation band)."""
    in_band = (predicted >= BAND[0]) & (predicted <= BAND[1])
    return {"band_rows": int(in_band.sum()), "band_success": float(y[in_band].mean()) if in_band.any() else 0.0}


def train_and_save(db, model_folder: Path, training_csv: Path | None) -> dict:
    df = load_answers(db, training_csv)
    result = evaluate(df)
    result["is_active"] = result["auc"] > result["baseline_auc"] and result["log_loss"] < result["baseline_log_loss"]
    model = new_model().fit(df[FEATURES].to_numpy(float), df["correct"].to_numpy(int))
    model_folder.mkdir(parents=True, exist_ok=True)
    cursor = db.execute(
        "INSERT INTO model_versions (rows_used, learners, auc, log_loss, brier, baseline_auc, baseline_log_loss, "
        "baseline_brier, band_rows, band_success, training_data, file_path, is_active) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?)",
        (result["rows"], result["learners"], result["auc"], result["log_loss"], result["brier"],
         result["baseline_auc"], result["baseline_log_loss"], result["baseline_brier"], result["band_rows"],
         result["band_success"], Path(training_csv).name if training_csv else "database only", int(result["is_active"])))
    result["model_id"] = cursor.lastrowid
    path = model_folder / f"model_v{cursor.lastrowid}.joblib"
    joblib.dump(model, path)
    report = {key: value for key, value in result.items() if key != "report"} | result.pop("report")
    path.with_suffix(".json").write_text(json.dumps(report, indent=1), encoding="utf-8")   # evidence for the AI page
    # only the file name is stored, so the project folder can be moved or copied to another computer
    db.execute("UPDATE model_versions SET file_path = ? WHERE model_id = ?", (path.name, cursor.lastrowid))
    if result["is_active"]:  # only one model is switched on at a time
        db.execute("UPDATE model_versions SET is_active = 0 WHERE model_id != ?", (cursor.lastrowid,))
    db.commit()
    return result


# ===== 3. RECOMMENDATION =====
_loaded_models = {}


def model_folder(db):
    """Trained models are kept in a 'models' folder next to the database file."""
    database_file = db.execute("PRAGMA database_list").fetchone()[2]
    return Path(database_file).parent / "models"


def active_model(db):
    """The switched-on model, or (None, None) so that recommendations safely fall back to Elo."""
    row = db.execute("SELECT * FROM model_versions WHERE is_active = 1 ORDER BY model_id DESC LIMIT 1").fetchone()
    if row is None:
        return None, None
    path = model_folder(db) / Path(row["file_path"]).name
    if path not in _loaded_models:
        try:
            _loaded_models[path] = joblib.load(path)
        except (OSError, ValueError):   # file missing or damaged: never break the learner's page
            return None, None
    return row["model_id"], _loaded_models[path]


def model_report(db):
    """The saved evidence (calibration, ROC, importance) of the model in use, or None before a retrain."""
    row = db.execute("SELECT file_path FROM model_versions WHERE is_active = 1 ORDER BY model_id DESC LIMIT 1").fetchone()
    path = model_folder(db) / Path(row["file_path"]).with_suffix(".json").name if row else None
    if path is None or not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def predict_chances(db, learner_id, activities, session_minute):
    """Chance of success for each activity: the trained model if one is switched on, otherwise Elo.
    Returns (chances, method, model_id, elo_chances); the Elo chances are kept to show both side by side."""
    ratings = {r["skill"]: r["elo_rating"] for r in db.execute(
        "SELECT skill, elo_rating FROM skill_ratings WHERE learner_id = ?", (learner_id,))}
    last = db.execute("SELECT correct, response_time_ms, hints_used FROM attempts WHERE learner_id = ? "
                      "ORDER BY attempt_id DESC LIMIT 200", (learner_id,)).fetchall()
    recent = last[:5]
    usual_time = float(np.median([a["response_time_ms"] for a in last])) if last else 0
    recent_time = float(np.mean([a["response_time_ms"] for a in recent])) if recent else 0
    df = add_simple_features(pd.DataFrame([{
        "learner_rating": ratings.get(a["skill"], START_RATING), "item_rating": a["item_rating"],
        "activity_type": a["activity_type"], "skill": a["skill"], "timestamp": datetime.now(),
        "recent_accuracy": float(np.mean([r["correct"] for r in recent])) if recent else 0.5,
        "recent_time_ratio": recent_time / usual_time if usual_time else 1.0,
        "recent_hint_rate": float(np.mean([r["hints_used"] for r in recent])) if recent else 0.0,
        "session_minute": session_minute} for a in activities]))
    elo = df["elo_expected"].tolist()
    model_id, model = active_model(db)
    if model is None:
        return elo, "elo", None, elo
    return model.predict_proba(df[FEATURES].to_numpy(float))[:, 1].tolist(), "model", model_id, elo


def what_if(db, learner_id, game, skill, level):
    """'Try it' on the AI page: the predicted chance for this child at one game, skill and level."""
    activities = db.execute("SELECT * FROM activities WHERE activity_type = ? AND skill = ? AND difficulty_level = ?",
                            (game, skill, level)).fetchall()
    if not activities:
        raise ValueError(f"There is no {game} activity for {skill} at level {level}.")
    chances, method, _model_id, elo = predict_chances(db, learner_id, activities, 0.0)
    return {"chance": float(np.mean(chances)), "elo": float(np.mean(elo)), "method": method, "items": len(activities)}


def recommend(db, learner_id, skills=None, session_minute=0.0, skip_activity_id=None, after_break=False):
    """Choose the activity whose chance of success is closest to 75 % (90 % right after a break)."""
    activities = [a for a in db.execute("SELECT * FROM activities ORDER BY item_id").fetchall()
                  if (not skills or a["skill"] in skills) and a["activity_id"] != skip_activity_id]
    chances, method, model_id, elo = predict_chances(db, learner_id, activities, session_minute)
    elo_of = {a["activity_id"]: e for a, e in zip(activities, elo)}
    played = {r["activity_id"]: r["n"] for r in db.execute(
        "SELECT activity_id, COUNT(*) AS n FROM attempts WHERE learner_id = ? GROUP BY activity_id", (learner_id,))}
    target = AFTER_BREAK_TARGET if after_break else TARGET

    def order(pair):
        activity, p = pair
        outside_band = not (BAND[0] <= p <= BAND[1]) and not after_break
        # inside the 70-85 % band first, then closest to the target, then the more familiar activity
        return outside_band, round(abs(p - target), 3), -played.get(activity["activity_id"], 0)

    best, chance = min(zip(activities, chances), key=order)
    save_recommendation(db, learner_id, best, chance, method, model_id, "after_break" if after_break else "start",
                        elo_of[best["activity_id"]])
    return best, chance, method


def save_recommendation(db, learner_id, activity, chance, method, model_id, reason, elo_p=None):
    db.execute("INSERT INTO recommendations (learner_id, activity_id, predicted_p, method, model_id, reason, elo_p) "
               "VALUES (?, ?, ?, ?, ?, ?, ?)",
               (learner_id, activity["activity_id"], chance, method, model_id, reason, elo_p))
    db.commit()


# ===== 4. ADAPTIVE LEARNING PATH =====
def next_in_path(db, learner_id, current, results, session_minute):
    """Next item of the SAME game and skill, so the learner sees the difficulty change.

    results = this path's recent answers (1 correct, 0 wrong), newest last. The AI predicts the chance of
    success for the items one level below, at the same level and one level above, then:
      - 3 correct in a row and >= 60 % predicted at the higher level -> level up
      - 2 wrong in a row                                             -> easier level
      - otherwise -> stay on the level, with the item whose chance is closest to 75 %
    The level changes ONLY by these two rules, so the three "next level" circles the child sees are always true.
    Returns (activity, chance, method, reason) with reason "level_up", "easier" or "same".
    """
    level = current["difficulty_level"]
    candidates = db.execute(
        "SELECT * FROM activities WHERE activity_type = ? AND skill = ? AND difficulty_level BETWEEN ? AND ? "
        "ORDER BY item_id", (current["activity_type"], current["skill"], level - 1, level + 1)).fetchall()
    chances, method, model_id, elo = predict_chances(db, learner_id, candidates, session_minute)
    elo_of = {a["activity_id"]: e for a, e in zip(candidates, elo)}
    by_level = {}
    for activity, p in zip(candidates, chances):
        by_level.setdefault(activity["difficulty_level"], []).append((activity, p))

    def closest(pairs):
        return min(pairs, key=lambda pair: abs(pair[1] - TARGET)) if pairs else None

    up, down = closest(by_level.get(level + 1, [])), closest(by_level.get(level - 1, []))
    same = [pair for pair in by_level[level] if pair[0]["activity_id"] != current["activity_id"]]
    if results[-STREAK_UP:] == [1] * STREAK_UP and up and up[1] >= UP_MIN_CHANCE:
        choice = up
    elif results[-STREAK_DOWN:] == [0] * STREAK_DOWN and down:
        choice = down
    else:                                              # a new question at the same level (memory: the same board)
        choice = closest(same) or closest(by_level[level])
    activity, chance = choice
    new_level = activity["difficulty_level"]
    reason = "level_up" if new_level > level else ("easier" if new_level < level else "same")
    save_recommendation(db, learner_id, activity, chance, method, model_id, reason, elo_of[activity["activity_id"]])
    return activity, chance, method, reason
