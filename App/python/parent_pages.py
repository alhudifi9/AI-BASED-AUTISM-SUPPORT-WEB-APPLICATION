"""Parent pages: the parent password, progress dashboard, AI insights report, child profile, board cards, AI model."""
import csv
import io
from datetime import date

from flask import Blueprint, Response, current_app, flash, jsonify, redirect, render_template, request, session, url_for

import ai_board
import ai_insights
import ai_model
import ai_scoring
import games
from database import BASE_DIR, DATASET_DIR, get_db, latest_backup, reset_progress
from learner_pages import the_learner
from security import check_parent_password, close_parent_area, parent_is_in, parent_required
from texts import SKILL_TITLES, current_lang

bp = Blueprint("parent", __name__, url_prefix="/parent")
SYNTHETIC_CSV = DATASET_DIR / "synthetic_attempts.csv"
REAL_CSV = DATASET_DIR / "ASSISTments_2009_2010" / "prepared_attempts.csv"
MODEL_FOLDER = BASE_DIR / "instance" / "models"


def training_file():
    """Train on real student answers when they are available, otherwise on the simulated learners."""
    return REAL_CSV if REAL_CSV.exists() else SYNTHETIC_CSV


def active_model_row(db):
    return db.execute("SELECT * FROM model_versions WHERE is_active = 1 ORDER BY model_id DESC LIMIT 1").fetchone()


# ===== PARENT PASSWORD (one easy password, no accounts: the application runs on the family's own computer) =====
@bp.route("", methods=["GET", "POST"])
def check():
    next_page = request.args.get("next", "")
    target = next_page if next_page.startswith("/parent/") else url_for("parent.dashboard")
    if parent_is_in():
        return redirect(target)
    if request.method == "POST":
        is_right = check_parent_password(request.form.get("password", ""))
        if request.headers.get("X-Live-Check") == "1":   # checked while typing: opens as soon as it is right
            return jsonify(ok=is_right, next=target if is_right else "")
        if is_right:
            return redirect(target)
        flash("That is not the parent password. Try again.")
    return render_template("06_parent_check.html", lang=current_lang())


@bp.route("/close")
def close():
    close_parent_area()
    return redirect(url_for("learner.home"))


# ===== PROGRESS DASHBOARD =====
@bp.route("/dashboard")
@parent_required
def dashboard():
    db, learner = get_db(), the_learner()
    lid = learner["learner_id"]
    totals = db.execute("SELECT COUNT(*) AS answers, COALESCE(AVG(correct), 0) AS accuracy, "
                        "COUNT(DISTINCT date(timestamp)) AS days FROM attempts WHERE learner_id = ?", (lid,)).fetchone()
    skills = [dict(r) | {"stars": ai_scoring.stars_for_rating(r["elo_rating"])} for r in db.execute(
        "SELECT * FROM skill_ratings WHERE learner_id = ? ORDER BY skill", (lid,))]
    played = [s for s in skills if s["attempt_count"] > 0]
    summary = ai_insights.decisions_summary(db, lid, active_model_row(db))
    summary |= {"strongest": max(played, key=lambda s: s["elo_rating"])["skill"] if played else None,
                "practice": min(played, key=lambda s: s["elo_rating"])["skill"] if played else None}
    week = ai_insights.report(db, lid, 7, active_model_row(db))
    top_cards = db.execute("SELECT c.image, c.label_en, COUNT(*) AS taps FROM communication_log l JOIN board_cards c "
                           "ON c.card_id = l.card_id WHERE l.learner_id = ? AND l.created_at >= date('now', 'localtime', '-7 days') "
                           "GROUP BY c.card_id ORDER BY taps DESC LIMIT 3", (lid,)).fetchall()
    return render_template("07_progress_dashboard.html", lang=current_lang(), learner=learner, totals=totals,
                           skills=skills, insights=summary, week=week, top_cards=top_cards,
                           headline=ai_insights.headline(week),
                           trend={t["skill"]: t["change"] for t in week["trends"]})




# ===== AI INSIGHTS REPORT (printable) =====
@bp.route("/report")
@parent_required
def insights_report():
    days = 30 if request.args.get("days") == "30" else 7
    db, learner = get_db(), the_learner()
    return render_template("12_insights_report.html", lang=current_lang(), learner=learner, today=date.today(),
                           report=ai_insights.report(db, learner["learner_id"], days, active_model_row(db)))


# ===== RESET PROGRESS (start the levels again, or delete everything) =====
@bp.route("/reset", methods=["GET", "POST"])
@parent_required
def reset():
    db, learner = get_db(), the_learner()
    if request.method == "POST":
        everything = request.form.get("what") == "everything"
        if request.form.get("confirm") != "yes":
            flash("Nothing was changed: tick the box to confirm.")
            return redirect(url_for("parent.reset"))
        backup = reset_progress(db, learner["learner_id"], everything)
        session.pop("path", None)                                   # the game streak starts again too
        flash(("All progress was deleted." if everything else "All games start again at level 1; the answers are kept.")
              + f" A copy was saved first ({backup.name}).")
        return redirect(url_for("parent.dashboard"))
    counts = db.execute("SELECT (SELECT COUNT(*) FROM attempts WHERE learner_id = ?), "
                        "(SELECT COUNT(*) FROM communication_log WHERE learner_id = ?)",
                        (learner["learner_id"], learner["learner_id"])).fetchone()
    return render_template("14_reset_progress.html", lang=current_lang(), answers=counts[0], taps=counts[1])


