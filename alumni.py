"""Alumni: people who finished IELTS and help the new candidates. Profiles, certificates, messages, calls and points."""
import base64
import binascii
import hashlib
import hmac
import re
import sqlite3
import time
from datetime import date

import engine
from countries import COUNTRIES

POINTS = 75                     # for each finished counselling
POINTS_FOR_ONE_TAKA = 12        # so 75 points are 6.25 BDT
PUBLISH_AT = 80                 # the profile must be this complete, in percent
ADULT = 18
DAY = 24 * 3600
MESSAGE_LENGTH, MESSAGES_PER_HOUR, CALLS_PER_DAY = 1000, 60, 5
NOTICE_WAIT, NOTICES_PER_DAY = 6 * 3600, 80         # the free email plan sends 300 a day, and the OTP needs them too
PHOTO_BYTES, CERTIFICATE_BYTES = 200_000, 1_200_000
SKILLS = ("listening", "reading", "writing", "speaking")
TIMES = ("morning", "evening", "night")

SCHEMA = """
CREATE TABLE IF NOT EXISTS alumni (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    phone TEXT NOT NULL DEFAULT '', study_country TEXT NOT NULL DEFAULT '', university TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL DEFAULT '', hours TEXT NOT NULL DEFAULT '', times TEXT NOT NULL DEFAULT '',
    focus TEXT NOT NULL DEFAULT '', challenge TEXT NOT NULL DEFAULT '', wrong TEXT NOT NULL DEFAULT '',
    start TEXT NOT NULL DEFAULT '', extra TEXT NOT NULL DEFAULT '',
    photo BLOB, photo_at REAL,
    -- The certificate. The picture and the number are deleted as soon as the owner of the website decides.
    status TEXT NOT NULL DEFAULT 'none', reason TEXT NOT NULL DEFAULT '', sent REAL,
    listening REAL, reading REAL, writing REAL, speaking REAL, overall REAL,
    test_date TEXT, number TEXT, number_hash TEXT UNIQUE, picture BLOB
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, alumni INTEGER NOT NULL REFERENCES users(id), candidate INTEGER NOT NULL REFERENCES users(id),
    sender INTEGER NOT NULL, text TEXT NOT NULL, at REAL NOT NULL, seen INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS messages_pair ON messages (alumni, candidate, id);
CREATE INDEX IF NOT EXISTS messages_candidate ON messages (candidate);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY, alumni INTEGER NOT NULL REFERENCES users(id), candidate INTEGER NOT NULL REFERENCES users(id),
    note TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'asked', at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS counsellings (
    id INTEGER PRIMARY KEY, alumni INTEGER NOT NULL REFERENCES users(id), candidate INTEGER NOT NULL REFERENCES users(id), at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS blocks (user_id INTEGER NOT NULL, other INTEGER NOT NULL, PRIMARY KEY (user_id, other));
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY, sender INTEGER NOT NULL, alumni INTEGER NOT NULL, candidate INTEGER NOT NULL,
    reason TEXT NOT NULL, at REAL NOT NULL, done INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS notices (user_id INTEGER NOT NULL, at REAL NOT NULL);
"""


class Refused(Exception):
    pass


def prepare(db):
    """Adds the new column to a database that was made before the alumni came."""
    if "role" not in [c[1] for c in db.execute("PRAGMA table_info(users)")]:
        try:
            db.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'candidate'")
        except sqlite3.OperationalError:        # another copy of the website was faster
            pass
    db.commit()


def age(dob, today=None):
    born, today = date.fromisoformat(dob), today or date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def text(body, key, most, lines=False):
    value = str(body.get(key) or "").strip()
    value = re.sub(r"\n{3,}", "\n\n", value.replace("\r", "")) if lines else " ".join(value.split())
    if len(value) > most:
        raise Refused(f"Please write no more than {most} letters.")
    return value


