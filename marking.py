"""Marks the 130 mock tests: 120 full mocks (T001-T120) and 10 practice sets (P001-P010).

The marks come from rules you can read here and from judge.py, which learned from essays with known bands.
No AI service is asked, so the same text always gets the same band.
Listening and Reading follow the real test: one mark for each right answer, then a band from the marks.
Writing and Speaking bands are an estimate from things a program can count. They cannot replace an examiner.
"""
import json
import re
from functools import lru_cache

import engine
import judge
from engine import COMPLEX, DATA, LINKERS, RANK, SHORT, SMALL, answer_words, known, mark_words

FULL_TESTS, PRACTICE_SETS = 120, 10
TASKS = json.loads((DATA / "writing_tasks.json").read_text(encoding="utf-8"))
HARD = json.loads((DATA / "hard_tasks.json").read_text(encoding="utf-8"))      # the ten Module Writing tests, each harder than the last
VISUALS = {t["id"]: t for t in TASKS["part1"] + HARD["part1"]}
ESSAYS = {t["id"]: t for t in TASKS["part2"] + HARD["part2"]}
SPEAK = json.loads((DATA / "speaking_tasks.json").read_text(encoding="utf-8"))
QUESTIONS = {q["id"]: q for q in SPEAK["personal"] + SPEAK["follow"]}
CUE_CARDS = {c["id"]: c for c in SPEAK["cards"]}

# Right answers out of 40 -> band
LISTENING_BANDS = ((39, 9), (37, 8.5), (35, 8), (32, 7.5), (30, 7), (26, 6.5), (23, 6), (18, 5.5), (16, 5),
                   (13, 4.5), (10, 4), (8, 3.5), (6, 3), (4, 2.5), (2, 2), (1, 1), (0, 0))
READING_BANDS = ((39, 9), (37, 8.5), (35, 8), (33, 7.5), (30, 7), (27, 6.5), (23, 6), (19, 5.5), (15, 5),
                 (13, 4.5), (10, 4), (8, 3.5), (6, 3), (4, 2.5), (2, 2), (1, 1), (0, 0))
LETTERS = "ABCDEFGH"


@lru_cache(maxsize=40)
def load_test(test_id):
    return json.loads((DATA / "tests" / f"{test_id}.json").read_text(encoding="utf-8"))


def round_band(x):
    """6.25 becomes 6.5 and 6.20 becomes 6.0, as in IELTS."""
    return max(0.0, min(9.0, int(x * 2 + 0.5 + 1e-9) / 2))


def careful_band(x):
    """The estimated bands go down to the half band below, unless only a little is missing: 6.40 becomes 6.5 and 6.35 becomes 6.0."""
    return max(0.0, min(9.0, int(x * 2 + 0.2 + 1e-9) / 2))


def shifted(parts, raw):
    """Moves the four marks up or down together, so that they fit the band."""
    move = raw - sum(parts.values()) / len(parts)
    return {k: max(1.0, min(9.0, int((v + move) * 2 + 0.5) / 2)) for k, v in parts.items()}


# ---------------------------------------------------------------- which full mock is open

def needed(number):
    """What opens full mock `number`: (overall band, Listening band) in the test before it."""
    if number == 1:
        return 2.5, 0           # in the preparatory exam
    if number == 2:
        return 4.5, 0
    return (4.5 if number <= 100 else 7.5), 5.5         # 7.5 is very high here, because Writing and Speaking are marked carefully


def open_until(preparatory, results):
    """The highest open full mock, 0 when all are locked. results = {number: [{"overall", "listening"}, ...]}"""
    if (preparatory or 0) < needed(1)[0]:
        return 0
    number = 1
    while number < FULL_TESTS:
        overall, listening = needed(number + 1)
        if not any(r["overall"] >= overall and r["listening"] >= listening for r in results.get(number, [])):
            break
        number += 1
    return number


# ---------------------------------------------------------------- what the candidate may see

def writing_ids(number):
    """Module Writing 1 to 10. None of these questions is in a full mock test."""
    i = (number - 1) % len(HARD["part1"])
    return [HARD["part1"][i]["id"], HARD["part2"][i]["id"]]


def public(section, test_id, part=None, number=None):
    """The task without its answers."""
    if section == "writing":
        a, b = writing_ids(number) if number else load_test(test_id)["writing"]
        return {"part1": {k: v for k, v in VISUALS[a].items() if k != "keys"}, "part2": {k: v for k, v in ESSAYS[b].items() if k not in ("words", "main")}}
    test = load_test(test_id)
    if section == "listening":
        return [{k: p[k] for k in ("module", "title", "scene", "blocks", "audio", "intro")}
                for p in test["listening"] if part in (None, p["module"])]
    if section == "reading":
        return [{k: p[k] for k in ("title", "url", "letters", "paragraphs", "blocks")} for p in test["reading"]]
    s = test["speaking"]
    return {"personal": [QUESTIONS[q] for q in s["personal"]], "card": CUE_CARDS[s["card"]],
            "follow": [QUESTIONS[q] for q in s["follow"]]}


