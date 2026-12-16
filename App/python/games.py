"""Game content. Each activity row in the database is one item; its question is rebuilt from the item_id seed."""
import random
from functools import lru_cache
from pathlib import Path

# Every skill groups pictures that share one property; "find the same" means find the same group.
# Each picture is a real photo (data/Photos/<name>.jpg, see photos.csv for its license); the emoji is only used
# when a photo is missing. Pictures are chosen so that only ONE property can differ: objects of one clear color,
# and faces that show one clear feeling. Numbers are 1 to 6 copies of one photo, so the count is always exact.
PICTURES: dict[str, dict[str, dict[str, str]]] = {
    "colors": {"red": {"apple": "🍎", "strawberry": "🍓", "fire_truck": "🚒", "cherries": "🍒"},
               "yellow": {"lemon": "🍋", "sunflower": "🌻", "rubber_duck": "🐤", "banana": "🍌"},
               "green": {"broccoli": "🥦", "frog": "🐸", "clover": "🍀", "cucumber": "🥒"},
               "blue": {"blue_balloon": "🎈", "blue_cup": "☕", "blue_butterfly": "🦋", "blue_car": "🚙"},
               "orange": {"orange": "🍊", "carrot": "🥕", "fox": "🦊", "pumpkin": "🎃"},
               "purple": {"grapes": "🍇", "eggplant": "🍆", "purple_flower": "🔮"}},
    "shapes": {"circle": {"clock": "●", "plate": "○"}, "square": {"gift_box": "■", "cracker": "□"},
               "triangle": {"warning_sign": "▲", "pizza_slice": "△"}, "diamond": {"diamond_sign": "◆", "diamond_sign_2": "◇"},
               "star": {"starfish": "★", "star_cookie": "☆"}, "heart": {"heart_cookie": "♥", "heart_cookie_2": "♡"}},
    "animals": {"dog": {"dog_1": "🐶", "dog_2": "🐕"}, "cat": {"cat_1": "🐱", "cat_2": "🐈"},
                "fish": {"fish_1": "🐟", "fish_2": "🐠"}, "bird": {"bird_1": "🐦", "bird_2": "🐤"},
                "horse": {"horse_1": "🐴", "horse_2": "🐎"}, "cow": {"cow_1": "🐮", "cow_2": "🐄"}},
    "emotions": {"happy": {"happy_1": "😀", "happy_2": "😄", "happy_3": "😊"},
                 "sad": {"sad_1": "😢", "sad_2": "😞"}, "angry": {"angry_1": "😠", "angry_2": "😡"},
                 "surprised": {"surprised_1": "😮"}, "scared": {"scared_1": "😨", "scared_2": "😱"},
                 "sleepy": {"sleepy_1": "😴"}},
    "numbers": {str(n): {f"apples_{n}": f"{n}️⃣", f"balls_{n}": "●" * n} for n in range(1, 7)},
}
GROUPS: dict[str, dict[str, list[str]]] = {skill: {group: list(pics) for group, pics in groups.items()}
                                           for skill, groups in PICTURES.items()}
# Photos for the home tiles and the games menu (the emoji is shown while a photo is missing)
MENU_PICTURES = {"m_talk": "💬", "m_play": "🧩", "m_colors": "🎨", "m_shapes": "🔷", "m_animals": "🐶", "m_emotions": "😊",
                 "m_numbers": "🔢", "m_matching": "🧩", "m_memory": "🃏", "m_odd_one_out": "🔍", "m_listen": "👂"}
FALLBACK = {name: emoji for groups in PICTURES.values() for pics in groups.values() for name, emoji in pics.items()} | MENU_PICTURES
PHOTO_DIR = Path(__file__).resolve().parent.parent / "data" / "Photos"


# Talk board in photo mode: the photo for each picture card (by its symbol file name). Abstract words such as
# "I want", "yes" or "help", the people cards (a stranger is not "mom") and cards without a clear photo
# (break, sleep, quiet, music, TV, stop) keep their Tawasol symbol.
BOARD_PHOTOS = {"drink": "b_drink", "food": "b_food", "juice": "b_juice", "toilet": "b_toilet", "hug": "b_hug",
                "happy": "happy_1", "sad": "sad_1", "angry": "angry_1", "tired": "sleepy_1", "scared": "scared_1",
                "play": "b_play", "read": "b_read", "park": "b_park", "draw": "b_draw", "go": "b_go"}


def board_photo(symbol_file: str) -> str | None:
    """The photo file of a talk board card, or None when the card keeps its symbol."""
    return picture(BOARD_PHOTOS.get(symbol_file.rsplit(".", 1)[0], ""))["photo"]


@lru_cache(maxsize=None)
def picture(name: str) -> dict:
    """How to show one picture: its photo file (if there is one) and the emoji used without the photo."""
    photo = f"{name}.jpg" if (PHOTO_DIR / f"{name}.jpg").exists() else None
    return {"name": name, "photo": photo, "emoji": FALLBACK.get(name, name), "alt": name.rsplit("_", 1)[0].replace("_", " ")}


