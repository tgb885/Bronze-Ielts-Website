"""How strong is the English in a text? A band learned from thousands of essays that already had a band.

It measures 36 things in the text, such as the share of word pairs that good English never uses,
how many different words there are and how the sentences are built. Then small decision trees turn them into a band.
It does not understand the ideas. It is set to be careful: a little too low is better than too high.

data/pairs.npz      words, pairs and threes from good English texts
data/judge.json     the trees and the lines that were learned
"""
import functools
import json
import re
import zlib
from pathlib import Path

import numpy as np

from engine import RANK

DATA = Path(__file__).parent / "data"
TOKEN = re.compile(r"[a-z]+(?:'[a-z]+)?|[.,;:!?]|\d+")
SIMPLE = {"good", "bad", "very", "many", "people", "thing", "things", "lot", "more", "some", "like", "get", "big"}


def tokens(text):
    text = text.lower().replace("’", "'").replace("‘", "'")
    return ["#" if w[0].isdigit() else w for w in TOKEN.findall(text)]


@functools.cache
def tables():
    with np.load(DATA / "pairs.npz") as f:
        return {k: f[k] for k in f.files}


def seen(keys, name):
    """How often each word, pair or three was seen in good English."""
    t = tables()
    table, counts = t[name], t[name + "_n"]
    keys = np.array([zlib.crc32(k.encode()) for k in keys], dtype=np.uint32)
    at = np.searchsorted(table, keys)
    at[at == len(table)] = 0
    return np.where(table[at] == keys, counts[at], 0).astype(np.int64)


def share(what, among):
    return float((what & among).sum() / max(1, among.sum()))


def measure(text, m, part):
    """The 36 numbers. m = marking.language(text)."""
    w = tokens(text)
    a = [x for x in w if x not in ".,;:!?#"]
    b = [x for x in w if x not in ",;:"]
    n = max(1, len(a))
    if len(b) < 4:
        return None
    one, two = seen(b, "one"), seen([f"{x} {y}" for x, y in zip(b, b[1:])], "two")
    three = seen([" ".join(b[i:i + 3]) for i in range(len(b) - 2)], "three")
    low = np.minimum(one[:-1], one[1:])
    kinds, joined = set(a), " " + " ".join(a) + " "
    per = lambda count: count / n * 100
    known = (two[:-1] > 0) & (two[1:] > 0) & (np.minimum(low[:-1], low[1:]) > 500)
    capital = [s for s in m["sentences"] if s]
    return [
        *(share(two == 0, low > limit) for limit in (30, 200, 1000, 4000)),
        float((three == 0).mean()), float((three > 20).mean()), float(((three == 0) & known).mean()),
        min(n, 450), m["spelling"], m["grammar"], m["variety"], m["rare"],
        sum(RANK.get(x, 0) > 5000 for x in kinds) / max(1, len(kinds)), sum(RANK.get(x, 0) > 10000 for x in kinds) / max(1, len(kinds)),
        sum(map(len, a)) / n, sum(len(x) >= 8 for x in a) / n,
        len(m["structures"]), m["complex"], min(45, m["mean"]), min(25, m["spread"]), len(m["links"]) / n ** 0.5 * 16, m["refer"], m["overused"],
        per(w.count(",")), per(sum(x.endswith("ing") for x in a)), per(joined.count(" that ")), per(joined.count(" which ")),
        per(sum(x.endswith("ly") and len(x) > 5 for x in a)), per(sum(x.endswith(("tion", "ment", "ness", "ity", "ance", "ence")) for x in a)),
        per(sum(x in SIMPLE for x in a)), per(sum(x in ("i", "my", "me") for x in a)),
        len([p for p in re.split(r"\n+", text) if len(p.split()) > 5]),
        sum(s[0].isalpha() and not s[0].isupper() for s in capital) / max(1, len(capital)),
        per(joined.count(" the ")), per(joined.count(" a ") + joined.count(" an ")), part,
    ]


@functools.cache
def models():
    return json.loads((DATA / "judge.json").read_text())


def tree(node, x):
    while isinstance(node, list):                       # [which number, limit, left, right]
        node = node[2] if x[node[0]] <= node[1] else node[3]
    return node


def line(x, points):
    if x <= points[0][0]:
        return points[0][1]
    for (a, fa), (b, fb) in zip(points, points[1:]):
        if x <= b:
            return fa + (fb - fa) * (x - a) / (b - a)
    return points[-1][1]


def band(text, m, kind):
    """kind = "part1", "part2", "short" (Home Writing) or "speech". Gives a band with decimals, or None for a few words."""
    x = measure(text, m, 1 if kind == "part1" else 2)
    if x is None:
        return None
    model = models()[kind]
    x = [0 if i in model["skip"] else v for i, v in enumerate(x)]
    trees = sum(tree(t, x) for t in model["trees"])
    straight = model["start"] + sum(c * (v - mean) / size for c, v, mean, size in zip(model["weights"], x, model["means"], model["sizes"]))
    # Words in a mixed order: in real texts, even weak ones, fewer than 2 in 10 common pairs are strange
    order = line(x[1], ((0.22, 9), (0.32, 3), (0.42, 1)) if kind in ("part1", "part2") else ((0.36, 9), (0.46, 3), (0.56, 1)))
    both = 0.65 * trees + 0.35 * max(1, min(9, straight))
    return max(1.0, min(9.0, order, line(both, model["careful"])))