# ---------------------------------------------------------------- Listening and Reading

def fits(given, rule):
    """Is the answer inside the word limit? Numbers are free when the rule allows a number."""
    words = re.sub(r"^(a|an|the) ", "", given.lower()).split()
    if "number" in rule:
        words = [w for w in words if not re.match(r"[£$€]?\d", w)]
    limit = 1 if re.search(r"\bone\b", rule) else 2 if re.search(r"\btwo\b", rule) else 3
    return len(words) <= limit


def right_words(given, accepted, rule):
    return bool(given) and fits(given, rule) and mark_words(given.lstrip("£$€ "), accepted) == 1


def with_text(letters, options):
    """"B" becomes "B. a new roof"."""
    return f"{letters}. {options[LETTERS.index(letters)]}" if options and letters and letters in LETTERS[:len(options)] else letters


def score_listening(test_id, part, answers):
    review = []
    for p in load_test(test_id)["listening"]:
        if part not in (None, p["module"]):
            continue
        for b in p["blocks"]:
            for n, question, rule, options in listening_questions(b):
                given, accepted = str(answers.get(str(n)) or "").strip()[:120], p["answers"][str(n)]
                if b["type"] == "two":              # two questions share one list, in any order
                    pair = {p["answers"][str(x)][0] for x in b["ns"]}
                    other = str(answers.get(str(b["ns"][0])) or "")
                    right = given in pair and not (n == b["ns"][1] and given == other)
                    answer = " and ".join(with_text(x, options) for x in sorted(pair))
                elif rule:
                    right, answer = right_words(given, accepted, rule), accepted[0]
                else:
                    right, answer = given == accepted[0], with_text(accepted[0], options)
                review.append({"n": n, "question": question, "given": with_text(given, options), "answer": answer,
                               "mark": int(right), "source": p["evidence"][str(n)]})
    return finish_marks(review, LISTENING_BANDS)


def scripts(test_id, part=None):
    """The words of the recordings. Only for a finished test."""
    return [{k: p[k] for k in ("module", "title", "audio", "script")} for p in load_test(test_id)["listening"] if part in (None, p["module"])]


def listening_questions(b):
    """Yields (number, question text, word limit rule, options with letters)."""
    if b["type"] == "gaps":
        for line in b["lines"]:
            for n in re.findall(r"\[(\d+)\]", line):
                yield int(n), re.sub(r"\[(\d+)\]", lambda m, n=n: "_____" if m[1] == n else "...", line), b["rule"], None
    elif b["type"] == "two":
        for n in b["ns"]:
            yield n, b["question"], "", b["options"]
    elif "items" in b:
        for t in b["items"]:
            yield t["n"], t["text"], "", b["options"] if b["type"] == "match" else None
    else:
        yield b["n"], b["question"], b.get("rule", ""), b.get("options")


def score_reading(test_id, answers):
    review = []
    for p in load_test(test_id)["reading"]:
        first = p["blocks"][0]["first"]
        for b in p["blocks"]:
            for t in b["items"]:
                n = t["n"]
                given, accepted = str(answers.get(str(n)) or "").strip()[:120], p["answers"][n - first]
                options = b.get("options") if b["type"] == "match" else None
                if b["type"] in ("gaps", "short"):
                    right = right_words(given, accepted, b["hint"])
                else:
                    right = given == accepted[0]
                review.append({"n": n, "question": t["q"], "given": with_text(given, options),
                               "answer": with_text(accepted[0], options), "mark": int(right), "source": p["evidence"][n - first]})
    return finish_marks(review, READING_BANDS)


def finish_marks(review, bands):
    right = sum(r["mark"] for r in review)
    band = next(b for least, b in bands if right >= least) if len(review) == 40 else None
    return {"band": band, "right": right, "of": len(review), "review": review}


# ---------------------------------------------------------------- language measures, for Writing and Speaking

def scale(x, points):
    """Reads a value from a line through points such as ((2, 4), (6, 7))."""
    if x <= points[0][0]:
        return points[0][1]
    for (a, fa), (b, fb) in zip(points, points[1:]):
        if x <= b:
            return fa + (fb - fa) * (x - a) / (b - a)
    return points[-1][1]