def picture(data, most):
    """The browser makes every picture a small JPEG. Anything else is refused."""
    try:
        raw = base64.b64decode(str(data or "").partition(",")[2], validate=True)
    except (binascii.Error, ValueError):
        raw = b""
    if not (raw.startswith(b"\xff\xd8\xff") and raw.rstrip(b"\0").endswith(b"\xff\xd9")):
        raise Refused("Please choose a JPG or PNG picture.")
    if len(raw) > most:
        raise Refused("This picture is too big.")
    return raw


def one(db, sql, *values):
    return db.execute(sql, values).fetchone()

# ---------------------------------------------------------------- the profile of an alumni


def row_of(db, user_id):
    db.execute("INSERT OR IGNORE INTO alumni (user_id) VALUES (?)", (user_id,))
    return one(db, "SELECT * FROM alumni WHERE user_id=?", user_id)


PARTS = (("photo", "photo"), ("phone", "phone number"), ("study_country", "study abroad country"), ("university", "current university"),
         ("subject", "subject"), ("hours", "counselling hours"), ("times", "best time to study"), ("focus", "where to focus"),
         ("wrong", "the biggest challenge"), ("start", "how to start"))


def complete(a):
    """How complete the profile is, in percent, and what is missing. The additional box is not counted."""
    missing = [name for key, name in PARTS if not a[key]]
    return 100 - 100 * len(missing) // len(PARTS), missing


def is_public(a):
    return a["status"] == "verified" and complete(a)[0] >= PUBLISH_AT


def points(db, user_id):
    n = one(db, "SELECT COUNT(*) FROM counsellings WHERE alumni=?", user_id)[0]
    return {"counsellings": n, "points": n * POINTS, "taka": n * POINTS / POINTS_FOR_ONE_TAKA}


def split(value):
    return value.split(",") if value else []


def card(a, u):
    bands = {s: a[s] for s in SKILLS}
    best = max(SKILLS, key=lambda s: bands[s] or 0)
    return {"id": u["id"], "name": u["name"], "photo": a["photo_at"], "overall": a["overall"], "best": best, "best_band": bands[best],
            "country": a["study_country"], "university": a["university"], "subject": a["subject"]}


def profile(a, u):
    return {**card(a, u), "born": u["dob"][:4], "hours": a["hours"], "bands": {s: a[s] for s in SKILLS}, "times": split(a["times"]),
            "focus": split(a["focus"]), "challenge": a["challenge"], "wrong": a["wrong"], "start": a["start"], "extra": a["extra"]}


def mine(db, me):
    a = row_of(db, me["id"])
    db.commit()
    percent, missing = complete(a)
    return {"percent": percent, "missing": missing, "public": is_public(a), "publish_at": PUBLISH_AT, "status": a["status"], "reason": a["reason"],
            "phone": a["phone"], **profile(a, me), **points(db, me["id"]), "each": POINTS, "each_taka": POINTS / POINTS_FOR_ONE_TAKA}


def save(db, me, body):
    phone = re.sub(r"[ ()\-]", "", text(body, "phone", 30))
    if phone and not re.fullmatch(r"\+?\d{8,15}", phone):
        raise Refused("Write your phone number with numbers only, such as +8801712345678.")
    country, challenge = text(body, "study_country", 80), text(body, "challenge", 20)
    if country and country not in COUNTRIES:
        raise Refused("Select your study abroad country.")
    if challenge and challenge not in SKILLS:
        raise Refused("Select the module that was hard for you.")
    chosen = lambda key, allowed: ",".join(x for x in allowed if x in (body.get(key) if isinstance(body.get(key), list) else []))
    row_of(db, me["id"])
    db.execute("UPDATE alumni SET phone=?, study_country=?, university=?, subject=?, hours=?, times=?, focus=?, challenge=?, wrong=?, start=?, extra=?"
               " WHERE user_id=?", (phone, country, text(body, "university", 120), text(body, "subject", 120), text(body, "hours", 120),
                                    chosen("times", TIMES), chosen("focus", SKILLS), challenge, text(body, "wrong", 1500, True),
                                    text(body, "start", 3000, True), text(body, "extra", 1500, True), me["id"]))
    db.commit()
    return mine(db, me)


