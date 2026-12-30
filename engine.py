"""Bronze Ielts exam engine: picks the questions and gives the scores.

No AI service is asked. The marks come from rules you can read here and from judge.py, which learned from
essays with known bands. The same text always gets the same band.
"""
import json
import random
import re
from difflib import SequenceMatcher
from pathlib import Path

DATA = Path(__file__).parent / "data"
SECTIONS = ("listening", "reading", "speaking", "writing")
MAX_WRITING_WORDS = 50


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


LISTENING = {q["id"]: q for q in load("listening.json")}
READING = {p["id"]: p for p in load("reading.json")}
TOPICS = {t["id"]: t for t in load("writing.json")}
CARDS = {c["id"]: c for c in load("speaking.json")}
# Correct English words, the most common first: {"the": 0, "of": 1, ...}
RANK = {w: i for i, w in enumerate((DATA / "words.txt").read_text(encoding="utf-8").split())}


def band(score):
    """0 marks = band 2.0 and 10 marks = band 6.0, rounded down to a half band."""
    return int((2 + 4 * max(0, min(10, score)) / 10) * 2 + 1e-6) / 2


def overall(bands):
    """The average of the four bands, rounded to the nearest half band."""
    return int(sum(bands) / len(bands) * 2 + 0.5) / 2


# ---------------------------------------------------------------- new task


def pick(pool, seen):
    """A random item, avoiding what this candidate has already had."""
    return random.choice([x for x in pool if x not in seen] or list(pool))


def new_task(section, seen=()):
    """Returns the ids of the items for a new test."""
    seen = set(seen)
    if section == "listening":      # one random audio from each level, 1 to 10
        return [pick([i for i, q in LISTENING.items() if q["level"] == level], seen)
                for level in range(1, 11)]
    if section == "reading":
        return [pick(READING, seen)]
    if section == "writing":
        return [pick(TOPICS, seen)]
    return [pick(CARDS, seen)]


def public(section, ids):
    """What the candidate may see. Never includes the answers."""
    if section == "listening":
        return [{"question": LISTENING[i]["question"], "audio": i + ".mp3"} for i in ids]
    if section == "reading":
        p = READING[ids[0]]
        return {"title": p["title"], "url": p["url"], "text": p["text"],
                "questions": [{k: q[k] for k in ("type", "question", "options") if k in q}
                              for q in p["questions"]]}
    if section == "writing":
        return {"topic": TOPICS[ids[0]]["topic"], "minutes": 10, "max_words": MAX_WRITING_WORDS}
    card = CARDS[ids[0]]
    return {"topic": card["topic"], "questions": [q["question"] for q in card["questions"]]}


def score(section, ids, answers):
    """Returns {"score": 0 to 10, "band": 2.0 to 6.0, "review": ...}"""
    if section in ("listening", "reading"):
        items = [LISTENING[i] for i in ids] if section == "listening" else READING[ids[0]]["questions"]
        answers = [str(a or "")[:200] for a in answers][:10] if isinstance(answers, list) else []
        answers += [""] * (10 - len(answers))
        review = []
        for q, given in zip(items, answers):
            choice = q.get("type") in ("mcq", "tfng")
            mark = float(given == q["answers"][0]) if choice else mark_words(given, q["answers"])
            review.append({"question": q["question"], "given": given, "answer": q["answers"][0],
                           "mark": mark, "source": q.get("script") or q["source"]})
        total = sum(r["mark"] for r in review)
    elif section == "writing":
        total, review = score_writing(str(answers or "")[:3000], TOPICS[ids[0]])
    else:
        total, review = score_speaking(CARDS[ids[0]], answers)
    if section in ("writing", "speaking"):
        return careful(total, review, section)
    total = round(total, 1)
    return {"score": total, "band": band(total), "review": review}


# The judge reads a short text a little too kindly, so its band goes down here. 6.0 stays possible for strong English.
SHORT_TALK = ((1, 0.7), (3.6, 3.4), (4.3, 3.9), (5.3, 4.8), (5.7, 5.5), (6.0, 6), (9, 6))
SHORT_LEVEL = ((1, 0.7), (5.5, 5.2), (6.1, 6), (9, 6))


