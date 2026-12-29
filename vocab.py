"""Band Vocabulary: the word lists, the dictionary check for words that candidates add, and the five exercises.

data/words.json       our words. "sets" holds the lists and "words" one row for each word.
data/dictionary.sqlite    WordNet 3.1 (English) and MinhasKamal/BengaliDictionary (Bengali). It is only read, never changed.
"""
import difflib
import functools
import json
import re
import sqlite3
from pathlib import Path

import engine

DATA = Path(__file__).parent / "data"
MAX_OWN = 300             # words that one person can add
FIELDS = ("word", "pos", "mean", "bn", "ex1", "ex2", "task", "example", "gap", "normal", "better", "pair", "topic")
SCHEMA = """
-- The words that candidates add to their own list.
CREATE TABLE IF NOT EXISTS own_words (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    skill TEXT NOT NULL,
    word TEXT NOT NULL,
    pos TEXT NOT NULL,
    mean TEXT NOT NULL,
    bn TEXT NOT NULL,
    ex1 TEXT NOT NULL,
    ex2 TEXT NOT NULL,
    normal TEXT NOT NULL,
    better TEXT NOT NULL,
    UNIQUE (user_id, word, skill)
);
-- What a candidate wrote for each word. part 0 = “Your sentence”, 1 to 5 = the exercises.
CREATE TABLE IF NOT EXISTS word_work (
    user_id INTEGER NOT NULL REFERENCES users(id),
    word TEXT NOT NULL,
    part INTEGER NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (user_id, word, part)
);
"""
# Questions for the words that candidates add. Each word keeps the same question.
TASKS = {
    "writing": ["Should schools teach practical skills as well as academic subjects?", "How can cities become better places to live?",
                "Do the advantages of the internet outweigh the disadvantages?", "Why do many young people move to other countries?",
                "Who should pay to protect the environment: governments or people?"],
    "speaking": ["Describe something that you learned last year.", "What do you like about the place where you live?",
                 "How has your daily life changed in the last five years?", "Describe a person who helped you.",
                 "Why do people like to travel?"],
}


class Refused(Exception):
    """Something the person has to change."""


@functools.cache
def lists():
    data = json.loads((DATA / "words.json").read_text(encoding="utf-8"))
    for group in data["sets"]:
        group["words"] = [dict(zip(FIELDS, row), id=f"{group['key']}-{i}") for i, row in enumerate(group["words"], 1)]
    return {group["key"]: group for group in data["sets"]}


def dictionary():
    return sqlite3.connect(f"file:{DATA / 'dictionary.sqlite'}?mode=ro", uri=True)


# ---------------------------------------------------------------- the forms of a word

BE = r"(?:be|is|are|am|was|were|been|being|\w+'(?:s|re|m))(?: \w+)?"
MY, ME = r"(?:my|your|his|her|its|our|their)", r"(?:me|you|him|her|it|us|them)"
SELF = r"(?:myself|yourself|himself|herself|itself|ourselves|themselves|yourselves)"
OTHER = {"my": MY, "your": MY, "me": ME, "yourself": SELF, "myself": SELF, "someone's": rf"(?:{MY}|(?:\w+ ){{0,2}}?\w+'s?)",
         "someone": r"(?:[\w'-]+ ){0,3}?[\w'-]+", "something": r"(?:[\w'-]+ ){0,4}?[\w'-]+", "people": r"(?:people|others|me|him|her|us|them|everyone|\w+)"}
