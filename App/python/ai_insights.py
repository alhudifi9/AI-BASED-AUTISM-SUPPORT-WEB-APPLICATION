"""AI insights for the parent: the child's data turned into plain-language findings and next steps (offline).

Every finding says how much data it is based on; with too little data it says so instead of guessing.
"""
from datetime import datetime, timedelta

import ai_board
from texts import SKILL_TITLES

MIN_ANSWERS = 8          # fewer answers than this in a group = not enough to say anything about it
TREND_POINTS = 15        # a rating change smaller than this is "steady"
TIME_BANDS = (("morning", 5, 12), ("afternoon", 12, 17), ("evening", 17, 29))
GAME_NAMES = {"matching": "Matching", "memory": "Memory", "odd_one_out": "Odd one out", "listen": "Listen and find"}


def skill_name(skill):
    return SKILL_TITLES.get(skill, (skill,))[0]


def time_band(hour):
    hour = hour if hour >= 5 else hour + 24
    return next(name for name, start, end in TIME_BANDS if start <= hour < end)


def decisions_summary(db, learner_id, model):
    """What the AI decided so far (used on the dashboard: 'What the AI is doing')."""
    decisions = dict(db.execute("SELECT reason, COUNT(*) FROM recommendations WHERE learner_id = ? GROUP BY reason",
                                (learner_id,)).fetchall())
    levels = db.execute(
        "SELECT t.skill, t.activity_type, t.difficulty_level FROM attempts a JOIN activities t ON "
        "t.activity_id = a.activity_id WHERE a.attempt_id IN (SELECT MAX(a2.attempt_id) FROM attempts a2 JOIN "
        "activities t2 ON t2.activity_id = a2.activity_id WHERE a2.learner_id = ? GROUP BY t2.skill) ORDER BY t.skill",
        (learner_id,)).fetchall()
    method = (f"trained model v{model['model_id']}, learned from {model['rows_used']:,} answers (AUC "
              f"{model['auc']:.3f} against {model['baseline_auc']:.3f} for Elo)") if model else "Elo rating (no trained model yet)"
    return {"level_ups": decisions.get("level_up", 0), "easier": decisions.get("easier", 0),
            "same": decisions.get("same", 0), "levels": levels, "method": method}


def skill_trends(db, learner_id, since):
    """Rating change per skill inside the period (first rating in the period -> rating now)."""
    trends = []
    for row in db.execute("SELECT skill, elo_rating, attempt_count FROM skill_ratings WHERE learner_id = ? AND attempt_count > 0",
                          (learner_id,)).fetchall():
        first = db.execute("SELECT a.learner_rating, COUNT(*) OVER () FROM attempts a JOIN activities t ON t.activity_id = a.activity_id "
                           "WHERE a.learner_id = ? AND t.skill = ? AND a.timestamp >= ? ORDER BY a.attempt_id LIMIT 1",
                           (learner_id, row["skill"], since)).fetchone()
        if first:
            trends.append({"skill": row["skill"], "change": round(row["elo_rating"] - first[0]), "answers": first[1],
                           "rating": round(row["elo_rating"])})
    return sorted(trends, key=lambda t: -t["change"])


def best_time(db, learner_id, since):
    """Accuracy per time of day; a band only counts with at least MIN_ANSWERS answers."""
    rows = db.execute("SELECT timestamp, correct FROM attempts WHERE learner_id = ? AND timestamp >= ?", (learner_id, since)).fetchall()
    bands = {name: [] for name, _s, _e in TIME_BANDS}
    for stamp, correct in rows:
        bands[time_band(datetime.fromisoformat(stamp).hour)].append(correct)
    table = [{"band": name, "answers": len(v), "accuracy": sum(v) / len(v) if v else None} for name, v in bands.items()]
    usable = [b for b in table if b["answers"] >= MIN_ANSWERS]
    return {"table": table, "best": max(usable, key=lambda b: b["accuracy"]) if len(usable) >= 2 else None}


