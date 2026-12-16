"""AI layer 1: Elo skill scoring and the break suggestion rule (report Sections 5.3.1 and 5.3.3)."""
from statistics import median

# ===== ELO SETTINGS =====
START_RATING = 1200
HINT_SCORE = 0.8          # a correct answer that needed a hint (or was very slow) counts as 0.8
SLOW_FACTOR = 2.0         # "very slow" = slower than twice the learner's usual (median) time

# ===== BREAK RULE SETTINGS (Table 41) =====
WINDOW = 5                # look at the last 5 answers
MIN_CORRECT = 3           # fewer than 3 correct out of 5 = accuracy is falling
SLOW_RATIO = 1.5          # average time above 1.5 x the usual time = answers are slower
LONG_SESSION_MIN = 20     # more than 20 minutes without a break


def expected(learner_rating, item_rating):
    """Chance that the learner answers correctly: E = 1 / (1 + 10^((D - R) / 400))."""
    return 1 / (1 + 10 ** ((item_rating - learner_rating) / 400))


def k_factor(answers_so_far):
    """How much one answer moves the rating: 32 at first, then 24, then 16 (Table 39)."""
    if answers_so_far <= 20:
        return 32
    if answers_so_far <= 50:
        return 24
    return 16


def answer_score(correct, hints_used, response_ms, usual_ms):
    """S = 1 (correct), 0.8 (correct with a hint or very slow) or 0 (wrong)."""
    if not correct:
        return 0.0
    very_slow = usual_ms and response_ms > SLOW_FACTOR * usual_ms
    return HINT_SCORE if hints_used > 0 or very_slow else 1.0


def update_ratings(learner_rating, item_rating, score, learner_answers, item_answers):
    """New ratings after one answer: R + K(S - E) for the learner and D - K(S - E) for the item."""
    surprise = score - expected(learner_rating, item_rating)
    new_learner = learner_rating + k_factor(learner_answers) * surprise
    new_item = item_rating - k_factor(item_answers) * surprise
    return new_learner, new_item


def needs_break(recent_answers, all_times_ms, session_minute):
    """Return 'long_session', 'tired' or '' (no break).

    recent_answers: list of (correct, response_ms) for this session, newest last.
    """
    if session_minute > LONG_SESSION_MIN:
        return "long_session"
    last = recent_answers[-WINDOW:]
    if len(last) < WINDOW or not all_times_ms:
        return ""
    correct = sum(c for c, _ in last)
    average_time = sum(t for _, t in last) / WINDOW
    if correct < MIN_CORRECT and average_time > SLOW_RATIO * median(all_times_ms):
        return "tired"
    return ""


def stars_for_rating(rating):
    """1 to 5 stars for the parent and teacher dashboard (the learner never sees the number)."""
    for stars, limit in ((1, 1100), (2, 1200), (3, 1300), (4, 1400)):
        if rating < limit:
            return stars
    return 5