I = r"(?:I|you|he|she|we|they|people)"
# Phrases that other words can enter, or that change in their own way
SPECIAL = {
    "learn by heart": r"\b(?:learn|learns|learned|learnt|learning) (?:[\w'-]+ ){0,4}?by heart\b",
    "pass with flying colours": r"\b(?:pass|passes|passed|passing) (?:[\w'-]+ ){0,4}?with flying colou?rs\b",
    "take its toll": r"\b(?:take|takes|took|taken|taking) (?:its|their|a) (?:\w+ )?toll\b",
    "it boils down to": r"\b(?:it|this|that) (?:all )?(?:boils|boiled) down to\b",
    "rub people up the wrong way": r"\b(?:rub|rubs|rubbed|rubbing) (?:[\w'-]+ ){1,3}?up the wrong way\b",
    "a lump in my throat": rf"\blump (?:in|to) {MY} throat\b",
    "make headway": r"\b(?:make|makes|made|making) (?:\w+ )?headway\b",
    "pick someone's brains": r"\b(?:pick|picks|picked|picking) (?:(?:[\w'-]+ ){1,3}?brains?|the brains? of)\b",
    "not be worth the hassle": r"\b(?:not|never|n't|\w+n't)(?: be)? worth the hassle\b",
    "run late": r"\b(?:run|runs|running|ran) (?:[\w'-]+ ){0,3}?late\b",
    "pay in cash": r"\b(?:pay|pays|paid|paying) (?:[\w'-]+ ){0,4}?in cash\b",
    "be worth it": r"\bworth it\b",
    "ask for help": r"\b(?:ask|asks|asked|asking) (?:[\w'-]+ ){0,3}?for help\b",
    "it cuts both ways": r"\bcuts? both ways\b",
    "be caught off guard": rf"\b(?:caught|catch|catches) (?:{ME} )?off guard\b",
    "bite off more than i can chew": rf"\b(?:bite|bites|bit|bitten|biting) off more than {I} (?:can|could) chew\b",
    "cross that bridge when i come to it": rf"\bcross (?:that|the) bridge when {I} (?:come|get)s? to it\b",
    "it slipped my mind": rf"\b(?:slip|slips|slipped) {MY} mind\b",
    "how's it going?": r"\bhow(?:'s| is) it going\b",
    "take for granted": r"\b(?:take|takes|took|taken|taking) (?:[\w'-]+ ){0,5}?for granted\b",
}
SMALL = {"a", "an", "the", "of", "on", "in", "to", "for", "with", "at", "and", "by", "from", "off", "out", "up", "down",
         "it", "as", "that", "if", "there", "all", "no", "let", "only"}
# British and American spelling of the same ending
SPELLING = [(r"is(e|ed|es|ing|ation|ations|ational)$", r"iz\1"), (r"lys(e|ed|es|ing)$", r"lyz\1"), (r"(l)l(ed|ing)$", r"\1\2"), (r"([bvl])our", r"\1or"),
            (r"^sceptic", "skeptic"), (r"^cos(y|ier|iest)$", r"coz\1"), (r"^unspoilt$", "unspoiled"), (r"^grey", "gray"), (r"^instil$", "instill"), (r"programme", "program"), (r"^spoilt$", "spoiled"), (r"^mum$", "mom"),
            (r"^judgement", "judgment"), (r"^defence", "defense"), (r"^centre", "center"), (r"^theatre", "theater"), (r"^travell", "travel")]


@functools.lru_cache(20000)
def is_word(word):
    if word in engine.RANK and engine.RANK[word] < 60000:
        return True
    with dictionary() as db:
        return bool(db.execute("SELECT 1 FROM senses WHERE word = ?", (word,)).fetchone())


def american(text):
    """The American spelling of a British word or sentence."""
    def change(m):
        word = m[0]
        if re.match("(?i)advertis|fill", word):
            return word
        for old, new in SPELLING:
            other = re.sub(old, new, word)
            if other != word and is_word(other.lower()):       # “revize” is not a word, so revise stays
                return other
        return word
    return re.sub(r"[A-Za-z-]+", change, text)


@functools.lru_cache(4000)
def odd_forms(word):
    with dictionary() as db:
        return tuple(db.execute("SELECT form, pos FROM odd WHERE base = ?", (word,)))


