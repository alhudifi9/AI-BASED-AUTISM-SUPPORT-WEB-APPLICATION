"""Arabic and English interface text. The page direction follows the language (Arabic is right to left)."""
from flask import request, session

TEXT = {
    "hello": ("Hello!", "مرحباً!"),          # no name: anyone can use the application
    "talk": ("Talk", "تحدَّث"), "talk_sub": ("Picture cards", "بطاقات الصور"),
    "play": ("Play", "العب"), "play_sub": ("Learning games", "ألعاب تعليمية"),
    "picked": ("✨ Picked for you", "✨ اخترناه لك"),
    "picked_sub": ("A good next step, not too easy and not too hard", "خطوة مناسبة، ليست سهلة جداً ولا صعبة جداً"),
    "start": ("▶ Start", "▶ ابدأ"), "stars_today": ("{n} stars today. Well done!", "{n} نجوم اليوم. أحسنت!"),
    "parent_link": ("🔒 Parent", "🔒 وليّ الأمر"),
    "continue": ("▶ Continue", "▶ تابِع"), "continue_where": ("Continue where you stopped", "تابِع من حيث توقفت"),
    "nav_home": ("Home", "الرئيسية"), "nav_talk": ("Talk", "تحدَّث"), "nav_games": ("Games", "الألعاب"),
    "next_level": ("Next level", "المستوى التالي"), "top_level": ("Top level!", "أعلى مستوى!"),
    "speak": ("🔊 Speak", "🔊 انطق"), "clear": ("✖ Clear", "✖ امسح"),
    "find_same": ("Find the same {skill}", "ابحث عن نفس {skill}"),
    "memory_title": ("Find the pairs: {skill}", "ابحث عن الأزواج: {skill}"),
    "hint": ("💡 Hint", "💡 تلميح"), "next": ("Next ▶", "التالي ▶"), "hint_note": ("One wrong choice is faded", "تم إخفاء اختيار خاطئ"),
    "great": ("⭐ Great job!", "⭐ أحسنت!"), "try_again": ("Look, this is the right one.", "انظر، هذه هي الإجابة الصحيحة."),
    "break_title": ("Time for a little break?", "هل نأخذ استراحة قصيرة؟"),
    "break_text": ("You worked hard. Breathe slowly with the circle.", "لقد عملت بجد. تنفس ببطء مع الدائرة."),
    "break_rest": ("🌿 Take a short break", "🌿 استراحة قصيرة"),
    "break_easy": ("🧩 Play something easier", "🧩 لعبة أسهل"),
    "break_keep": ("▶ Keep playing", "▶ تابع اللعب"),
    "choose_game": ("Choose a game", "اختر لعبة"), "matching": ("Matching", "المطابقة"),
    "memory": ("Memory", "الذاكرة"), "level": ("Level {n}", "المستوى {n}"),
    "odd_one_out": ("Odd one out", "المختلف"), "listen": ("Listen and find", "استمع وابحث"),
    "find_different": ("Find the one that is different", "ابحث عن الصورة المختلفة"),
    "listen_title": ("Listen and tap the picture", "استمع واضغط على الصورة"),
    "say_again": ("🔊 Listen again", "🔊 استمع مرة أخرى"),
    "ai_home": ("🧠 AI: {p}% chance of success at this level", "🧠 الذكاء الاصطناعي: فرصة النجاح {p}% في هذا المستوى"),
    "ai_level_up": ("🧠 AI: Level up! Next: level {n} ({p}% chance)", "🧠 الذكاء الاصطناعي: مستوى أعلى! التالي: المستوى {n} (فرصة {p}%)"),
    "ai_same": ("🧠 AI: Stay on level {n} ({p}% chance)", "🧠 الذكاء الاصطناعي: نبقى في المستوى {n} (فرصة {p}%)"),
    "ai_easier": ("🧠 AI: Let's try an easier one: level {n}", "🧠 الذكاء الاصطناعي: لنجرّب أسهل: المستوى {n}"),
    "home": ("Home", "الرئيسية"), "done_round": ("All pairs found!", "وجدت كل الأزواج!"),
    # difficulty names, from the first level to the top level of a game
    "lv_1": ("Very easy", "سهل جداً"), "lv_2": ("Easy", "سهل"), "lv_3": ("Medium", "متوسط"), "lv_4": ("Harder", "أصعب"),
    "lv_5": ("Hard", "صعب"), "lv_6": ("Expert", "خبير"), "level_of": ("Level {n} of {top}", "المستوى {n} من {top}"),
    "no_hint": ("Expert level: no hints", "مستوى الخبير: بدون تلميح"),
    "home_sub": ("What would you like to do?", "ماذا تحب أن تفعل؟"),
    # the talk board's AI: why a picture is suggested
    "ai_suggests": ("AI suggests", "يقترح الذكاء الاصطناعي"),
    "sug_next": ("often after “{w}”", "غالباً بعد «{w}»"), "sug_first": ("you often start with it", "تبدأ بها غالباً"),
    "sug_time": ("often at this time", "غالباً في هذا الوقت"), "sug_often": ("you use it a lot", "تستخدمها كثيراً"),
    "sug_starter": ("a good next word", "كلمة مناسبة تالية"),
}
SKILL_NAMES = {"colors": ("color", "اللون"), "shapes": ("shape", "الشكل"), "animals": ("animal", "الحيوان"),
               "emotions": ("feeling", "الشعور"), "numbers": ("number", "العدد")}
SKILL_TITLES = {"colors": ("Colors", "الألوان"), "shapes": ("Shapes", "الأشكال"),
                "animals": ("Animals", "الحيوانات"), "emotions": ("Feelings", "المشاعر"),
                "numbers": ("Numbers", "الأعداد")}
CATEGORY_NAMES = {"core": ("Core words", "كلمات أساسية"), "needs": ("I need", "أحتاج"), "feelings": ("Feelings", "مشاعري"),
                  "people": ("People", "الأشخاص"), "activities": ("Activities", "الأنشطة")}


def current_lang() -> str:
    """Language from ?lang=ar|en (remembered in the session), defaulting to English."""
    chosen = request.args.get("lang")
    if chosen in ("ar", "en"):
        session["lang"] = chosen
    return session.get("lang", "en")


def t(key: str, lang: str, **values) -> str:
    en, ar = TEXT[key]
    return (ar if lang == "ar" else en).format(**values)


def pick(pair: tuple[str, str], lang: str) -> str:
    return pair[1] if lang == "ar" else pair[0]


def arabic_digits(text: str) -> str:
    return text.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