STRUCTURES = {
    "a joined sentence": r"\b(because|although|though|while|whereas|if|when|unless|since|even though)\b",
    "a relative clause": r"\b(which|who|whose|where)\b",
    "a passive": r"\b(is|are|was|were|been|being|be) (\w+ed|made|built|given|taken|shown|known|seen|done|found|sold|sent|put|cut|held|grown)\b",
    "a condition": r"\bif\b",
    "a perfect tense": r"\b(has|have|had) (been|\w+ed|made|become|gone|seen|taken|given|grown|fallen|risen|come)\b",
    "a modal verb": r"\b(could|should|would|might|must|may)\b",
    "a comparison": r"\b(more|less|fewer) (\w+ )?than\b|\b\w+er than\b|\bthe (most|least|highest|lowest|largest|smallest|best|worst)\b",
    "a verb with -ing after a preposition": r"\b(by|of|for|without|before|after|in|from|instead of) (?!morning|evening|building|during|nothing|something|anything|everything|king|spring)\w{2,}ing\b",
}


def language(text, speech=False):
    """Counts what both Writing and Speaking need."""
    low = text.lower().replace("’", "'").replace("“", '"').replace("”", '"')
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if re.search(r"[A-Za-z]", s)]
    words = re.findall(r"[a-z]+(?:'[a-z]+)?", low.replace("-", " "))
    if speech:
        words = " ".join(SHORT.get(w, w) for w in words).split()
        words = [w for w in words if w not in ("um", "uh", "er", "erm", "hmm")]
        words = [w for i, w in enumerate(words) if not i or w != words[i - 1]]
        low = " ".join(words)
    names = {w.lower() for s in sentences for w in re.findall(r"(?<=\s)[A-Z][a-z]+", s)}
    content = [w for w in words if w not in SMALL]
    kinds = set(content)
    wrong = [] if speech else sorted(w for w in kinds if w not in names and not known(w))
    problems = engine.grammar_problems(low if speech else text, [low] if speech else sentences, speech=speech)
    n = max(1, len(words))
    joined = " " + " ".join(words) + " "
    links = {x for x in LINKERS if f" {x} " in joined}
    most = max((joined.count(f" {x} ") for x in links if x not in ("so", "but", "when", "if", "which", "because", "as", "also", "since", "first", "then", "before")), default=0)
    lengths = [len(s.split()) for s in sentences] or [0]
    mean = sum(lengths) / len(lengths)
    return {
        "words": words, "n": len(words), "content": content, "kinds": kinds, "sentences": sentences, "wrong": wrong, "problems": problems,
        "errors": 100 * (len(problems) + len(wrong)) / n, "spelling": 100 * len(wrong) / n, "grammar": 100 * len(problems) / n,
        "variety": len(kinds) / max(1, (2 * len(content)) ** 0.5), "rare": len({w for w in kinds if RANK.get(w, 0) > 2000}) / max(1, len(kinds)),
        "links": links, "overused": most, "structures": [k for k, v in STRUCTURES.items() if re.search(v, joined)],
        "complex": sum(bool(COMPLEX & set(re.findall(r"[a-z]+", s.lower()))) for s in sentences) / max(1, len(sentences)),
        "mean": mean, "spread": (sum((x - mean) ** 2 for x in lengths) / len(lengths)) ** 0.5,
        "refer": len({"it", "they", "this", "these", "them", "their", "its", "such", "those"} & set(words)),
    }


def lexical_band(m, full):
    """full = 1 for a long text. A shorter text has fewer chances to show different words."""
    band = 0.55 * scale(m["variety"] / full, ((1.5, 2), (2.6, 4), (3.6, 5), (4.6, 6), (5.6, 7), (6.4, 8), (7.2, 9))) \
        + 0.45 * scale(m["rare"], ((0.02, 3), (0.08, 5), (0.16, 6), (0.25, 7), (0.34, 8), (0.42, 9)))
    return max(1, band - 0.7 * m["spelling"])


def grammar_band(m, speech=False):
    band = scale(m["grammar"], ((0, 9), (0.8, 8), (1.6, 7), (3, 6), (5, 5), (8, 4), (13, 3), (20, 2)))
    band = min(band, scale(len(m["structures"]), ((0, 4), (2, 5), (4, 6), (6, 7), (7, 8), (8, 9))))
    if not speech:
        band = min(band, scale(m["complex"], ((0, 5), (0.2, 6), (0.4, 7.5), (0.55, 9))), 5.5 if m["mean"] < 8 or m["mean"] > 38 else 9,
                   7 if m["spread"] < 3 else 9)
    return band


def stem(w):
    return re.sub(r"(ies|es|s|ed|ing|ly|er|ion|ions)$", "", w)[:7] if len(w) > 4 else w


def covered(keys, words):
    """The share of keys that the text uses, in any form."""
    have = {stem(w) for w in words}
    keys = [k.lower() for k in keys]
    return sum(all(stem(x) in have for x in k.split()) for k in keys) / max(1, len(keys))