def forms(word):
    """fluctuate: fluctuates, fluctuated, fluctuating. take: takes, took, taken, taking."""
    odd = [form for form, _ in odd_forms(word)]
    regular = word == "show" or not any(pos == "verb" and not form.endswith(("t", "ing")) for form, pos in odd_forms(word))      # learnt and learned
    out = {word, word + ("es" if re.search(r"(s|x|z|ch|sh|o)$", word) else "s"), word + "ing", *odd, *([word + "ed"] if regular else [])}
    if word.endswith("e"):
        out |= {word[:-1] + "ing"} | ({word + "d"} if regular else set())
    if re.search(r"[^aeiou]y$", word):
        out |= {word[:-1] + "ies", word[:-1] + "ied"}
    if re.search(r"[aeiou][bdglmnprt]$", word):
        out |= {word + word[-1] + "ed", word + word[-1] + "ing"}
    return out


@functools.lru_cache(4000)
def pattern(word, pos):
    """A regular expression that finds the word in a text. It works in Python and in the browser."""
    either = lambda options: "(?:" + "|".join(sorted((re.escape(x).replace(r"\-", "-").replace(r"\ ", " ") for x in options), key=len, reverse=True)) + ")"
    if word.lower() in SPECIAL:
        return SPECIAL[word.lower()]
    parts = re.sub(r"[?!.,]", "", word.lower()).split()
    if parts[0] in ("a", "an", "the") and len(parts) > 1 and pos != "adj":
        parts, pos = parts[1:], "noun"         # “a slippery slope” changes only at the end
    verb = "verb" in pos or pos == "phrase"
    out, changed, optional = [], False, 0
    for i, part in enumerate(parts):
        if part == "be" and i == 0:
            out.append(BE)
            continue
        if part in ("a", "an") and verb:
            out.append(r"(?:an?|the|this|that|these)(?: \w+)??")
            optional = i
            continue
        if part in OTHER and i:
            out.append(OTHER[part])
            continue
        options = {part}
        if part not in SMALL:
            if verb and not changed:
                options, changed = forms(part), True
            elif not verb and i == len(parts) - 1 and pos == "noun":
                options = forms(part)
        if pos == "phrase" and i and i == len(parts) - 1 and part not in SMALL and not part.endswith("s"):
            options = options | {part + "s"}
        out.append(either(options | {american(x) for x in options}))
    # “pull it off”, “take clean water for granted”, “have a huge impact on”
    gap = r"(?: [\w'-]+){0,3}? " if "verb" in pos else " "
    text = out[0]
    for i, piece in enumerate(out[1:], 1):
        loose = i == 1 and gap != " " and parts[0] not in SMALL and parts[0] != "be"
        text += f"(?: {piece})?" if i == optional and parts[0] != "be" else (gap if loose else " ") + piece      # “meet deadlines”
    if parts[0] == "be" and len(parts) > 2:
        text = f"(?:{out[0]} )?" + text[len(out[0]) + 1:]      # “She got hooked on chess”, “It was a bit of a dark horse”
    return r"\b" + text + r"\b"


def flat(text):
    return re.sub(r"\s+", " ", text.replace("’", "'").replace("‘", "'")).strip()


def uses(item, text):
    """The place where the text uses the word, or None."""
    return re.search(pattern(item["word"], item["pos"]), re.sub(r"[,;:]", "", flat(text)), re.I) if item else None


def blank(item, sentence):
    """The sentence with a gap in place of the word."""
    m = re.search(pattern(item["word"], item["pos"]), sentence, re.I)
    return sentence[:m.start()] + "__________" + sentence[m.end():] if m else ""


# ---------------------------------------------------------------- the dictionary