# Spoken name of every group (English, Arabic), used by the "Listen and find" game
GROUP_NAMES = {
    "red": ("red", "أحمر"), "yellow": ("yellow", "أصفر"), "green": ("green", "أخضر"), "blue": ("blue", "أزرق"),
    "orange": ("orange", "برتقالي"), "purple": ("purple", "بنفسجي"),
    "circle": ("circle", "دائرة"), "square": ("square", "مربع"), "triangle": ("triangle", "مثلث"),
    "diamond": ("diamond", "معيّن"), "star": ("star", "نجمة"), "heart": ("heart", "قلب"),
    "dog": ("dog", "كلب"), "cat": ("cat", "قطة"), "fish": ("fish", "سمكة"), "bird": ("bird", "عصفور"),
    "horse": ("horse", "حصان"), "cow": ("cow", "بقرة"),
    "happy": ("happy", "سعيد"), "sad": ("sad", "حزين"), "angry": ("angry", "غاضب"),
    "surprised": ("surprised", "متفاجئ"), "scared": ("scared", "خائف"), "sleepy": ("sleepy", "نعسان"),
    "1": ("one", "واحد"), "2": ("two", "اثنان"), "3": ("three", "ثلاثة"), "4": ("four", "أربعة"),
    "5": ("five", "خمسة"), "6": ("six", "ستة"),
}
CHOICE_GAMES = ("matching", "odd_one_out", "listen")   # one question with picture choices
ITEMS_PER_LEVEL = 4
LEVELS = 6                                  # level 6 = expert: all 6 choices and no hint
MEMORY_PAIRS = {1: 3, 2: 4, 3: 6, 4: 8}    # memory level 4: 8 pairs on a 4 x 4 board


def levels_of(activity_type: str) -> int:
    """How many levels a game has (memory boards have 3, the picture-choice games 5)."""
    return len(MEMORY_PAIRS) if activity_type == "memory" else LEVELS


def hints_allowed(activity_type: str, level: int) -> bool:
    """The top level of a picture game is the expert level: the child answers without a hint."""
    return level < levels_of(activity_type)


def options_for_level(level: int) -> int:
    return min(level + 1, 6)


def matching_question(item_id: str, skill: str, level: int) -> dict:
    """Target picture plus options; exactly one option is from the target's group."""
    rng = random.Random(item_id)
    groups = GROUPS[skill]
    target_group = rng.choice(sorted(groups))
    pool = groups[target_group]
    target = rng.choice(pool)
    same = [p for p in pool if p != target] or pool
    answer = rng.choice(same)
    others = [g for g in sorted(groups) if g != target_group]
    distractors = [rng.choice(groups[g]) for g in rng.sample(others, options_for_level(level) - 1)]
    options = distractors + [answer]
    rng.shuffle(options)
    return {"target": target, "options": options, "answer_index": options.index(answer),
            "group": target_group}


def odd_one_out_question(item_id: str, skill: str, level: int) -> dict:
    """Level + 2 pictures: all from one group except one. The learner taps the one that is different.

    Every picture of the main group appears at least twice, so the odd picture is the ONLY single one
    and the only one with a different color/shape/animal/feeling/number: there is just one right answer.
    """
    rng = random.Random(item_id)
    groups = GROUPS[skill]
    main_group, odd_group = rng.sample(sorted(groups), 2)
    count = level + 1                                    # pictures from the main group
    kinds = rng.sample(groups[main_group], max(1, min(len(groups[main_group]), count // 2)))
    options = [kinds[i % len(kinds)] for i in range(count)]
    odd = rng.choice(groups[odd_group])
    options.append(odd)
    rng.shuffle(options)
    return {"options": options, "answer_index": options.index(odd), "group": odd_group}


def listen_question(item_id: str, skill: str, level: int) -> dict:
    """The application says a word (e.g. "red", "cat", "three"); the learner taps the matching picture."""
    rng = random.Random(item_id)
    groups = GROUPS[skill]
    chosen = rng.sample(sorted(groups), options_for_level(level))
    target_group = chosen[0]
    options = [rng.choice(groups[g]) for g in chosen]
    answer = options[0]
    rng.shuffle(options)
    return {"options": options, "answer_index": options.index(answer), "group": target_group,
            "word_en": GROUP_NAMES[target_group][0], "word_ar": GROUP_NAMES[target_group][1]}


def question(activity_type: str, item_id: str, skill: str, level: int) -> dict:
    """The question of any picture-choice game."""
    makers = {"matching": matching_question, "odd_one_out": odd_one_out_question, "listen": listen_question}
    return makers[activity_type](item_id, skill, level)


def memory_cards(item_id: str, skill: str, level: int) -> list[str]:
    """Shuffled face values of a memory board with the level's number of pairs."""
    rng = random.Random(item_id)
    groups = GROUPS[skill]
    pairs = MEMORY_PAIRS[level]
    if pairs <= len(groups):                       # one picture from each of `pairs` different groups
        faces = [groups[g][0] for g in rng.sample(sorted(groups), pairs)]
    else:                                          # level 4: more pairs than groups, so pictures of one group can meet
        faces = rng.sample([p for g in sorted(groups) for p in groups[g]], pairs)
    cards = faces * 2
    rng.shuffle(cards)
    return cards


def memory_is_correct(mistakes: int, pairs: int) -> bool:
    """A memory round counts as correct when it was finished with no more mistakes than pairs."""
    return mistakes <= pairs


def catalog() -> list[tuple[str, str, str, int]]:
    """(activity_type, skill, item_id, level) for every item seeded into the activities table.

    The first version had 5 levels (memory 3); the newer top levels come after all of them, so every activity
    keeps the same number in an existing database and in a new one.
    """
    def items(first_levels, memory_levels):
        rows = []
        for skill in GROUPS:
            for game in CHOICE_GAMES:
                for level in first_levels:
                    rows += [(game, skill, f"{game}-{skill}-L{level}-{n:02d}", level) for n in range(1, ITEMS_PER_LEVEL + 1)]
            rows += [("memory", skill, f"memory-{skill}-L{level}", level) for level in memory_levels]
        return rows
    return items(range(1, 6), (1, 2, 3)) + items(range(6, LEVELS + 1), [n for n in MEMORY_PAIRS if n > 3])