# The next step for the weakest skill: (below this band, advice). The last one is for strong answers.
STEPS = {
    "Task achievement": ((5, "Answer every part of the task first. Read the question again and tick each part that you wrote about."),
                         (6.5, "Give each main idea its own paragraph, and support it with one detail, number or example."),
                         (10, "Develop each idea further: say what it is, why it matters, and what follows from it.")),
    "Coherence and cohesion": ((5, "Use clear paragraphs, and start each one with a sentence that says what it is about."),
                               (6.5, "Join your ideas with this, these, such and which, not only with words like however."),
                               (10, "Check that each sentence leads to the next one. Take out linking words that you do not need.")),
    "Vocabulary": ((5, "Learn 10 words for each common topic, and write one sentence with each of them."),
                   (6.5, "Do not repeat the same word. Use a synonym or change the form, such as pollute, pollution, polluted."),
                   (10, "Use exact words that go together, such as a sharp rise or a heavy cost.")),
    "Grammar and sentences": ((5, "Write short, correct sentences first. Check every verb: who does it, and when?"),
                              (6.5, "Mix short sentences with longer ones that use because, although, which or if."),
                              (10, "Leave 5 minutes to look for small mistakes with a, the, -s and prepositions.")),
    "Fluency": ((5, "Practise one topic three times in a row. Each time, talk a little longer."),
                (6.5, "When you need time, say “That is an interesting question” and do not stop."),
                (10, "Correct yourself less often. A small mistake is better than a long stop.")),
    "Grammar": ((5, "Use the past tense for old events and the present tense for habits. Listen to yourself for -s and -ed."),
                (6.5, "Add one longer sentence to each answer, with because, which or if."),
                (10, "Use a few harder forms, such as “If I had more time, I would…”.")),
}


SPOKEN = {
    "Coherence and cohesion": ((5, "Answer the question in your first sentence. Then give one reason and one example."),
                               (6.5, "Lead the listener with words like first, the main reason is, and for example."),
                               (10, "In Part 3, give both sides of the question before you give your own view.")),
    "Vocabulary": ((5, "Learn 10 words for each common topic, and say one sentence with each of them."),
                   (6.5, "Use a more exact word for good, bad, nice and many."),
                   (10, "Use natural pairs of words, such as a tight schedule or a strong habit.")),
}


def next_step(parts, speech=False):
    """The weakest skill and what to do about it."""
    name = min(parts, key=parts.get)
    steps = SPOKEN.get(name) if speech else None
    return [name, next(text for limit, text in steps or STEPS[name] if parts[name] < limit)]


USUAL = {"wich": "which", "alot": "a lot", "teh": "the", "thier": "their", "definately": "definitely", "childrens": "children", "childs": "children", "peoples": "people",
         "informations": "information", "advices": "advice", "nowdays": "nowadays", "dont": "don't", "cant": "can't", "doesnt": "doesn't"}


def suggest(word):
    """Known words that are one or two letters away, the most common first: "with or wish", or "" when there is none."""
    if word in USUAL:
        return USUAL[word]

    def near(w):
        cuts = [(w[:i], w[i:]) for i in range(len(w) + 1)]
        letters = "abcdefghijklmnopqrstuvwxyz"
        return {a + b[1:] for a, b in cuts if b} | {a + b[1] + b[0] + b[2:] for a, b in cuts if len(b) > 1} \
            | {a + c + b[1:] for a, b in cuts if b for c in letters} | {a + c + b for a, b in cuts for c in letters}
    if len(word) > 24:
        return ""
    one = near(word)
    found = [w for w in one if RANK.get(w, 10 ** 9) < 30000]
    if not found and len(word) < 14:
        found = [w for x in one for w in near(x) if w[:1] == word[:1] and RANK.get(w, 10 ** 9) < 15000]
    found = sorted(set(found), key=lambda w: (sorted(w) != sorted(word), RANK[w]))      # the same letters in another order come first
    return " or ".join(found[:1] if found and sorted(found[0]) == sorted(word) or len(word) > 6 else found[:2])


# ---------------------------------------------------------------- Writing