def base_forms(word):
    """studies: study. The word itself comes first."""
    out = [word]
    with dictionary() as db:
        out += [r[0] for r in db.execute("SELECT base FROM odd WHERE form = ?", (word,))]
    for end, new in (("ies", "y"), ("ied", "y"), ("es", ""), ("es", "e"), ("s", ""), ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e")):
        if word.endswith(end) and len(word) > len(end) + 2:
            out.append(word[:-len(end)] + new)
    return list(dict.fromkeys(out))


def look_up(word):
    """Is this word in a dictionary? Gives its meanings, a Bengali meaning and example sentences."""
    word = flat(str(word)).lower().strip(".,!?\"")
    if not re.fullmatch(r"[a-z][a-z' -]{1,40}", word) or len(word.split()) > 6:
        raise Refused("Write one English word or a short phrase. Use letters only.")
    with dictionary() as db:
        # First a word with an English description (went: go), then any word that the Bengali dictionary knows
        for described in (True, False):
            for form, name in [(f, n) for f in base_forms(word) for n in dict.fromkeys([f, american(f), f.replace("-", " "), f.replace(" ", "-")])]:
                rows = db.execute("""SELECT s.pos, g.mean, g.examples FROM senses s JOIN glosses g ON g.id = s.gloss
                                     WHERE s.word IN (?, ?) GROUP BY g.id ORDER BY max(s.uses) DESC, min(s.n)""", (name, american(name))).fetchall()
                bangla = db.execute("SELECT mean FROM bangla WHERE word IN (?, ?)", (name, form)).fetchone()
                if rows if described else bangla:
                    shown = form if name != form.replace("-", " ") else name
                    kinds, senses = {}, []
                    for pos, mean, examples in rows:
                        mean = mean.replace("s.th.", "something").replace("s.o.", "someone")
                        kinds[pos] = kinds.get(pos, 0) + 1
                        if kinds[pos] <= 3 and len(senses) < 6:
                            senses.append({"pos": pos, "mean": mean[:1].upper() + mean[1:],
                                           "examples": [e for e in map(sentence, examples.split("|")) if e and uses({"word": shown, "pos": pos}, e)]})
                    # The most useful kind of word first, and the most common meaning first inside it
                    item = {"word": shown, "pos": senses[0]["pos"] if senses else "phrase"}
                    return {"found": True, "word": shown, "asked": word, "american": american(shown), "senses": senses,
                            "bn": bangla[0] if bangla else "", "examples": from_our_texts(item)}
        return {"found": False, "word": word, "near": near(db, word)}


def near(db, word):
    """Real words that look like a wrong one."""
    if " " in word:
        return []
    letters = "abcdefghijklmnopqrstuvwxyz"
    cuts = [(word[:i], word[i:]) for i in range(len(word) + 1)]
    one = {a + b[1:] for a, b in cuts if b} | {a + b[1] + b[0] + b[2:] for a, b in cuts if len(b) > 1} \
        | {a + c + b[1:] for a, b in cuts if b for c in letters} | {a + c + b for a, b in cuts for c in letters}
    real = [w for w in sorted((w for w in one if w in engine.RANK), key=engine.RANK.get)[:40]
            if db.execute("SELECT 1 FROM senses WHERE word = ?", (w,)).fetchone()]
    if len(real) < 3:
        same = [r[0] for r in db.execute("SELECT DISTINCT word FROM senses WHERE word LIKE ? AND length(word) BETWEEN ? AND ?",
                                         (word[:2] + "%", len(word) - 2, len(word) + 2)) if r[0] in engine.RANK]
        real += [w for w in difflib.get_close_matches(word, same, 4, .75) if w not in real]
    return real[:4]


def sentence(text):
    """Turns a dictionary example into a sentence. Returns "" when it is only a few words."""
    text = flat(text).strip(" ;")
    if len(text.split()) < 4 or len(text) > 140:
        return ""
    # “a tennis ball” has no verb, so it is not a sentence
    if not re.search(r"\b(is|are|was|were|has|have|had|will|can|could|must|should|do|does|did|would|may|don't|\w+ed|\w+s|went|made|took|gave|came|got|put|ran|let)\b", text.split(" ", 1)[1]) \
            or not re.match(r"(I|you|he|she|it|we|they|the|this|that|these|those|his|her|my|our|their|your|there|in|at|on|don't|\w+s)\b", text, re.I):
        return ""
    text = text[0].upper() + text[1:]
    return text if text[-1] in ".!?" else text + "."


@functools.cache
def our_sentences():
    """Short, clean sentences from the Reading passages (Wikipedia, CC BY-SA)."""
    data = json.loads((DATA / "reading.json").read_text(encoding="utf-8"))
    out = []
    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("text"), str):
                out.extend(re.split(r"(?<=[.!?])\s+(?=[A-Z])", x["text"].replace("\n", " ")))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return [s for s in dict.fromkeys(out) if 5 <= len(s.split()) <= 16 and re.fullmatch(r"[A-Z][A-Za-z ,'-]+\.", s)]