def focus(db, learner_id, since):
    breaks = db.execute("SELECT reason, COUNT(*) FROM break_events WHERE learner_id = ? AND created_at >= ? GROUP BY reason",
                        (learner_id, since)).fetchall()
    days = db.execute("SELECT COUNT(DISTINCT date(timestamp)), COUNT(*), AVG(response_time_ms), AVG(correct) FROM attempts "
                      "WHERE learner_id = ? AND timestamp >= ?", (learner_id, since)).fetchone()
    return {"breaks": dict(breaks), "days": days[0], "answers": days[1], "avg_seconds": round((days[2] or 0) / 1000, 1),
            "accuracy": days[3] or 0}


def next_steps(trends, timing, summary):
    """Three concrete suggestions built from the findings (rules, so every suggestion can be explained)."""
    steps = []
    when = f" in the {timing['best']['band']}" if timing["best"] else ""
    weakest = min(trends, key=lambda t: t["rating"]) if trends else None
    if weakest:
        level = next((l for l in summary["levels"] if l["skill"] == weakest["skill"]), None)
        where = f": {GAME_NAMES[level['activity_type']]}, level {level['difficulty_level']}" if level else ""
        steps.append(f"Practice {skill_name(weakest['skill'])}{where}{when}, for about 10 minutes.")
    rising = [t for t in trends if t["change"] >= TREND_POINTS]
    if rising:
        steps.append(f"Praise the progress in {skill_name(rising[0]['skill'])} – the child is ready for harder questions there.")
    if summary["easier"] > summary["level_ups"]:
        steps.append("The AI made the games easier more often than harder: keep sessions short and calm.")
    else:
        steps.append("Keep play sessions under 20 minutes; the AI suggests a break when answers get slower.")
    return steps[:3]


def headline(week, name="Your child"):
    """One plain sentence for the parent: how is the child doing this week? (mood = good | steady | quiet)"""
    usage, trends = week["usage"], week["trends"]
    if usage["answers"] == 0:
        return {"mood": "quiet", "title": f"{name} has not played this week yet",
                "text": "A few minutes of play on most days is enough. The app will choose the right level."}
    rising = sum(1 for t in trends if t["change"] >= TREND_POINTS)
    falling = sum(1 for t in trends if t["change"] <= -TREND_POINTS)
    if rising > falling:
        return {"mood": "good", "title": f"{name} is doing well this week",
                "text": f"Getting better at {rising} of {len(trends)} skills, playing on {usage['days']} day(s)."}
    return {"mood": "steady", "title": f"{name} is learning at a steady pace",
            "text": "Some skills need a little more practice. The app keeps the games not too easy and not too hard."}


def report(db, learner_id, days=7, model=None):
    """Everything the parent report shows, for the last `days` days."""
    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    summary = decisions_summary(db, learner_id, model)
    trends, timing = skill_trends(db, learner_id, since), best_time(db, learner_id, since)
    usage = focus(db, learner_id, since)
    findings = []
    for t in trends:
        if t["answers"] < MIN_ANSWERS:
            continue
        word = "improved" if t["change"] >= TREND_POINTS else "dropped" if t["change"] <= -TREND_POINTS else "stayed steady"
        findings.append({"icon": "📈" if t["change"] >= TREND_POINTS else "📉" if t["change"] <= -TREND_POINTS else "➖",
                         "text": f"{skill_name(t['skill'])} {word} ({t['change']:+d} points)", "basis": f"{t['answers']} answers"})
    if timing["best"]:
        best = timing["best"]
        findings.append({"icon": "⏰", "text": f"Best time to learn: {best['band']} ({best['accuracy']:.0%} correct)",
                         "basis": f"{best['answers']} answers"})
    if usage["breaks"]:
        findings.append({"icon": "🌿", "text": f"The AI suggested {sum(usage['breaks'].values())} break(s)",
                         "basis": ", ".join(f"{n}× {r.replace('_', ' ')}" for r, n in usage["breaks"].items())})
    patterns = ai_board.board_patterns(db, learner_id)
    if patterns["pairs"]:
        a, b, n = patterns["pairs"][0]
        findings.append({"icon": "💬", "text": f"Most common message: “{a} {b}”", "basis": f"{n} times"})
    return {"days": days, "summary": summary, "trends": trends, "timing": timing, "usage": usage, "findings": findings,
            "patterns": patterns, "steps": next_steps(trends, timing, summary), "enough": usage["answers"] >= MIN_ANSWERS}