WRITING_LEAST = (150, 250)
PLANS = {
    "chart": ["Say in one sentence what the chart shows. Use your own words.", "Write the overview: the biggest change or difference, without numbers.",
              "Describe the first group of details with numbers.", "Describe the second group, and compare it with the first."],
    "steps": ["Say in one sentence what the picture shows. Use your own words.", "Write the overview: how many steps there are, and how it begins and ends.",
              "Describe the first half in order, with words like first, then and after that.", "Describe the second half. Use the passive: the water is heated."],
    "maps": ["Say in one sentence which place the maps show, and when.", "Write the overview: the biggest changes.",
             "Describe the changes in one area, and say where they are.", "Describe the other areas, and what stayed the same."],
    "pair": ["Say in one or two sentences what each picture shows. Use your own words.", "Write the overview: the biggest change or difference in each picture, without numbers.",
             "Describe the first picture with its most important numbers.", "Describe the second picture, and say how the two fit together. Do not give a reason that is not shown."],
    "ways": ["Say in one sentence what the two pictures show. Use your own words.", "Write the overview: how the two ways are alike, and the main difference.",
             "Describe the first way in order, with the passive: the ice is cut.", "Describe the second way in order, and compare: in contrast, instead of, both."],
    "essay": ["Introduction: say what the question is about, and give your view.", "First idea: explain it, then give an example.",
              "Second idea, or the other side: explain it, then give an example.", "Conclusion: say your view again in new words. Add no new ideas."],
}
SELF_CHECK = ["Did I answer the exact question, and not only the topic?", "Is each idea explained, or only named?", "Are my examples real and useful here?",
              "Would a reader who does not know the topic understand me?"]


def kinds_of(task):
    """A task can have two pictures: {"chart"}, {"steps"}, {"maps"} or {"chart", "two"}."""
    kinds = {p["kind"] for p in task.get("parts", [task])}
    return {"maps" if k == "map" else "chart" if k in ("bar", "pie", "line", "table") else "steps" for k in kinds} | ({"two"} if "parts" in task else set())


def plan_for(part, task):
    if part == 2:
        return PLANS["essay"]
    kinds = kinds_of(task)
    return PLANS["pair" if "two" in kinds and "chart" in kinds else "ways" if "two" in kinds else "maps" if "maps" in kinds else "chart" if "chart" in kinds else "steps"]


def clarity(m):
    """The extra rule of this website: hard to understand -0.20. Clear English gets nothing extra, because the band must not be too high."""
    if m["n"] < 40 or m["errors"] > 7 or m["mean"] > 36:
        return -0.2, "Hard to understand"
    if m["errors"] <= 1.6 and 9 <= m["mean"] <= 26:
        return 0, "Clear"
    return 0, "Understandable"


