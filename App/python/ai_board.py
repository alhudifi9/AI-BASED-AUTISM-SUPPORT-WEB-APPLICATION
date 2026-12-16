"""AI on the communication board: guesses the picture the child will need next.

A personal Markov (bigram) model learned only from this child's own taps:
  score = 0.60 x P(next card | the card just tapped)     (the child's own "sentences", e.g. I want -> drink)
        + 0.25 x P(card | time of day)                    (e.g. "food" around lunch time)
        + 0.15 x P(card) overall                          (the child's most used cards)
        + a small starter bonus for sensible next words, which fades away as the child's own history grows.
Taps less than 60 seconds apart belong to one sentence. Hidden cards are never suggested.
"""
from collections import Counter
from datetime import datetime

from texts import t

SENTENCE_GAP_SEC = 60
W_NEXT, W_TIME, W_OVERALL, W_STARTER = 0.60, 0.25, 0.15, 0.30
BANDS = (("morning", 5, 11), ("midday", 11, 15), ("afternoon", 15, 19), ("evening", 19, 29))   # 29 = 5 o'clock next day
# Sensible next words before the child has history (picture file names, so they work in both languages)
STARTERS = {
    None: ["i_want.png", "help.png", "yes.png", "no.png"],
    "i_want.png": ["drink.png", "food.png", "play.png", "break.png"],
    "help.png": ["toilet.png", "drink.png", "mom.png", "stop.png"],
    "mom.png": ["hug.png", "help.png", "i_want.png", "go.png"],
    "dad.png": ["hug.png", "play.png", "park.png", "go.png"],
    "play.png": ["park.png", "music.png", "friend.png", "draw.png"],
    "tired.png": ["sleep.png", "break.png", "quiet.png", "hug.png"],
    "sad.png": ["hug.png", "mom.png", "help.png", "quiet.png"],
    "go.png": ["park.png", "toilet.png", "play.png", "stop.png"],
}


def band_of(hour: int) -> str:
    """Time of day of an hour (0-23)."""
    hour = hour if hour >= 5 else hour + 24
    return next(name for name, start, end in BANDS if start <= hour < end)


def load_taps(db, learner_id) -> list[tuple[int, datetime]]:
    rows = db.execute("SELECT card_id, created_at FROM communication_log WHERE learner_id = ? ORDER BY created_at, log_id",
                      (learner_id,)).fetchall()
    return [(card_id, datetime.fromisoformat(created)) for card_id, created in rows]


def sentences(taps: list[tuple[int, datetime]]) -> list[list[int]]:
    """Split the taps into sentences: a pause of more than 60 seconds starts a new one."""
    result, last_time = [], None
    for card_id, moment in taps:
        if last_time is None or abs((moment - last_time).total_seconds()) > SENTENCE_GAP_SEC:
            result.append([])
        result[-1].append(card_id)
        last_time = moment
    return result


def suggest_next(db, learner_id, last_card_id=None, now=None, k=4) -> list[dict]:
    """The k most likely next cards. Each: {card_id, score, why, count}, why = next | first | time | often | starter."""
    cards = {r[0]: r[1] for r in db.execute("SELECT card_id, image FROM board_cards WHERE learner_id = ? AND is_visible = 1",
                                            (learner_id,))}
    taps = load_taps(db, learner_id)
    follows = Counter()                      # how often each card came right after last_card_id (or began a sentence)
    for sentence in sentences(taps):
        if last_card_id is None:
            follows[sentence[0]] += 1
        follows.update(b for a, b in zip(sentence, sentence[1:]) if a == last_card_id)
    band = band_of((now or datetime.now()).hour)
    in_band = Counter(card for card, moment in taps if band_of(moment.hour) == band)
    overall = Counter(card for card, _ in taps)
    starters = STARTERS.get(cards.get(last_card_id), STARTERS[None] if last_card_id is None else [])
    fade = 1 / (1 + sum(follows.values()))   # the starter bonus counts less once the child has own history

    scored = []
    for card_id, image in cards.items():
        if card_id == last_card_id:
            continue
        p_next = follows[card_id] / max(sum(follows.values()), 1)
        p_time = in_band[card_id] / max(sum(in_band.values()), 1)
        p_all = overall[card_id] / max(len(taps), 1)
        bonus = W_STARTER * fade * (1 - 0.15 * starters.index(image)) if image in starters else 0.0
        score = W_NEXT * p_next + W_TIME * p_time + W_OVERALL * p_all + bonus
        if score <= 0:
            continue
        why = (("next" if last_card_id else "first") if p_next >= max(p_time, p_all) and follows[card_id] else
               "time" if in_band[card_id] >= 2 and p_time >= p_all else "often" if overall[card_id] else "starter")
        scored.append({"card_id": card_id, "score": round(score, 4), "why": why, "count": follows[card_id]})
    scored.sort(key=lambda s: (-s["score"], s["card_id"]))
    return scored[:k]


def explained_suggestions(db, learner_id, last_card_id, lang) -> list[dict]:
    """The suggestions with a short reason in the child's language, e.g. 'often after “I want”'."""
    last = db.execute("SELECT label_en, label_ar FROM board_cards WHERE card_id = ?", (last_card_id,)).fetchone()
    word = (last[1] if lang == "ar" else last[0]) if last else ""
    return [{"card_id": s["card_id"], "why": t(f"sug_{s['why']}", lang, w=word)}
            for s in suggest_next(db, learner_id, last_card_id)]


def board_patterns(db, learner_id, top=5) -> dict:
    """For the parent: the child's most common two-picture sentences and which needs come at which time of day."""
    labels = dict(db.execute("SELECT card_id, label_en FROM board_cards WHERE learner_id = ?", (learner_id,)).fetchall())
    taps = load_taps(db, learner_id)
    pairs = Counter((a, b) for s in sentences(taps) for a, b in zip(s, s[1:]) if a != b)
    most_used = [card for card, _ in Counter(card for card, _ in taps).most_common(top)]
    by_band = {card: Counter(band_of(moment.hour) for c, moment in taps if c == card) for card in most_used}
    rows = [(labels.get(card, "?"), [by_band[card][name] for name, _s, _e in BANDS]) for card in most_used]
    return {"pairs": [(labels.get(a, "?"), labels.get(b, "?"), n) for (a, b), n in pairs.most_common(top)],
            "bands": [name for name, _start, _end in BANDS], "by_band": rows,
            "band_top": max([max(values) for _label, values in rows] + [1]),
            "sentences": len(sentences(taps)), "taps": len(taps)}
