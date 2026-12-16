"""Learner pages: home, communication board, games and the answer API (no login needed)."""
import csv
import time
from datetime import date, datetime
from statistics import median

from flask import Blueprint, abort, jsonify, redirect, render_template, request, send_from_directory, session, url_for

import ai_board
import ai_model
import ai_scoring
import games
from database import AUDIO_DIR, SYMBOLS_DIR, get_db
from texts import current_lang, t

bp = Blueprint("learner", __name__)
NEW_SESSION_AFTER_MIN = 10   # a pause of 10 minutes starts a new play session
PATH_REASONS = ("level_up", "same", "easier")   # decisions taken inside a game (see ai_model.next_in_path)
GAME_ORDER = ("matching", "odd_one_out", "listen", "memory")


def the_learner():
    return get_db().execute("SELECT * FROM learner ORDER BY learner_id LIMIT 1").fetchone()


@bp.app_context_processor
def calm_setting():
    """Calm mode (no animations, softer colors) is chosen by the parent and used by every child page."""
    def is_calm():
        learner = the_learner()
        return bool(learner and learner["calm_mode"])
    return {"calm": is_calm() if request.endpoint and request.endpoint.startswith("learner.") else False}


def preferred_skills(learner):
    return [s for s in learner["preferred_activities"].split(",") if s]


def session_minute():
    """Minutes since this play session started (used by the break rule and the model)."""
    now = time.time()
    if now - session.get("play_last", 0) > NEW_SESSION_AFTER_MIN * 60:
        session["play_start"], session["play_answers"] = now, []
    session["play_last"] = now
    return round((now - session["play_start"]) / 60, 1)