def score_task(task, part, text):
    text = text.strip()[:9000]
    m = language(text)
    least = WRITING_LEAST[part - 1]
    names = ("Task achievement", "Coherence and cohesion", "Vocabulary", "Grammar and sentences")
    if m["n"] < 20:
        return {"band": 1.0 if m["n"] else 0.0, "raw": 1.0 if m["n"] else 0.0, "words": m["n"], "parts": dict.fromkeys(names, 1.0 if m["n"] else 0.0),
                "clarity": [0, "Too short"], "notes": ["There is not enough text to mark."], "text": text,
                "plan": plan_for(part, task), "check": SELF_CHECK}
    low = text.lower()
    paragraphs = [p for p in re.split(r"\n\s*\n|\n", text) if len(p.split()) > 5]
    most = 9                                            # an essay about something else cannot get a high band
    prompt = task["text"] + " " + task.get("ask", "")
    notes = []

    # 1. Task achievement
    if part == 1:
        share = covered(task["keys"], m["words"] + re.findall(r"\d+", low))
        ta = scale(share, ((0, 3), (0.12, 4.5), (0.25, 5.5), (0.4, 6.5), (0.55, 7.5), (0.75, 9)))
        if share < 0.4:
            notes.append("Describe more parts of the picture.")
        if "chart" in kinds_of(task):
            figures = len(re.findall(r"\d+(?:[.,]\d+)?", low))
            ta = min(ta, scale(figures, ((0, 4), (2, 5.5), (5, 7), (8, 9))))
            if figures < 5:
                notes.append("Use more numbers from the chart.")
        if not re.search(r"\b(overall|in general|in summary|to sum up|it is clear|it can be seen|generally|in short)\b", low):
            ta = min(ta, 5)
            notes.append("Write an overview. Start a sentence with “Overall”.")
        if re.search(r"\b(i think|in my opinion|i believe|i feel)\b", low):
            ta -= 1
            notes.append("Do not give your opinion in Part 1.")
    else:
        keys = task.get("words") or [w for w in dict.fromkeys(re.findall(r"[a-z]{4,}", task["text"].lower())) if w not in SMALL]
        share = covered(keys, m["words"])
        # An essay about another question uses the three main words of this one never, or once by chance.
        main = {stem(w) for w in task.get("main") or sorted(keys, key=lambda w: -RANK.get(w, 10 ** 9))[:3]}
        about = sum(stem(w) in main for w in m["words"])
        most = {0: 4.5, 1: 5.5}.get(about, 9)
        ta = scale(share, ((0, 2.5), (0.15, 4.5), (0.35, 6), (0.6, 7), (0.9, 8.5)))
        if most < 9:
            notes.append("Your essay does not seem to answer this question, so the band is held down. Use the main words of the question in every paragraph.")
        elif share < 0.35:
            notes.append("Write more about the question itself.")
        if not re.search(r"\b(i (?:\w+ )?(?:think|believe|agree|disagree|feel)|in my (?:opinion|view)|this essay|my view)\b", low):
            ta = min(ta, 6)
            notes.append("Say clearly what you think.")
        if not re.search(r"\b(for example|for instance|such as)\b", low):
            ta = min(ta, 6.5)
            notes.append("Give at least one example.")
        if not paragraphs or not re.search(r"\b(in conclusion|to conclude|to sum up|in summary|overall|finally)\b", paragraphs[-1].lower()):
            ta = min(ta, 6.5)
            notes.append("End with a conclusion.")
        needs = {"adv": (r"\b(advantages?|benefits?|positive)\b", r"\b(disadvantages?|drawbacks?|problems?|negative)\b", "Write about both the advantages and the disadvantages."),
                 "problem": (r"\b(causes?|caused|reasons?|because|due to|leads? to)\b", r"\b(solutions?|solve[ds]?|should|could)\b", "Write about both the causes and the solutions."),
                 "discussion": (r"\b(some people|supporters|those who|on the one hand|one view)\b", r"\b(others?|on the other hand|however)\b", "Write about both views.")}
        if task["kind"] in needs:
            a, b, note = needs[task["kind"]]
            if not (re.search(a, low) and re.search(b, low)):
                ta = min(ta, 5)
                notes.append(note)
    lr = lexical_band(m, 1 if part == 2 else 0.82)
    ta = min(ta, lr + 1)                                # ideas need words
    if m["n"] < least:
        ta -= (least - m["n"]) / (15 if part == 1 else 25) * 0.5
        notes.append(f"Write at least {least} words. You wrote {m['n']}.")
    copied = longest_copy(re.findall(r"[a-z]+", prompt.lower()), m["words"])
    if copied > 9:
        ta -= 0.5
        notes.append("Use your own words. Do not copy the question.")

    # 2. Coherence and cohesion
    cc = scale(len(m["links"]), ((0, 3), (3, 4.5), (6, 5.5), (9, 6), (11, 6.5), (14, 8), (17, 9)) if part == 2 else ((0, 3.5), (1, 4.5), (3, 5.5), (5, 6.5), (8, 8), (10, 9)))
    want = (4, 6) if part == 2 else (3, 5)
    if len(paragraphs) < 2:
        cc = min(cc, 5)
    elif len(paragraphs) < want[0] or len(paragraphs) > want[1] + 1:
        cc = min(cc, 6.5)
    if len(paragraphs) < want[0]:
        notes.append(f"Use {want[0]} or more paragraphs. Leave an empty line between them.")
    if m["overused"] > 4:
        cc -= 0.5
        notes.append("You use the same linking word too often.")
    if m["refer"] < 3:
        cc -= 0.5

    gr = grammar_band(m)
    if len(m["links"]) < 4:
        notes.append("Use more linking words, such as however, therefore, for example.")
    if m["wrong"]:
        notes.append("Check the spelling: " + ", ".join(m["wrong"][:10]) + ".")
    notes += m["problems"][:5]
    if len(m["structures"]) < 5:
        notes.append("Try " + ", ".join([s for s in STRUCTURES if s not in m["structures"]][:3]) + ".")
    ta = min(ta, {4.5: 2.5, 5.5: 4}.get(most, 9))
    parts = {k: max(1.0, min(9.0, int(v * 2 + 1e-9) / 2)) for k, v in zip(names, (ta, cc, lr, gr))}
    if share == 0 and part == 2 or m["variety"] < 1.6 or len(m["wrong"]) > 0.35 * len(m["kinds"]):
        parts = {k: min(v, 3.0) for k, v in parts.items()}
        if most == 9:
            notes.insert(0, "The text does not answer the question.")
        most = min(most, 3)
    extra, word = clarity(m)
    # The rules above find what is missing. The judge knows how strong the English is. The lower one decides.
    level = judge.band(text, m, f"part{part}") - max(0, least - m["n"]) / least * 1.5
    raw = max(0.5, min(most, sum(parts.values()) / 4 + 0.5, level) + extra)
    parts = shifted(parts, raw)
    return {"band": careful_band(raw), "raw": round(raw, 2), "words": m["n"], "parts": parts, "clarity": [extra, word], "notes": notes[:10], "text": text,
            "spelling": [[w, suggest(w)] for w in m["wrong"][:15]], "next": next_step(parts if most == 9 else {names[0]: ta}), "plan": plan_for(part, task), "check": SELF_CHECK}


def longest_copy(a, b):
    """The longest run of the same words in both lists."""
    best, row = 0, [0] * (len(b) + 1)
    for x in a:
        new = [0] * (len(b) + 1)
        for j, y in enumerate(b):
            if x == y:
                new[j + 1] = row[j] + 1
                best = max(best, new[j + 1])
        row = new
    return best