def from_our_texts(item):
    found = re.compile(pattern(item["word"], item["pos"]), re.I)
    return sorted((s for s in our_sentences() if found.search(s) and sentence(s)), key=len)[:2]


# ---------------------------------------------------------------- pages

def clean_item(item, skill, other="", audio=True):
    """What the browser needs for one word."""
    us = american(item["word"])
    return {**{k: item[k] for k in ("id", "word", "pos", "mean", "bn", "ex1", "ex2", "task", "example", "gap", "normal", "better", "pair", "topic")},
            "skill": skill, "american": us if us != item["word"] else "", "find": pattern(item["word"], item["pos"]),
            "pairfind": other, "audio": audio}


def own_items(db, user):
    rows = db.execute("SELECT * FROM own_words WHERE user_id = ? ORDER BY id", (user,)).fetchall()
    out = []
    for i, r in enumerate(rows):
        others = [x for x in rows if x["skill"] == r["skill"] and x["id"] != r["id"]]
        pair = others[i % len(others)] if others else None
        item = {**dict(r), "id": f"own-{r['id']}", "task": TASKS[r["skill"]][r["id"] % 5], "example": "", "topic": "My words",
                "pair": pair["word"] if pair else "", "pairpos": pair["pos"] if pair else ""}
        item["gap"] = blank(item, r["ex2"])
        out.append(item)
    return out


def find_item(db, user, key):
    """Gives (item, skill, the other word of exercise 5)."""
    name, _, number = str(key).rpartition("-")
    if name == "own":
        for item in own_items(db, user):
            if item["id"] == key:
                return item, item["skill"], {"word": item["pair"], "pos": item["pairpos"]} if item["pair"] else None
    group = lists().get(name)
    if group and number.isdigit() and 1 <= int(number) <= len(group["words"]):
        item = group["words"][int(number) - 1]
        return item, group["skill"], next((w for w in group["words"] if w["word"] == item["pair"]), None)
    raise Refused("This word is not here any more.")


def work(db, user, prefix):
    done = {}
    for r in db.execute("SELECT word, part, text FROM word_work WHERE user_id = ? AND word LIKE ?", (user, prefix + "-%")):
        done.setdefault(r["word"], {})[r["part"]] = r["text"]
    return done


def menu(db, user):
    """The first page: every list with the number of finished words."""
    counts = {}
    for r in db.execute("SELECT word FROM word_work WHERE user_id = ? AND part BETWEEN 1 AND 5 GROUP BY word HAVING count(*) = 5", (user,)):
        name = r["word"].rpartition("-")[0]
        counts[name] = counts.get(name, 0) + 1
    own = db.execute("SELECT count(*) FROM own_words WHERE user_id = ?", (user,)).fetchone()[0]
    return {"sets": [{"key": g["key"], "band": g["band"], "skill": g["skill"], "title": g["title"], "about": g["about"],
                      "total": len(g["words"]), "done": counts.get(g["key"], 0)} for g in lists().values()],
            "own": {"total": own, "done": counts.get("own", 0)}}


def one_list(db, user, key):
    if key == "own":
        items = own_items(db, user)
        return {"key": "own", "title": "My words", "skill": "", "work": work(db, user, "own"), "words": [
            clean_item(i, i["skill"], pattern(i["pair"], i["pairpos"]) if i["pair"] else "", False) for i in items]}
    group = lists().get(key)
    if not group:
        raise Refused("This list does not exist.")
    by_word = {w["word"]: w for w in group["words"]}
    return {"key": key, "title": group["title"], "skill": group["skill"], "band": group["band"], "work": work(db, user, key), "words": [
        clean_item(w, group["skill"], pattern(w["pair"], by_word[w["pair"]]["pos"])) for w in group["words"]]}