# ===== CHILD PROFILE =====
@bp.route("/profile", methods=["GET", "POST"])
@parent_required
def profile():
    db, learner = get_db(), the_learner()
    if request.method == "POST":
        language = "ar" if request.form.get("language") == "ar" else "en"
        skills = ",".join(s for s in request.form.getlist("skills") if s in SKILL_TITLES)
        calm = 1 if request.form.get("calm_mode") == "1" else 0
        style = "photos" if request.form.get("picture_style") == "photos" else "symbols"
        db.execute("UPDATE learner SET language = ?, preferred_activities = ?, calm_mode = ?, picture_style = ? "
                   "WHERE learner_id = ?", (language, skills, calm, style, learner["learner_id"]))
        db.commit()
        flash("The child profile was saved.")
        return redirect(url_for("parent.profile"))
    return render_template("08_learner_profile.html", lang=current_lang(), learner=learner,
                           chosen=learner["preferred_activities"].split(","))


# ===== BOARD CARDS: show or hide picture cards =====
@bp.route("/board", methods=["GET", "POST"])
@parent_required
def board_settings():
    db, learner = get_db(), the_learner()
    if request.method == "POST":
        db.execute("UPDATE board_cards SET is_visible = 1 - is_visible WHERE card_id = ? AND learner_id = ?",
                   (request.form.get("card_id", type=int), learner["learner_id"]))
        db.commit()
        return redirect(url_for("parent.board_settings"))
    cards = db.execute("SELECT * FROM board_cards WHERE learner_id = ? ORDER BY sort_order",
                       (learner["learner_id"],)).fetchall()
    return render_template("09_board_settings.html", lang=current_lang(), cards=cards,
                           patterns=ai_board.board_patterns(db, learner["learner_id"]))


# ===== HOW THE AI WORKS: data, model evidence, live decisions, try it =====
@bp.route("/data")
@parent_required
def data():
    db, learner = get_db(), the_learner()
    counts = {name: db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]  # fixed table names, not user input
              for name in ("attempts", "communication_log", "recommendations")}
    models = db.execute("SELECT * FROM model_versions ORDER BY model_id DESC LIMIT 5").fetchall()
    decisions = db.execute("SELECT r.*, a.skill, a.activity_type, a.difficulty_level FROM recommendations r JOIN "
                           "activities a ON a.activity_id = r.activity_id WHERE r.learner_id = ? ORDER BY r.rec_id DESC "
                           "LIMIT 12", (learner["learner_id"],)).fetchall()
    return render_template("10_data_and_ai_model.html", lang=current_lang(), counts=counts, models=models,
                           backup=latest_backup(current_app.config["DATABASE"]), report=ai_model.model_report(db),
                           active=active_model_row(db), decisions=decisions, learner=learner,
                           synthetic_rows=count_lines(SYNTHETIC_CSV), real_rows=count_lines(REAL_CSV),
                           games=games.CHOICE_GAMES + ("memory",))


@bp.post("/data/what-if")
@parent_required
def what_if():
    """Try the AI: the predicted chance of success for one game, skill and level (nothing is saved)."""
    data = request.get_json(force=True)
    game, skill, level = data.get("game"), data.get("skill"), int(data.get("level", 1))
    if game not in games.CHOICE_GAMES + ("memory",) or skill not in SKILL_TITLES or not 1 <= level <= games.levels_of(game):
        return jsonify(error="Choose a game, a skill and a level that exist."), 400
    return jsonify(ai_model.what_if(get_db(), the_learner()["learner_id"], game, skill, level))


def count_lines(path):
    if not path.exists():
        return 0
    with open(path, encoding="utf-8") as f:
        return sum(1 for _ in f) - 1


@bp.route("/data/export.csv")
@parent_required
def export_csv():
    rows = get_db().execute("SELECT a.*, t.activity_type, t.skill, t.item_id, t.difficulty_level FROM attempts a "
                            "JOIN activities t ON t.activity_id = a.activity_id ORDER BY a.attempt_id").fetchall()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(rows[0].keys() if rows else ["attempt_id"])
    writer.writerows([tuple(r) for r in rows])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=activity_dataset.csv"})


@bp.post("/data/retrain")
@parent_required
def retrain():
    try:
        result = ai_model.train_and_save(get_db(), MODEL_FOLDER, training_file())
    except ValueError as error:
        flash(str(error))
        return redirect(url_for("parent.data"))
    state = "is now in use" if result["is_active"] else "was saved but not used (it did not beat Elo)"
    flash(f"Model {result['model_id']} {state}: AUC {result['auc']:.3f} vs Elo {result['baseline_auc']:.3f}.")
    return redirect(url_for("parent.data"))