def score_writing(tasks, answers):
    texts = [str(answers.get(k) or "") for k in ("part1", "part2")]
    one, two = score_task(VISUALS[tasks[0]], 1, texts[0]), score_task(ESSAYS[tasks[1]], 2, texts[1])
    raw = (one["raw"] + 2 * two["raw"]) / 3             # Part 2 counts twice, as in the real test
    return {"band": careful_band(raw), "raw": round(raw, 2), "tasks": [one, two]}


# ---------------------------------------------------------------- Speaking

# Feedback only. The real test does not mark movements, so the camera never changes the band.
CAMERA = {"confident": "You looked at the camera and kept your head calm.", "aware": "You moved a little, or looked away sometimes.",
          "doubt": "You moved a lot, or your face was often out of the picture.", "off": "The camera was off."}


def camera_result(c):
    """Turns what the camera program counted into one of the four sentences in CAMERA.

    seen = share of the time that a face was found, still = share of the time that the head was calm.
    """
    try:
        seen, still, looks = float(c["seen"]), float(c["still"]), int(c["looks"])
    except (TypeError, KeyError, ValueError):
        return "off"
    if looks < 20:
        return "off"
    if seen >= 0.85 and still >= 0.7:
        return "confident"
    return "doubt" if seen < 0.55 or still < 0.35 else "aware"


HEARD = ((0.9, "Very clear. The browser was almost always sure of your words."), (0.8, "Mostly clear. The browser was not sure of some words."),
         (0.65, "Sometimes hard to understand. Speak a little slower and finish the end of each word."),
         (0, "Often hard to understand. Check your microphone first. Then speak slower and open your mouth more."))


def heard_clearly(answers):
    """How sure the browser was of the words it wrote, 0 to 100, or None when the browser does not tell.
    It is a hint about pronunciation and not a mark for it, so it never changes the band."""
    talk = [a for key in ("personal", "card", "follow") for a in (answers.get(key) if isinstance(answers.get(key), list) else [answers.get(key)]) if isinstance(a, dict)]
    total = words = 0
    weak = []
    for a in talk:
        for phrase in (a.get("sure") if isinstance(a.get("sure"), list) else [])[:80]:
            try:
                text, sure = str(phrase[0])[:200].strip(), float(phrase[1])
            except (TypeError, ValueError, IndexError, KeyError):
                continue
            n = len(text.split())
            if not n or not 0 < sure <= 1:
                continue
            total += sure * n
            words += n
            if sure < 0.8:
                weak.append((sure, " ".join(text.split()[:14])))
    if words < 15:
        return None
    level = total / words
    return {"percent": round(level * 100), "say": next(t for limit, t in HEARD if level >= limit), "again": list(dict.fromkeys(t for _, t in sorted(weak)))[:4]}


SPOKEN_LEVEL = ((1, 0.8), (3, 2.2), (5.1, 3.85), (6, 4.75), (7, 5.7), (7.6, 6.3), (8, 6.9), (8.5, 7.7), (9, 8.5))
SPOKEN_LIMIT = ((1, 1), (3.6, 4), (4, 4.6), (5.3, 6.1), (5.6, 7), (5.9, 8.2), (7, 9))