def add(db, user, body):
    """Saves a word of the candidate's own, after the dictionary knows it."""
    get = lambda name, most=200: flat(str(body.get(name) or ""))[:most]
    word = get("word", 42).lower()
    found = look_up(word)
    if not found["found"]:
        raise Refused(f"“{word}” is not in the dictionary, so it cannot be added.")
    word, skill, pos = found["word"], get("skill"), get("pos")
    if skill not in TASKS:
        raise Refused("Choose Writing or Speaking.")
    if pos not in {"noun", "verb", "adj", "adverb", "phrase"}:
        raise Refused("Choose what kind of word it is.")
    if " " in word and pos == "verb":
        pos = "phrasal verb"
    item = {"word": word, "pos": pos}
    mean, bn, normal, better = get("mean"), get("bn", 120), get("normal"), get("better")
    examples = [get("ex1"), get("ex2")]
    if len(mean) < 3:
        raise Refused("Write an English description in easy words.")
    if not re.search("[\u0980-\u09ff]", bn):
        raise Refused("Write the Bengali meaning in Bengali letters.")
    for n, text in enumerate(examples, 1):
        if len(text.split()) < 3:
            raise Refused(f"Example {n} must be a full sentence.")
        if not re.search(pattern(word, pos), text, re.I):
            raise Refused(f"Example {n} must use the word “{word}”.")
    if examples[0].lower() == examples[1].lower():
        raise Refused("Write two different examples.")
    if bool(normal) != bool(better):
        raise Refused("Write both sentences for “Normal” and “With this word”, or leave both empty.")
    if better and not uses(item, better):
        raise Refused(f"The sentence “With this word” must use “{word}”.")
    if normal and uses(item, normal):
        raise Refused(f"The normal sentence must not use “{word}”.")
    if db.execute("SELECT count(*) FROM own_words WHERE user_id = ?", (user,)).fetchone()[0] >= MAX_OWN:
        raise Refused(f"Your list is full. It can hold {MAX_OWN} words.")
    end = lambda t: t and (t[0].upper() + t[1:] + ("" if t[-1] in ".!?" else "."))
    try:
        row = db.execute("""INSERT INTO own_words (user_id, skill, word, pos, mean, bn, ex1, ex2, normal, better)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                         (user, skill, word, pos, mean[:1].upper() + mean[1:], bn, *map(end, examples), end(normal), end(better)))
    except sqlite3.IntegrityError:
        raise Refused(f"“{word}” is already in your list.") from None
    db.commit()
    return {"id": f"own-{row.lastrowid}"}


def remove(db, user, key):
    number = str(key).removeprefix("own-")
    if number.isdigit():
        db.execute("DELETE FROM own_words WHERE id = ? AND user_id = ?", (int(number), user))
        db.execute("DELETE FROM word_work WHERE word = ? AND user_id = ?", (f"own-{number}", user))
        db.commit()


# ---------------------------------------------------------------- checking the exercises

def words_of(text):
    return re.findall(r"[a-z0-9']+", american(flat(text)).lower())


def close(a, b):
    return difflib.SequenceMatcher(None, words_of(a), words_of(b)).ratio()


@functools.cache
def our_words():
    """Every word that our own lists use, so none of them is called a spelling mistake."""
    text = " ".join(str(x) for g in lists().values() for w in g["words"] for x in w.values())
    out = set(re.findall(r"[a-z']+", text.lower()))
    return out | {f for g in lists().values() for w in g["words"] if " " not in w["word"] for f in forms(w["word"])}


def real_word(word):
    if engine.known(word) or word in our_words():
        return True
    with dictionary() as db:
        return any(db.execute("SELECT 1 FROM senses WHERE word = ?", (w,)).fetchone() for w in {word, american(word), *base_forms(word)})


def wrong_spelling(text, spoken):
    if spoken:
        return []
    names = set(re.findall(r"(?<![.!?] )(?<!^)\b[A-Z][a-z]+", text))         # names in the middle of a sentence
    return list(dict.fromkeys(w for w in re.findall(r"[A-Za-z']+", text) if w not in names and not (w.isupper() and len(w) < 6) and not real_word(w.lower())))


def check(db, user, body):
    """Checks one exercise. Gives {"ok", "notes", "model"} and saves the text when it is right."""
    item, skill, other = find_item(db, user, body.get("word"))
    part, spoken = body.get("part"), bool(body.get("spoken"))
    text = flat(str(body.get("text") or ""))[:400]
    if part not in range(6):
        raise Refused("This exercise does not exist.")
    word, must, notes, model = item["word"], [], [], ""
    count, there = len(words_of(text)), uses(item, text)
    if not text:
        raise Refused("Write your answer first." if skill == "writing" else "Say your answer first.")
    if part == 2:
        found = re.search(pattern(word, item["pos"]), item["ex2"], re.I)
        before, _, after = item["gap"].partition("__________")
        same = lambda t: words_of(t.strip(" .,"))
        ok = same(text) in (same(item["ex2"][len(before):len(item["ex2"]) - len(after)]), same(found[0]), same(item["ex2"]))
        if not ok and uses(item, text):
            must.append("It is the right word, but the form is wrong. Look at the time and at the words around the gap.")
        elif not ok:
            must.append(f"The missing word is a form of “{word}”.")
        model = item["ex2"]
    else:
        if not there:
            must.append(f"Use “{word}” in your sentence.")
        if part == 1 and skill == "speaking":
            times = max(1, round(count / max(1, len(words_of(item["ex1"])))))
            if close(text, " ".join([item["ex1"]] * times)) < .75:
                must.append("This is not the same as Example 1. Read it aloud again, slowly.")
        elif part == 1:
            near_it = close(text, item["ex1"])
            if near_it == 1:
                must.append("This is the same sentence. Change one detail, such as a name, a number or a place.")
            elif near_it < .4:
                must.append("Stay close to Example 1. Change only one detail.")
        elif part == 3:
            model = item["better"]
            if item["normal"]:
                stems = lambda t: {w[:5] for w in words_of(t) if len(w) > 2} - {w[:5] for w in words_of(word)} - {"the", "and", "was", "has", "had", "for", "very", "are"}
                keep = stems(item["normal"] + " " + item["better"])
                if close(text, item["normal"]) == 1:
                    must.append("This is still the normal sentence. Make it better with the word.")
                # Some phrases replace the whole sentence, so there is nothing left to compare
                elif stems(item["better"]) & stems(item["normal"]) and not stems(text) & keep:
                    must.append("Keep the meaning of the normal sentence.")
            elif not text.endswith("?") and not spoken:
                must.append("Write a question. It ends with a question mark.")
        elif part in (0, 4):
            if count < 5:
                must.append("Write a full sentence of five words or more.")
            if any(s and close(text, s) > .9 for s in (item["ex1"], item["ex2"], item["example"], item["better"])):
                must.append("This is one of our sentences. Write your own.")
            model = item["example"] if part == 4 else ""
        elif part == 5:
            if other and not uses(other, text):
                must.append(f"Use “{other['word']}” too.")
            if skill == "writing" and len(re.findall(r"[.!?](?:\s|$)", text)) < 2:
                must.append("Write two sentences. End each one with a full stop.")
            elif skill == "speaking" and count < 25:
                must.append("Say more. 30 seconds is about 50 words, and you need 25 or more.")
            elif count < 8:
                must.append("Make the two sentences a little longer.")
        if part in (1, 3) and count < 3:
            must.append("Write a full sentence.")
        bad = wrong_spelling(text, spoken)
        if bad:
            must.append("Check the spelling of " + ", ".join(f"“{w}”" for w in bad[:4]) + ".")
        pieces = [s for s in re.split(r"(?<=[.!?])\s+", text) if s]
        notes += list(dict.fromkeys(engine.grammar_problems(text, pieces, spoken)))[:3]
    ok = not must
    if ok:
        db.execute("INSERT OR REPLACE INTO word_work VALUES (?, ?, ?, ?)", (user, item["id"], part, text))
        db.commit()
    return {"ok": ok, "must": must, "notes": notes, "model": model if ok or body.get("tries", 0) >= 2 else "", "text": text}