def save_photo(db, me, body):
    row_of(db, me["id"])
    db.execute("UPDATE alumni SET photo=?, photo_at=? WHERE user_id=?", (picture(body.get("picture"), PHOTO_BYTES), round(time.time()), me["id"]))
    db.commit()
    return mine(db, me)

# ---------------------------------------------------------------- the certificate
# Only IELTS itself can say that a certificate is real, and only universities and other registered organisations can ask.
# So the program looks for mistakes that a made-up certificate often has, and the owner of the website looks at the picture.


def band(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        value = -1
    if not 0 <= value <= 9 or value * 2 != int(value * 2):
        raise Refused("Choose every band from your certificate.")
    return value


NUMBER = re.compile(r"(\d{2})([A-Z]{2})\d{5,6}([A-Z]{1,4})[A-Z0-9]{3}([AG])")


def look(name, number, test_date, today=None):
    """What a person should look at before saying yes: [[fine, sentence], ...]"""
    m, today = NUMBER.fullmatch(number), today or date.today()
    found = [[bool(m), "The number has the usual form, such as 17GB005952PATR003A." if m else "The number does not have the usual form."]]
    if m:
        year, day = 2000 + int(m[1]), date.fromisoformat(test_date)
        found.append([year == day.year, f"The number says the test was in {year}, and the date is {test_date}."])
        letters = "".join(sorted(set(re.sub(r"[^A-Z]", "", name.upper()))))
        fits = all(c in letters for c in m[3])
        found.append([fits, f"The letters {m[3]} in the number {'fit' if fits else 'do not fit'} the name {name}."])
    if (today - date.fromisoformat(test_date)).days > 730:
        found.append([True, "The test is more than two years old. That is fine for an alumni."])
    return found


def send_certificate(db, me, body, key):
    a = row_of(db, me["id"])
    if a["status"] in ("waiting", "verified"):
        raise Refused("Your certificate is already here.")
    bands = {s: band(body.get(s)) for s in SKILLS}
    overall = band(body.get("overall"))
    right = engine.overall(list(bands.values()))
    if overall != right:
        raise Refused(f"These four bands make an overall band of {right:.1f}, not {overall:.1f}. Please check them again.")
    try:
        day = date.fromisoformat(str(body.get("test_date")))
    except ValueError:
        day = None
    if not day or not date(1995, 1, 1) <= day <= date.today():
        raise Refused("Select the date of your test.")
    number = re.sub(r"[^A-Z0-9]", "", str(body.get("number") or "").upper())
    if not 12 <= len(number) <= 20:
        raise Refused("Write the Test Report Form number. It is at the bottom right of your certificate.")
    image = picture(body.get("picture"), CERTIFICATE_BYTES)
    mark = hmac.new(key.encode(), number.encode(), hashlib.sha256).hexdigest()
    if one(db, "SELECT 1 FROM alumni WHERE number_hash=? AND user_id<>?", mark, me["id"]):
        raise Refused("Another member already uses this certificate.")
    db.execute("UPDATE alumni SET status='waiting', reason='', sent=?, listening=?, reading=?, writing=?, speaking=?, overall=?, test_date=?,"
               " number=?, number_hash=?, picture=? WHERE user_id=?",
               (time.time(), *bands.values(), overall, day.isoformat(), number, mark, image, me["id"]))
    db.commit()
    return mine(db, me)


def waiting(db):
    """For the owner of the website."""
    rows = db.execute("SELECT alumni.*, users.name, users.username, users.dob, users.country FROM alumni JOIN users ON users.id=user_id"
                      " WHERE status='waiting' ORDER BY sent").fetchall()
    names = lambda i: one(db, "SELECT name FROM users WHERE id=?", i)["name"]
    reports = [{"id": r["id"], "at": r["at"], "reason": r["reason"], "from": names(r["sender"]), "alumni": names(r["alumni"]), "candidate": names(r["candidate"]),
                "alumni_id": r["alumni"], "messages": [{"from": names(m["sender"]), "text": m["text"], "at": m["at"]} for m in db.execute(
                    "SELECT * FROM (SELECT * FROM messages WHERE alumni=? AND candidate=? AND at<=? ORDER BY id DESC LIMIT 50) ORDER BY id", (r["alumni"], r["candidate"], r["at"]))]}
               for r in db.execute("SELECT * FROM reports WHERE done=0 ORDER BY id").fetchall()]
    members = [{"id": r["id"], "name": r["name"], "status": r["status"], "public": is_public(r), **points(db, r["id"])} for r in db.execute(
        "SELECT alumni.*, users.id, users.name FROM alumni JOIN users ON users.id=user_id ORDER BY users.name").fetchall()]
    return {"certificates": [{"id": r["user_id"], "name": r["name"], "username": r["username"], "country": r["country"], "born": r["dob"], "sent": r["sent"],
                              "bands": {s: r[s] for s in SKILLS}, "overall": r["overall"], "test_date": r["test_date"], "number": r["number"],
                              "checks": [[True, "The four bands and the overall band fit together."], [True, "No other member uses this certificate."],
                                         *look(r["name"], r["number"], r["test_date"])]} for r in rows],
            "reports": reports, "members": members}


def decide(db, body):
    """Yes, no, or taking a member off the list. The picture and the number are deleted."""
    reason, user_id = text(body, "reason", 300), body.get("id")
    a = one(db, "SELECT status FROM alumni WHERE user_id=?", user_id if isinstance(user_id, int) else 0)
    if not a or a["status"] not in ("waiting", "verified"):
        raise Refused("This is already decided.")
    if body.get("ok") is True:
        db.execute("UPDATE alumni SET status='verified', reason='', number=NULL, picture=NULL WHERE user_id=?", (user_id,))
    else:
        if not reason:
            raise Refused("Write the reason. The alumni will read it.")
        db.execute("UPDATE alumni SET status='refused', reason=?, number=NULL, number_hash=NULL, picture=NULL WHERE user_id=?", (reason, user_id))
    db.commit()
    return user_id


def report_done(db, body):
    db.execute("UPDATE reports SET done=1 WHERE id=?", (body.get("id") if isinstance(body.get("id"), int) else 0,))
    db.commit()

# ---------------------------------------------------------------- for the candidates


def listed(db):
    rows = db.execute("SELECT alumni.*, users.id, users.name, users.dob FROM alumni JOIN users ON users.id=user_id WHERE status='verified'"
                      " ORDER BY overall DESC, users.name").fetchall()
    return [card(r, r) for r in rows if is_public(r)]


def public_profile(db, user_id):
    r = one(db, "SELECT alumni.*, users.id, users.name, users.dob FROM alumni JOIN users ON users.id=user_id WHERE user_id=?",
            user_id if isinstance(user_id, int) else 0)
    if not r or not is_public(r):
        raise Refused("This alumni is not here any more.")
    return profile(r, r)


def pair(db, me, body, new=False):
    """The two people of a chat: (alumni, candidate, the other one)."""
    other = one(db, "SELECT * FROM users WHERE id=?", body.get("with") if isinstance(body.get("with"), int) else 0)
    if not other or (other["role"] == "alumni") == (me["role"] == "alumni"):
        raise Refused("This person is not here any more.")
    a, c = (me, other) if me["role"] == "alumni" else (other, me)
    if age(c["dob"]) < ADULT:
        raise Refused("You can write to the alumni and call them when you are 18. You can read all their guides now.")
    known = one(db, "SELECT 1 FROM messages WHERE alumni=? AND candidate=? UNION SELECT 1 FROM calls WHERE alumni=? AND candidate=?",
                a["id"], c["id"], a["id"], c["id"])
    if not known and (me is a or not is_public(row_of(db, a["id"]))):      # an alumni can only answer
        raise Refused("This person is not here any more.")
    if new and one(db, "SELECT 1 FROM blocks WHERE (user_id=? AND other=?) OR (user_id=? AND other=?)", a["id"], c["id"], c["id"], a["id"]):
        raise Refused("This chat is closed.")
    return a, c, other


def chats(db, me):
    side, other = ("alumni", "candidate") if me["role"] == "alumni" else ("candidate", "alumni")
    rows = db.execute(f"SELECT u.id, u.name, m.text, m.at, m.sender, (SELECT COUNT(*) FROM messages n WHERE n.{side}=? AND n.{other}=u.id AND n.sender<>? AND NOT n.seen) AS fresh,"
                      f" (SELECT photo_at FROM alumni WHERE user_id=u.id) AS photo FROM messages m JOIN users u ON u.id=m.{other}"
                      f" WHERE m.id IN (SELECT MAX(id) FROM messages WHERE {side}=? GROUP BY {other}) ORDER BY m.id DESC LIMIT 200",
                      (me["id"], me["id"], me["id"])).fetchall()
    return [{"id": r["id"], "name": r["name"], "photo": r["photo"], "text": r["text"][:120], "at": r["at"], "mine": r["sender"] == me["id"], "fresh": r["fresh"]} for r in rows]


def calls(db, me):
    side, other = ("alumni", "candidate") if me["role"] == "alumni" else ("candidate", "alumni")
    rows = db.execute(f"SELECT calls.*, u.name, u.id AS other FROM calls JOIN users u ON u.id=calls.{other} WHERE {side}=? ORDER BY calls.id DESC LIMIT 200", (me["id"],)).fetchall()
    return [{"id": r["id"], "with": r["other"], "name": r["name"], "note": r["note"], "status": r["status"], "at": r["at"]} for r in rows]


def chat(db, me, body):
    a, c, other = pair(db, me, body)
    db.execute("UPDATE messages SET seen=1 WHERE alumni=? AND candidate=? AND sender<>? AND NOT seen", (a["id"], c["id"], me["id"]))
    db.commit()
    rows = db.execute("SELECT * FROM (SELECT * FROM messages WHERE alumni=? AND candidate=? ORDER BY id DESC LIMIT 200) ORDER BY id", (a["id"], c["id"])).fetchall()
    call = one(db, "SELECT * FROM calls WHERE alumni=? AND candidate=? ORDER BY id DESC LIMIT 1", a["id"], c["id"])
    row = row_of(db, a["id"])
    db.commit()
    shut = one(db, "SELECT user_id FROM blocks WHERE (user_id=? AND other=?) OR (user_id=? AND other=?)", a["id"], c["id"], c["id"], a["id"])
    return {"id": other["id"], "name": other["name"], "photo": row["photo_at"] if other is a else None,
            "messages": [{"mine": r["sender"] == me["id"], "text": r["text"], "at": r["at"]} for r in rows],
            "call": dict(id=call["id"], note=call["note"], status=call["status"], at=call["at"],
                         phone=row["phone"] if call["status"] == "accepted" and me is c and not shut else "") if call else None,
            "closed": bool(shut), "closed_by_me": bool(shut and shut["user_id"] == me["id"]),
            "can_finish": me is c and not shut and can_finish(db, a, c), "each": POINTS,
            "counsellings": one(db, "SELECT COUNT(*) FROM counsellings WHERE alumni=? AND candidate=?", a["id"], c["id"])[0]}


def send(db, me, body):
    a, c, other = pair(db, me, body, True)
    message = text(body, "text", MESSAGE_LENGTH, True)
    if not message:
        raise Refused("Write a message first.")
    if one(db, "SELECT COUNT(*) FROM messages WHERE sender=? AND at>?", me["id"], time.time() - 3600)[0] >= MESSAGES_PER_HOUR:
        raise Refused("You sent many messages in this hour. Please wait a little.")
    db.execute("INSERT INTO messages (alumni, candidate, sender, text, at) VALUES (?,?,?,?,?)", (a["id"], c["id"], me["id"], message, time.time()))
    db.commit()
    return other


def ask_call(db, me, body):
    a, c, other = pair(db, me, body, True)
    if me is a:
        raise Refused("Only a candidate can ask for a call.")
    if not row_of(db, a["id"])["phone"]:
        raise Refused("This alumni does not take calls. Please send a message.")
    if one(db, "SELECT 1 FROM calls WHERE alumni=? AND candidate=? AND status='asked'", a["id"], c["id"]):
        raise Refused("You already asked. Please wait for the answer.")
    if one(db, "SELECT COUNT(*) FROM calls WHERE candidate=? AND at>?", c["id"], time.time() - DAY)[0] >= CALLS_PER_DAY:
        raise Refused(f"You can ask for {CALLS_PER_DAY} calls a day.")
    note = text(body, "note", 300)
    if not note:
        raise Refused("Write when you are free and what you want to talk about.")
    db.execute("INSERT INTO calls (alumni, candidate, note, at) VALUES (?,?,?,?)", (a["id"], c["id"], note, time.time()))
    db.commit()
    return other


def answer_call(db, me, body):
    row = one(db, "SELECT * FROM calls WHERE id=? AND alumni=? AND status='asked'", body.get("id") if isinstance(body.get("id"), int) else 0, me["id"])
    if not row:
        raise Refused("This call is already answered.")
    _, _, other = pair(db, me, {"with": row["candidate"]}, True)
    db.execute("UPDATE calls SET status=? WHERE id=?", ("accepted" if body.get("ok") is True else "declined", row["id"]))
    db.commit()
    return other


def can_finish(db, a, c):
    """The alumni must have answered (a message or a call), and one candidate can give points to one alumni once a day."""
    last = one(db, "SELECT MAX(at) FROM counsellings WHERE alumni=? AND candidate=?", a["id"], c["id"])[0] or 0
    helped = one(db, "SELECT 1 FROM messages WHERE alumni=? AND candidate=? AND sender=? AND at>? UNION"
                 " SELECT 1 FROM calls WHERE alumni=? AND candidate=? AND status='accepted' AND at>?",
                 a["id"], c["id"], a["id"], last, a["id"], c["id"], last)
    return bool(helped and time.time() - last > DAY)


def finish(db, me, body):
    a, c, _ = pair(db, me, body, True)
    if me is a or not can_finish(db, a, c):
        raise Refused("You can do this once a day, after the alumni answered you.")
    db.execute("INSERT INTO counsellings (alumni, candidate, at) VALUES (?,?,?)", (a["id"], c["id"], time.time()))
    db.commit()


def block(db, me, body):
    _, _, other = pair(db, me, body)
    if body.get("open") is True:
        db.execute("DELETE FROM blocks WHERE user_id=? AND other=?", (me["id"], other["id"]))
    else:
        db.execute("INSERT OR IGNORE INTO blocks VALUES (?,?)", (me["id"], other["id"]))
    db.commit()


def report(db, me, body):
    a, c, other = pair(db, me, body)
    reason = text(body, "reason", 500)
    if not reason:
        raise Refused("Write what happened.")
    db.execute("INSERT INTO reports (sender, alumni, candidate, reason, at) VALUES (?,?,?,?,?)", (me["id"], a["id"], c["id"], reason, time.time()))
    db.execute("INSERT OR IGNORE INTO blocks VALUES (?,?)", (me["id"], other["id"]))
    db.commit()


def news(db, me):
    """How many things wait for this user, for the numbers in the menu."""
    side = "alumni" if me["role"] == "alumni" else "candidate"
    fresh = one(db, f"SELECT COUNT(*) FROM messages WHERE {side}=? AND sender<>? AND NOT seen", me["id"], me["id"])[0]
    asked = one(db, "SELECT COUNT(*) FROM calls WHERE alumni=? AND status='asked'", me["id"])[0] if side == "alumni" else 0
    return {"messages": fresh, "calls": asked}


def may_email(db, user_id):
    """At most one email in six hours for each person."""
    now = time.time()
    db.execute("DELETE FROM notices WHERE at<?", (now - DAY,))
    if one(db, "SELECT 1 FROM notices WHERE user_id=? AND at>?", user_id, now - NOTICE_WAIT) or one(db, "SELECT COUNT(*) FROM notices")[0] >= NOTICES_PER_DAY:
        db.commit()
        return False
    db.execute("INSERT INTO notices VALUES (?,?)", (user_id, now))
    db.commit()
    return True