def score_speaking(ids, answers):
    """answers = {"personal": [{"text", "seconds", "pauses"}, ...], "card": {...}, "follow": [...], "camera": {...}}"""
    names = ("Fluency", "Coherence and cohesion", "Vocabulary", "Grammar")

    def clean(a, longest):
        a = a if isinstance(a, dict) else {}
        try:
            return str(a.get("text") or "")[:5000], max(1, min(longest, float(a.get("seconds")))), max(0, min(20, int(a.get("pauses"))))
        except (TypeError, ValueError, OverflowError):
            return str(a.get("text") or "")[:5000], longest, 0

    def many(key, count):
        given = answers.get(key) if isinstance(answers.get(key), list) else []
        return [clean(given[i] if i < len(given) else None, 60) for i in range(count)]
    groups = [("Part 1", many("personal", len(ids["personal"])), 22, [QUESTIONS[q]["forms"][0] for q in ids["personal"]]),
              ("Part 2", [clean(answers.get("card"), 120)], 190, [CUE_CARDS[ids["card"]]["topic"]]),
              ("Part 3", many("follow", len(ids["follow"])), 38, [QUESTIONS[q]["forms"][0] for q in ids["follow"]])]
    talk = [(name, text, seconds, pauses, want, q) for name, list_, want, qs in groups for (text, seconds, pauses), q in zip(list_, qs)]
    said = [(t, len(t[1].split())) for t in talk]
    every = " ".join(t[1] for t in talk)
    m = language(every, speech=True)
    camera = CAMERA[camera_result(answers.get("camera"))]
    transcript = [{"part": t[0], "question": t[5], "text": t[1], "words": n, "aim": t[4]} for t, n in said]
    if m["n"] < 15:
        band = 1.0 if m["n"] else 0.0
        return {"band": band, "raw": band, "parts": dict.fromkeys(names, band), "camera": [0, camera], "heard": None, "notes": ["We heard almost nothing. Check your microphone."], "transcript": transcript}

    raw_words = every.lower().split()
    fillers = sum(w.strip(".,") in ("um", "uh", "er", "erm", "hmm") for w in raw_words)
    repeats = sum(a == b for a, b in zip(raw_words, raw_words[1:]))
    seconds = sum(t[2] for t, n in said if n)
    pauses = sum(t[3] for t, n in said if n)
    speed = m["n"] / (seconds / 60)
    full = sum(min(1, n / t[4]) * t[4] for t, n in said) / sum(t[4] for t, _ in said)      # how much was said, 0 to 1
    fluency = scale(speed, ((30, 2), (60, 3.5), (85, 5), (105, 6), (125, 7), (150, 7.5), (190, 7.5), (230, 6)))
    fluency -= 0.35 * 100 * (fillers + repeats) / m["n"] / 2 + 1.2 * pauses / (seconds / 60)
    fluency = min(fluency, scale(full, ((0.1, 2), (0.3, 4), (0.5, 5.5), (0.7, 7), (0.9, 9))))
    on_topic = sum(n >= 5 and (covered([w for w in re.findall(r"[a-z]{4,}", t[5].lower()) if w not in SMALL], re.findall(r"[a-z]+", t[1].lower())) > 0 or n >= 20)
                   for t, n in said) / len(said)
    links = len(m["links"] | ({"and"} if "and" in m["words"] else set()))
    cohesion = min(scale(links, ((0, 2), (3, 4), (5, 5), (8, 6), (11, 7), (14, 8), (17, 9))), scale(on_topic, ((0, 2), (0.5, 5), (0.8, 7), (1, 9))), scale(full, ((0.1, 3), (0.5, 6), (0.85, 9))))
    lexical = min(lexical_band(m, 1.05), scale(full, ((0.1, 3), (0.5, 6), (0.85, 9))))
    grammar = min(grammar_band(m, speech=True), scale(full, ((0.1, 3), (0.5, 6), (0.85, 9))))
    parts = {k: max(1.0, min(9.0, int(v * 2 + 1e-9) / 2)) for k, v in zip(names, (fluency, cohesion, lexical, grammar))}
    notes = []
    if full < 0.7:
        notes.append("Give longer answers. Add a reason and an example each time.")
    if speed < 105:
        notes.append(f"You spoke {round(speed)} words a minute. Try to reach 120.")
    if speed > 190:
        notes.append("You spoke very fast. Slow down a little.")
    if pauses:
        notes.append(f"You stopped for a long time {pauses} time{'s' if pauses > 1 else ''}. Keep talking.")
    if fillers + repeats > 6:
        notes.append("Try not to repeat words or say um and er.")
    empty = sum(n < 3 for _, n in said)
    if empty:
        notes.append(f"{empty} question{'s' if empty > 1 else ''} had no answer.")
    if links < 9:
        notes.append("Use more linking words, such as because, however, for example.")
    notes += m["problems"][:4]
    if m["variety"] < 1.6:
        parts = {k: min(v, 3.0) for k, v in parts.items()}
        notes.insert(0, "The same words came again and again.")
    # Counting words and links gives most speakers one band too much, so it is brought down here.
    # The judge then holds down a talk with weak English.
    level = judge.band(re.sub(r"[^a-z0-9' ]+", " ", every.lower()), m, "speech") or 1
    raw = max(0.5, min(scale(sum(parts.values()) / 4, SPOKEN_LEVEL), scale(level, SPOKEN_LIMIT)))
    parts = shifted(parts, raw)
    return {"band": int(raw * 2) / 2, "raw": round(raw, 2), "parts": parts, "camera": [0, camera], "heard": heard_clearly(answers), "speed": round(speed), "notes": notes[:9], "next": next_step(parts, True), "transcript": transcript}


# ---------------------------------------------------------------- one door for the website

def score(section, test_id, answers, part=None, number=None):
    answers = answers if isinstance(answers, dict) else {}
    if section == "listening":
        return score_listening(test_id, part, answers)
    if section == "reading":
        return score_reading(test_id, answers)
    if section == "writing":
        return score_writing(writing_ids(number) if number else load_test(test_id)["writing"], answers)
    return score_speaking(load_test(test_id)["speaking"], answers)


def overall(bands):
    return round_band(sum(bands) / len(bands))