def stars_today(db, learner_id):
    """One star for every 3 correct answers today, at most 5 (a child-friendly number)."""
    correct = db.execute("SELECT COUNT(*) FROM attempts WHERE learner_id = ? AND correct = 1 AND date(timestamp) = ?",
                      (learner_id, date.today().isoformat())).fetchone()[0]
    return min(5, -(-correct // 3))


def activity_url(activity):
    return url_for(f"learner.{activity['activity_type']}", activity_id=activity["activity_id"])


def continue_activity(db, learner_id, activity_type=None, skill=None):
    """Where the child stopped: the next activity the AI chose inside a game (optionally one game and skill)."""
    sql = ("SELECT a.* FROM recommendations r JOIN activities a ON a.activity_id = r.activity_id "
           "WHERE r.learner_id = ? AND r.reason IN ('level_up', 'same', 'easier')")
    params = [learner_id]
    if activity_type:
        sql += " AND a.activity_type = ? AND a.skill = ?"
        params += [activity_type, skill]
    return db.execute(sql + " ORDER BY r.rec_id DESC LIMIT 1", params).fetchone()


def first_activity(db, activity_type, skill):
    return db.execute("SELECT * FROM activities WHERE activity_type = ? AND skill = ? ORDER BY difficulty_level, "
                      "item_id LIMIT 1", (activity_type, skill)).fetchone()


def streak_now(activity):
    """Correct answers in a row at this game, skill and level (3 in a row moves the child up a level)."""
    path = session.get("path") or {}
    if path.get("key") != f"{activity['activity_type']}-{activity['skill']}":
        return 0
    return trailing_correct(path.get("results", []))


def trailing_correct(results):
    count = 0
    for result in reversed(results):
        if result != 1:
            break
        count += 1
    return min(count, ai_model.STREAK_UP)


@bp.route("/")
def home():
    db, learner = get_db(), the_learner()
    activity, chance, _method = ai_model.recommend(db, learner["learner_id"], preferred_skills(learner))
    resume = continue_activity(db, learner["learner_id"])
    return render_template("01_home.html", lang=current_lang(), learner=learner, next_activity=activity,
                           next_url=activity_url(activity), chance=round(chance * 100),
                           resume=resume, resume_url=activity_url(resume) if resume else "",
                           stars=stars_today(db, learner["learner_id"]))


@bp.route("/board")
def board():
    learner = the_learner()
    cards = get_db().execute("SELECT * FROM board_cards WHERE learner_id = ? AND is_visible = 1 "
                             "ORDER BY sort_order", (learner["learner_id"],)).fetchall()
    cards = [dict(card) | {"pic": board_picture(card, learner["picture_style"])} for card in cards]
    return render_template("02_communication_board.html", lang=current_lang(), cards=cards,
                           suggestions=ai_board.explained_suggestions(get_db(), learner["learner_id"], None, current_lang()))


def board_picture(card, style):
    """The picture of a board card: its photo in photo mode (when there is one), otherwise the Tawasol symbol."""
    photo = games.board_photo(card["image"]) if style == "photos" else None
    return url_for("learner.photo", name=photo) if photo else url_for("learner.symbol", name=card["image"])


@bp.route("/audio/<path:name>")
def audio(name):
    """Recorded Arabic words, so Arabic speech works on every device, even one without an Arabic voice."""
    return send_from_directory(AUDIO_DIR, name, max_age=86400)


@bp.route("/photos/<path:name>")
def photo(name):
    """Real photos for the games and menus (data/Photos; licenses in photos.csv)."""
    return send_from_directory(games.PHOTO_DIR, name, max_age=86400)


@bp.route("/credits")
def credits():
    """Who took each photo and its license (CC BY and CC BY-SA ask for this credit)."""
    path = games.PHOTO_DIR / "photos.csv"
    rows = []
    if path.exists():
        with open(path, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    return render_template("13_photo_credits.html", lang="en", photos=rows)


@bp.route("/symbols/<path:name>")
def symbol(name):
    """Picture symbols are served from the dataset folder (send_from_directory blocks paths outside it)."""
    return send_from_directory(SYMBOLS_DIR, name, max_age=86400)


@bp.post("/api/board/tap")
def board_tap():
    """Every tapped card is saved in the communication log (it shows which needs are expressed most)."""
    db, learner = get_db(), the_learner()
    card = db.execute("SELECT card_id FROM board_cards WHERE card_id = ? AND learner_id = ?",
                      (request.get_json(force=True).get("card_id"), learner["learner_id"])).fetchone()
    if card is None:
        abort(404)
    db.execute("INSERT INTO communication_log (learner_id, card_id) VALUES (?, ?)",
               (learner["learner_id"], card["card_id"]))
    db.commit()
    return jsonify(saved=True, suggestions=ai_board.explained_suggestions(db, learner["learner_id"], card["card_id"], current_lang()))


@bp.route("/play")
def play():
    db, learner = get_db(), the_learner()
    activity, _chance, _method = ai_model.recommend(db, learner["learner_id"], preferred_skills(learner))
    # every game of every skill opens at the child's own level (level 1 the first time)
    menu = {skill: [continue_activity(db, learner["learner_id"], game, skill) or first_activity(db, game, skill)
                    for game in GAME_ORDER] for skill in games.GROUPS}
    return render_template("03_games.html", lang=current_lang(), next_activity=activity,
                           next_url=activity_url(activity), menu=menu, activity_url=activity_url)


def load_activity(activity_id, activity_type):
    activity = get_db().execute("SELECT * FROM activities WHERE activity_id = ? AND activity_type = ?",
                                (activity_id, activity_type)).fetchone()
    if activity is None:
        abort(404)
    return activity


def choice_game(activity_id, activity_type):
    """Matching, Odd one out and Listen and find share one page: a question with picture choices."""
    activity = load_activity(activity_id, activity_type)
    question = games.question(activity_type, activity["item_id"], activity["skill"], activity["difficulty_level"])
    return render_template("04_picture_games.html", lang=current_lang(), activity=activity, question=question,
                           streak=streak_now(activity), levels=games.levels_of(activity_type),
                           hints_allowed=games.hints_allowed(activity_type, activity["difficulty_level"]))


@bp.route("/play/matching/<int:activity_id>")
def matching(activity_id):
    return choice_game(activity_id, "matching")


@bp.route("/play/odd_one_out/<int:activity_id>")
def odd_one_out(activity_id):
    return choice_game(activity_id, "odd_one_out")


@bp.route("/play/listen/<int:activity_id>")
def listen(activity_id):
    return choice_game(activity_id, "listen")


@bp.route("/play/memory/<int:activity_id>")
def memory(activity_id):
    activity = load_activity(activity_id, "memory")
    cards = games.memory_cards(activity["item_id"], activity["skill"], activity["difficulty_level"])
    return render_template("05_memory_game.html", lang=current_lang(), activity=activity, cards=cards,
                           streak=streak_now(activity), levels=games.levels_of("memory"))


@bp.post("/api/answer")
def answer():
    """Score one answer, save it, update the Elo ratings, check for a break and choose the next activity."""
    data = request.get_json(force=True)
    db, learner = get_db(), the_learner()
    activity = db.execute("SELECT * FROM activities WHERE activity_id = ?", (data.get("activity_id"),)).fetchone()
    if activity is None:
        abort(404)
    correct = is_correct(activity, data)
    hints, response_ms = int(data.get("hints", 0)), max(int(data.get("response_ms", 0)), 1)
    minute = session_minute()
    save_answer(db, learner, activity, correct, hints, response_ms, minute, current_lang())
    session["play_answers"] = (session.get("play_answers", []) + [[int(correct), response_ms]])[-10:]
    usual_times = [r[0] for r in db.execute("SELECT response_time_ms FROM attempts WHERE learner_id = ?",
                                            (learner["learner_id"],))]
    break_reason = ai_scoring.needs_break(session["play_answers"], usual_times, minute)
    if break_reason:   # start counting again, so the same suggestion is not repeated after every answer
        session["play_start"], session["play_answers"] = time.time(), []
        db.execute("INSERT INTO break_events (learner_id, reason, session_minute) VALUES (?, ?, ?)",
                   (learner["learner_id"], break_reason, minute))
        db.commit()
    nxt, chance, method, reason, streak = next_step(db, learner, activity, correct, minute)
    return jsonify(correct=correct, stars_today=stars_today(db, learner["learner_id"]), break_reason=break_reason,
                   next_url=activity_url(nxt), easy_url=url_for("learner.easier"), ai_reason=reason, streak=streak,
                   next_level=nxt["difficulty_level"], chance=round(chance * 100), method=method,
                   ai_text=t(f"ai_{reason}", current_lang(), n=nxt["difficulty_level"], p=round(chance * 100)))


def next_step(db, learner, activity, correct, minute):
    """The AI keeps the learner on this game and skill and decides the next level (see ai_model.next_in_path)."""
    key = f"{activity['activity_type']}-{activity['skill']}"
    path = session.get("path") or {}
    if path.get("key") != key:
        path = {"key": key, "results": []}
    path["results"] = (path["results"] + [int(correct)])[-5:]
    nxt, chance, method, reason = ai_model.next_in_path(db, learner["learner_id"], activity, path["results"], minute)
    streak = trailing_correct(path["results"])       # shown to the child as filled circles
    if nxt["difficulty_level"] != activity["difficulty_level"]:
        path["results"] = []                          # a new level starts a new streak
    session["path"] = path
    return nxt, chance, method, reason, streak


def is_correct(activity, data):
    if activity["activity_type"] in games.CHOICE_GAMES:
        question = games.question(activity["activity_type"], activity["item_id"], activity["skill"],
                                  activity["difficulty_level"])
        return int(data.get("choice", -1)) == question["answer_index"]
    return games.memory_is_correct(int(data.get("mistakes", 99)), games.MEMORY_PAIRS[activity["difficulty_level"]])


def save_answer(db, learner, activity, correct, hints, response_ms, minute, lang):
    learner_id, skill = learner["learner_id"], activity["skill"]
    db.execute("INSERT OR IGNORE INTO skill_ratings (learner_id, skill) VALUES (?, ?)", (learner_id, skill))
    rating = db.execute("SELECT * FROM skill_ratings WHERE learner_id = ? AND skill = ?", (learner_id, skill)).fetchone()
    times = [r[0] for r in db.execute("SELECT a.response_time_ms FROM attempts a JOIN activities t ON "
                                      "t.activity_id = a.activity_id WHERE a.learner_id = ? AND t.skill = ?",
                                      (learner_id, skill))]
    recent = [r[0] for r in db.execute("SELECT correct FROM attempts WHERE learner_id = ? "
                                       "ORDER BY attempt_id DESC LIMIT 5", (learner_id,))]
    score = ai_scoring.answer_score(correct, hints, response_ms, median(times) if times else None)
    new_r, new_d = ai_scoring.update_ratings(rating["elo_rating"], activity["item_rating"], score,
                                             rating["attempt_count"] + 1, activity["answer_count"] + 1)
    # the attempt keeps the ratings from BEFORE the answer, so the model never sees the future
    db.execute("INSERT INTO attempts (learner_id, activity_id, learner_rating, item_rating, correct, score, "
               "response_time_ms, hints_used, session_minute, recent_accuracy, language, timestamp) "
               "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
               (learner_id, activity["activity_id"], rating["elo_rating"], activity["item_rating"], int(correct),
                score, response_ms, hints, minute, sum(recent) / len(recent) if recent else 0.5, lang,
                datetime.now().isoformat(sep=" ", timespec="seconds")))
    db.execute("UPDATE skill_ratings SET elo_rating = ?, attempt_count = attempt_count + 1, "
               "updated_at = datetime('now', 'localtime') WHERE learner_id = ? AND skill = ?", (new_r, learner_id, skill))
    db.execute("UPDATE activities SET item_rating = ?, answer_count = answer_count + 1 WHERE activity_id = ?",
               (new_d, activity["activity_id"]))
    db.commit()


@bp.route("/play/easier")
def easier():
    """After a break: an easy, familiar activity (chance of success about 90 %)."""
    db, learner = get_db(), the_learner()
    activity, _chance, _method = ai_model.recommend(db, learner["learner_id"], preferred_skills(learner),
                                                  after_break=True)
    return redirect(activity_url(activity))
