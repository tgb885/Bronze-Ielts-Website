"""Builds data/dictionary.db from WordNet 3.1 (English) and MinhasKamal/BengaliDictionary (Bengali)."""
import csv, glob, os, re, sqlite3, sys
WN, EXC, BN, OUT = sys.argv[1:5]
POS = {"noun": "noun", "verb": "verb", "adj": "adj", "adv": "adverb"}
if os.path.exists(OUT): os.remove(OUT)
db = sqlite3.connect(OUT)
db.executescript("""CREATE TABLE senses(word TEXT, pos TEXT, n INTEGER, uses INTEGER, gloss INTEGER) ;
CREATE TABLE glosses(id INTEGER PRIMARY KEY, mean TEXT, examples TEXT, names TEXT);
CREATE TABLE odd(form TEXT, pos TEXT, base TEXT); CREATE TABLE bangla(word TEXT PRIMARY KEY, mean TEXT);""")
tags = {}                                                   # how often each meaning was seen in real texts
for line in open(f"{WN}/index.sense", encoding="latin-1"):
    key, off, _, n = line.split(); lemma, rest = key.split("%")
    tags[lemma.replace("_", " "), {"1": "noun", "2": "verb", "3": "adj", "4": "adverb", "5": "adj"}[rest[0]], off] = int(n)
gid = 0
for f, pos in POS.items():
    where, proper = {}, set()
    for line in open(f"{WN}/data.{f}", encoding="latin-1"):
        if line.startswith("  "): continue
        left, gloss = line.rstrip("\n").split(" | ", 1)
        p = left.split(" "); names = [re.sub(r"\((a|p|ip)\)$", "", p[4 + 2 * i]).replace("_", " ") for i in range(int(p[3], 16))]
        if f == "noun" and " @i " in left: continue             # names of people and places
        parts = re.findall(r'"([^"]+)"', gloss); mean = re.sub(r';?\s*"[^"]*"[^;]*', "", gloss).strip(" ;")
        gid += 1; where[p[0]] = gid
        db.execute("INSERT INTO glosses VALUES(?,?,?,?)", (gid, mean[:400], "|".join(x.strip() for x in parts[:3]), "|".join(names[:6])))
    for line in open(f"{WN}/index.{f}", encoding="latin-1"):
        if line.startswith("  "): continue
        p = line.split(); n = int(p[2]); offs = p[-n:]; lemma = p[0].replace('_', ' ')
        k = 0
        for o in offs:
            if o in where and k < 5:
                k += 1; db.execute("INSERT INTO senses VALUES(?,?,?,?,?)", (lemma, pos, k, tags.get((lemma, pos, o), 0), where[o]))
    for line in open(glob.glob(f"{EXC}/**/{f}.exc", recursive=True)[0]):
        p = line.replace("_", " ").split(); 
        if len(p) == 2: db.execute("INSERT INTO odd VALUES(?,?,?)", (p[0], pos, p[1]))
bn = {}
def clean(t):
    t = re.sub(r"\s*\((?:N|V|Adj|Adv|Pron|Prep|Conj|Int|Interj)\.?\)", "", t)
    out = []
    for x in re.split(r"[,;]\s*", t):
        x = x.strip()
        if x and re.search("[\u0980-\u09ff]", x) and x not in out: out.append(x)
    return ", ".join(out[:4])[:120]
for name in ("BengaliDictionary_36.csv", "BengaliDictionary_93.csv"):
    for r in csv.reader(open(f"{BN}/{name}", encoding="utf-8-sig")):
        if len(r) < 2: continue
        w = r[0].strip().lower(); m = clean(r[1])
        if m and re.fullmatch(r"[a-z][a-z' -]{0,40}", w): bn.setdefault(w, []).append(m)
for w, m in bn.items(): db.execute("INSERT INTO bangla VALUES(?,?)", (w, m[0]))      # the smaller list is the better one
db.executescript("CREATE INDEX s ON senses(word); CREATE INDEX o ON odd(form); CREATE INDEX b ON odd(base);")
db.commit(); db.execute("VACUUM"); db.close()