def careful(total, review, section):
    """Holds down the band of Writing and Speaking when the English is weak. A little too low is better than too high."""
    import judge
    import marking
    text = review["text"]
    if not total and not any(review["parts"].values()) and len(text.split()) < 10:
        return {"score": 0, "band": 0.0, "review": review}                 # nothing to mark
    level = 2 + 4 * total / 10
    if section == "writing":
        limit = marking.scale(judge.band(text, marking.language(text), "short") or 1, SHORT_LEVEL)
        level = min(level + 0.5, limit)
    else:
        spoken = re.sub(r"[^a-z0-9' ]+", " ", text.lower())
        limit = marking.scale(judge.band(spoken, marking.language(text, speech=True), "speech") or 1, SHORT_TALK)
        level = min(level, limit)
    if total <= 2:
        level = min(level, 2 + 4 * total / 10)                             # another topic, or the same words again and again
    level = max(2, min(6, level))
    score = round((level - 2) * 2.5, 1)
    move = score - sum(review["parts"].values()) / 4
    review["parts"] = {k: round(max(0, min(10, v + move)), 1) for k, v in review["parts"].items()}
    return {"score": score, "band": band(score), "review": review}

# ---------------------------------------------------------------- short answers

NUMBERS = {w: str(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty".split())}


def answer_words(text):
    text = re.sub(r"(?<=\d)[, .:]+(?=\d)", "", text.lower().replace("’", "'").replace("-", " "))
    words = re.findall(r"[^\W_]+(?:'[^\W_]+)?", text)
    if len(words) > 1:
        words = [w for w in words if w not in ("a", "an", "the")] or words
    return [NUMBERS.get(w, w) for w in words]


def mark_words(given, accepted):
    """Full mark for the exact answer, part marks for some right words.

    3-word answer: 0.3 for each right word.  2-word answer: 0.4 for each right word.
    1-word answer: right or wrong.  More than 3 words: no mark.
    """
    words = answer_words(given)
    if not words or len(given.split()) > 3 + bool(re.match(r"(a|an|the) ", given.strip().lower())):
        return 0.0
    best = 0.0
    for answer in accepted:
        right = answer_words(answer)
        if words == right:
            return 1.0
        left = list(right)
        hits = 0
        for w in words:
            if w in left:
                left.remove(w)
                hits += 1
        if len(right) > 1 and answer == accepted[0]:
            best = max(best, min(0.9, round(hits * (0.4 if len(right) == 2 else 0.3), 1)))
    return best

# ---------------------------------------------------------------- writing

LINKERS = """however|therefore|moreover|furthermore|in addition|for example|for instance|because|
although|though|while|whereas|firstly|first|secondly|second|finally|also|besides|as a result|so|but|
on the other hand|in conclusion|in my opinion|then|such as|despite|unless|since|if|when|which|that is why|
overall|instead|after that|before""".replace("\n", "").split("|")
COMPLEX = set("because although though while whereas if when which who that unless since despite".split())
SMALL = set("""a an the and or but so of in on at to for from by with as is are was were be been being am i you he she
it we they me him her us them my your his its our their this that these those not no do does did have has had can could
will would should may might must there here if when which who what how why because than then very more most also just
all some any many much about into out up down over""".split())
THIRD = set("goes has does likes wants needs makes gets says thinks works lives plays knows gives takes helps feels "
            "uses comes learns studies spends eats buys sees".split())
BASE_VERBS = set("go have do like want need make get say think work live play know give take help feel use come learn "
                 "study spend eat buy see".split())
PAST = set("went had did liked wanted needed made got said thought worked lived played knew gave took helped felt "
           "used came learned studied spent ate bought saw".split())
GRAMMAR = [   # (pattern, message). Matched in lower case.
    (r"\b(\w+) \1\b(?<!had had)(?<!that that)", "The word “{0}” is repeated."),
    (r"\b(can|could|will|would|should|must|may|might) (\w+ing|to|goes|has|does|is|are|was|were)\b(?<!during)(?<!bring)(?<!sing)(?<!ring)(?<!swing)(?<!cling)(?<!spring)(?<!string)",
     "After “{1}”, use the base verb: “{0}”."),
    (r"\b(more|most) (better|best|easier|bigger|cheaper|faster|happier|healthier|worse|stronger|easiest|biggest)\b",
     "Do not use “{1}” with “{2}”."),
    (r"\b(am|is|are) (agree|disagree|depend|believe|think|want)\b", "“{0}”: use only the verb “{2}”."),
    (r"\b(informations|advices|homeworks|equipments|knowledges|furnitures|researches|childrens|peoples|mens|womens)\b",
     "“{1}” does not take an s here."),
    (r"\bmuch (people|things|books|students|friends|cars|children|problems|places|times)\b", "Use “many {1}”, not “much {1}”."),
    (r"\b(discuss about|according me|in nowadays|depends of|depend of|married with|good in|despite of|explain me|return back)\b",
     "“{0}” is not correct English."),
    (r"\ba (hour|honest|[aeio]\w+)\b(?<!one)(?<!once)(?<!european)", "Use “an”, not “a”: “{0}”."),
    (r"\ban (university|useful|uniform|user|unique|union|european|one|[bcdfgjklmnpqrstvwxyz]\w+)\b", "Use “a”, not “an”: “{0}”."),
    (r"\b(everyone|everybody|someone|nobody|everything) (are|were|have|do)\b", "“{1}” takes a singular verb."),
    (r"\bthere is (many|a lot of (?:people|things|cars|students)|two|three|several)\b", "Use “there are {1}”."),
]


def known(word):
    """Is it a real English word? Accepts British spellings too."""
    w = re.sub(r"'(s|re|ve|ll|d|m)?$", "", word)
    if w in RANK or not w or not w.isalpha():
        return True
    us = [w.replace("our", "or"), re.sub(r"is(e|ed|es|ing|ation|ations)$", r"iz\1", w), re.sub(r"yse", "yze", w),
          re.sub(r"ll(ed|ing|er|ers)$", r"l\1", w), re.sub(r"tre(s?)$", r"ter\1", w), re.sub(r"ogue", "og", w),
          re.sub(r"mme(s?)$", r"m\1", w), re.sub(r"ence(s?)$", r"ense\1", w)]
    return any(x in RANK for x in us)


def grammar_problems(text, sentences, speech=False):
    """Speech has no capital letters or full stops, so those rules are skipped for it."""
    found = []
    low = re.sub(r"\s+", " ", text.lower())
    for pattern, message in GRAMMAR:
        for m in re.finditer(pattern, low):
            found.append(message.format(m[0], *m.groups()))
    # he go / they goes / did went
    for sentence in sentences:
        w = re.findall(r"[a-z']+", sentence.lower())
        for i in range(len(w) - 1):
            before = w[i - 1] if i else ""
            pair = f"{w[i]} {w[i + 1]}"
            if w[i] in ("he", "she", "it") and w[i + 1] in BASE_VERBS | {"are", "were", "don't"} \
                    and not before.endswith(("do", "does", "did", "can", "could", "will", "would", "should", "may",
                                             "might", "must", "make", "makes", "made", "let", "help", "helps", "if", "and")):
                found.append(f"“{pair}”: the verb does not match “{w[i]}”.")
            if w[i] in ("i", "you", "we", "they", "people", "children", "students") and before not in ("of", "and") \
                    and w[i + 1] in THIRD | {"is", "doesn't"} | ({"was"} if w[i] != "i" else {"are"}):
                found.append(f"“{pair}”: the verb does not match “{w[i]}”.")
            if w[i] in ("did", "didn't") and w[i + 1] in PAST:
                found.append(f"“{pair}”: after “{w[i]}”, use the base verb.")
        if len(w) > 32 and not speech:
            found.append("One sentence is very long. Split it into two.")
    if speech:
        return list(dict.fromkeys(found))
    small = sum(s[0].isalpha() and not s[0].isupper() for s in sentences)
    if small:
        found.append("Start every sentence with a capital letter.")
    if re.search(r"(?<![\w'.])i(?![\w.])", text):
        found.append("Write “I” with a capital letter.")
    if text and text.rstrip("\"')")[-1:] not in tuple(".!?"):
        found.append("End your last sentence with a full stop.")
    return list(dict.fromkeys(found))


def score_writing(text, topic):
    pieces = text.split()[:MAX_WRITING_WORDS]
    text = " ".join(pieces)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if re.search(r"[A-Za-z]", s)]
    words = re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower().replace("’", "'"))
    names = {w.lower() for s in sentences for w in re.findall(r"(?<=\s)[A-Z][a-z]+", s)}
    prompt = set(re.findall(r"[a-z]+", topic["topic"].lower()))
    empty = {"Lexical resource": 0, "Grammar": 0, "Topic and content": 0, "Cohesion and coherence": 0}
    if len(words) < 5:
        return 0, {"text": text, "parts": empty, "notes": ["Write at least 5 words."]}

    length = min(1, len(words) / 40)            # 40 to 50 words gets the full mark
    content = [w for w in words if w not in SMALL]
    wrong = sorted({w for w in content if w not in names and not known(w)})
    variety = len(set(content)) / max(1, len(content))
    better = {w for w in content if RANK.get(w, 0) > 1200}

    # 1. Lexical resource: different words, less common words, correct spelling
    lexical = 10 * length * (0.45 * min(1, variety / 0.85) + 0.35 * min(1, len(better) / 6) + 0.2) - 1.2 * len(wrong)

    # 2. Grammar: starts full and loses marks for each problem
    problems = grammar_problems(text, sentences)
    grammar = 10 * length - 1.5 * len(problems)
    if not COMPLEX & set(words):
        grammar = min(grammar, 7)
        problems.append("Try a longer sentence with because, although, if, when or which.")
    if len(sentences) < 2:
        grammar = min(grammar, 5)

    # 3. Topic: how many words about this topic were used
    hits = {k for k in topic["words"] if any(w == k or (len(k) > 3 and w.startswith(k)) for w in words)}
    own = {k for k in hits if k not in prompt}
    content_mark = 10 * length * min(1, (len(own) + 0.4 * len(hits - own)) / 5)

    # 4. Cohesion: linking words, enough sentences, ideas that connect
    low = " " + " ".join(words) + " "
    links = {x for x in LINKERS if f" {x} " in low}
    refer = {"it", "they", "this", "these", "them", "their", "he", "she", "we", "its", "such"} & set(words)
    cohesion = 10 * length * (0.55 * min(1, len(links) / 3) + 0.3 * min(1, len(sentences) / 3)
                              + 0.15 * min(1, len(refer) / 2))

    parts = dict(zip(empty, (lexical, grammar, content_mark, cohesion)))
    parts = {k: round(max(0, min(10, v)), 1) for k, v in parts.items()}
    total = sum(parts.values()) / 4
    notes = problems
    if wrong:
        notes.append("Check the spelling: " + ", ".join(wrong[:8]) + ".")
    if len(words) < 40:
        notes.append(f"You wrote {len(words)} words. Write 40 to 50 words for the full mark.")
    if len(links) < 3:
        notes.append("Use more linking words, such as however, because, for example.")
    if len(own) < 5:
        notes.append("Say more about the topic itself.")
    if not hits:
        total = min(total, 2)
        notes.append("The text does not seem to be about the topic.")
    if variety < 0.4 or len(wrong) > len(set(content)) * 0.4:
        total = min(total, 2)
        notes.append("Too many repeated or unknown words.")
    return total, {"text": text, "parts": parts, "notes": notes[:8]}

# ---------------------------------------------------------------- speaking

SHORT = {"i'm": "i am", "it's": "it is", "don't": "do not", "can't": "cannot", "we're": "we are", "isn't": "is not",
         "they're": "they are", "you're": "you are", "didn't": "did not", "doesn't": "does not", "i've": "i have"}
SPEAKING_SECONDS = 120


def score_speaking(card, answers):
    """A two-minute talk about a card with one topic and three questions.

    answers = {"text": what the browser heard, "seconds": time spoken, "pauses": long silences}
    """
    answers = answers if isinstance(answers, dict) else {}
    text = " ".join(str(answers.get("text") or "")[:6000].split())
    try:
        seconds = max(1, min(SPEAKING_SECONDS, float(answers.get("seconds"))))
        pauses = max(0, min(20, int(answers.get("pauses"))))
    except (TypeError, ValueError, OverflowError):
        seconds, pauses = SPEAKING_SECONDS, 0
    low = text.lower().replace("’", "'").replace("-", " ")
    words = " ".join(SHORT.get(w, w) for w in re.findall(r"[a-z0-9]+(?:'[a-z]+)?", low)).split()
    names = ("Fluency", "Lexical resource", "Grammar", "Cohesion and coherence")
    if len(words) < 10:
        return 0, {"text": text, "parts": dict.fromkeys(names, 0), "notes": ["Speak for longer. We heard fewer than 10 words."]}

    fillers = sum(w in ("um", "uh", "er", "erm", "hmm") for w in words)
    clean = [w for w in words if w not in ("um", "uh", "er", "erm", "hmm")]
    repeats = sum(a == b for a, b in zip(clean, clean[1:]))
    clean = [w for i, w in enumerate(clean) if not i or w != clean[i - 1]]
    length = min(1, len(clean) / 120)
    joined = " ".join(clean)
    content = [w for w in clean if w not in SMALL]
    variety = len(set(content)) / max(1, len(content))
    better = {w for w in content if RANK.get(w, 0) > 1200}

    # 1. Fluency: how much, how fast, and how smoothly
    speed = len(words) / (seconds / 60)
    pace = 1 if 90 <= speed <= 180 else speed / 90 if speed < 90 else max(0.5, 180 / speed)
    fluency = 10 * (0.6 * min(1, len(clean) / 150) + 0.4 * pace * length) - 0.4 * fillers - 0.4 * repeats - 0.5 * min(6, pauses)

    # 2. Lexical resource: different words and less common words
    lexical = 10 * length * (0.45 * min(1, variety / 0.65) + 0.35 * min(1, len(better) / 10) + 0.2)

    # 3. Grammar: starts full and loses marks for each problem
    problems = grammar_problems(joined, [joined], speech=True)
    grammar = 10 * length - 1.2 * len(problems)
    if len(COMPLEX & set(clean)) < 2:
        grammar = min(grammar, 7)
        problems.append("Use more joined sentences with because, although, if, when or which.")

    # 4. Cohesion and coherence: linking words, and an answer to all three questions
    links = {x for x in LINKERS + ["and"] if f" {x} " in f" {joined} "}
    refer = {"it", "they", "this", "these", "them", "their", "he", "she", "we", "its", "such"} & set(clean)
    answered = [min(1, sum(any(w == k or (len(k) > 3 and w.startswith(k)) for w in clean) for k in q["words"]) / 2)
                for q in card["questions"]]
    cohesion = 10 * length * (0.4 * min(1, len(links) / 6) + 0.45 * sum(answered) / 3 + 0.15 * min(1, len(refer) / 3))

    parts = {k: round(max(0, min(10, v)), 1) for k, v in zip(names, (fluency, lexical, grammar, cohesion))}
    total = sum(parts.values()) / 4
    notes = [f"We found no clear answer to: {q['question']}" for q, a in zip(card["questions"], answered) if a < 0.5]
    if len(clean) < 150:
        notes.append(f"You said {len(clean)} words. Aim for about 150 in two minutes.")
    if speed > 180:
        notes.append("You spoke very fast. Slow down a little.")
    if pauses:
        notes.append(f"You stopped for a long time {pauses} time{'s' if pauses > 1 else ''}. Keep talking.")
    if fillers + repeats > 2:
        notes.append("Try not to repeat words or say um and er.")
    if len(links) < 6:
        notes.append("Use more linking words, such as first, then, however, for example.")
    notes += problems
    if not any(answered):
        total = min(total, 2)
        notes.insert(0, "The talk does not seem to be about the card.")
    if variety < 0.25:
        total = min(total, 2)
        notes.insert(0, "The same words came again and again.")
    return total, {"text": text, "parts": parts, "notes": notes[:8]}
