"""Full mock tests and the Module mock test: starting, saving, time limits, results.

A full mock cannot be stopped. Its clock is on the server, so it also runs while the page is closed.
"""
import json
import time

import marking

SCHEMA = """
-- One row for each full mock, or for one section of a practice set.
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    kind TEXT NOT NULL,              -- 'full' or 'practice'
    test INTEGER NOT NULL,           -- the number of the mock
    section TEXT NOT NULL,           -- the section that is open now, such as 'listening' or 'listening2'
    began REAL NOT NULL,             -- when this section began
    progress TEXT NOT NULL DEFAULT '{}',
    results TEXT NOT NULL DEFAULT '{}',
    band REAL,
    finished REAL
);
CREATE INDEX IF NOT EXISTS attempts_of_user ON attempts (user_id, finished);
"""
ORDER = ("listening", "reading", "writing", "speaking")
NEW_WRITING = 1798867105                                     # 2 January 2027: the ten harder Writing tests came
# Listening and Speaking follow the recordings, so their limits are only a safety net.
LIMITS = {"listening": 50 * 60, "reading": 60 * 60, "writing": 60 * 60, "speaking": 30 * 60}
GRACE = 60
PARTS = tuple(f"listening{n}" for n in (1, 2, 3, 4))


class Refused(Exception):
    """The reason is shown to the candidate."""


def split(section):
    """'listening2' -> ('listening', 2)"""
    return (section[:-1], int(section[-1])) if section in PARTS else (section, None)


def test_id(row):
    return f"{'T' if row['kind'] == 'full' else 'P'}{row['test']:03d}"


def number_of(row):
    """Module Writing has ten tasks of its own."""
    return row["test"] if row["kind"] == "practice" and row["section"] == "writing" else None


def start(db, user, preparatory, body):
    kind, number = body.get("kind"), body.get("test")
    if not isinstance(number, int) or isinstance(number, bool):
        raise Refused("Unknown test.")
    if kind == "full":
        if running(db, user):
            raise Refused("You already have a full mock test open. Finish it first.")
        if not 1 <= number <= open_until(db, user, preparatory):
            raise Refused("This mock test is still locked.")
        section = ORDER[0]
    elif kind == "practice":
        section = body.get("section")
        if section not in ORDER + PARTS or not 1 <= number <= marking.PRACTICE_SETS:
            raise Refused("Unknown test.")
        db.execute("DELETE FROM attempts WHERE user_id=? AND kind='practice' AND finished IS NULL", (user,))
    else:
        raise Refused("Unknown test.")
    row = db.execute("INSERT INTO attempts (user_id, kind, test, section, began) VALUES (?,?,?,?,?)",
                     (user, kind, number, section, time.time())).lastrowid
    db.commit()
    return task(get(db, user, row))


def get(db, user, attempt):
    row = db.execute("SELECT * FROM attempts WHERE id=? AND user_id=?",
                     (attempt if isinstance(attempt, int) else 0, user)).fetchone()
    if not row:
        raise Refused("This test was not found.")
    return row


def task(row):
    """Everything the page needs to show the open section."""
    section, part = split(row["section"])
    progress = json.loads(row["progress"])
    return {"id": row["id"], "kind": row["kind"], "test": row["test"], "section": row["section"],
            "left": max(0, round(LIMITS[section] - (time.time() - row["began"]))),
            "step": progress.get("step", 0), "answers": progress.get("answers", {}), "at": progress.get("at", 0),
            "task": marking.public(section, test_id(row), part, number_of(row))}


def save(db, user, body):
    """Keeps the answers of the open section, so nothing is lost when the page closes."""
    row = get(db, user, body.get("id"))
    answers = body.get("answers")
    progress = json.dumps({"answers": answers if isinstance(answers, dict) else {},
                           "step": body.get("step") if isinstance(body.get("step"), (int, float)) else 0,
                           "at": body.get("at") if isinstance(body.get("at"), (int, float)) else 0})
    if row["finished"] or row["section"] != body.get("section") or len(progress) > 100_000:
        return
    db.execute("UPDATE attempts SET progress=? WHERE id=?", (progress, row["id"]))
    db.commit()


def submit(db, user, body):
    row = get(db, user, body.get("id"))
    if row["finished"] or row["section"] != body.get("section"):
        raise Refused("This part is already finished. Please open the page again.")
    late = time.time() - row["began"] > LIMITS[split(row["section"])[0]] + GRACE
    answers = json.loads(row["progress"]).get("answers", {}) if late else body.get("answers")
    row = mark(db, row, answers, time.time())
    return {"result": view(db, user, row["id"])} if row["finished"] else {"next": task(row)}


def mark(db, row, answers, now):
    """Marks the open section, then opens the next one or finishes the test."""
    section, part = split(row["section"])
    results = json.loads(row["results"])
    results[row["section"]] = marking.score(section, test_id(row), answers, part, number_of(row))
    after = ORDER[ORDER.index(section) + 1:] if row["kind"] == "full" else ()
    if after:
        db.execute("UPDATE attempts SET section=?, began=?, progress='{}', results=? WHERE id=?",
                   (after[0], now, json.dumps(results), row["id"]))
    else:
        band = marking.overall([results[s]["band"] for s in ORDER]) if row["kind"] == "full" else results[row["section"]]["band"]
        db.execute("UPDATE attempts SET band=?, finished=?, progress='{}', results=? WHERE id=?",
                   (band, now, json.dumps(results), row["id"]))
    db.commit()
    return db.execute("SELECT * FROM attempts WHERE id=?", (row["id"],)).fetchone()


def running(db, user):
    """The open full mock, or None. Sections whose time ran out are marked first, with the saved answers."""
    row = db.execute("SELECT * FROM attempts WHERE user_id=? AND kind='full' AND finished IS NULL", (user,)).fetchone()
    while row and not row["finished"]:
        end = row["began"] + LIMITS[row["section"]]
        if time.time() < end + GRACE:
            return row
        row = mark(db, row, json.loads(row["progress"]).get("answers", {}), end)
    return None


def practising(db, user):
    """The open practice set, or None when its time is over. The page asks for it after a refresh."""
    row = db.execute("SELECT * FROM attempts WHERE user_id=? AND kind='practice' AND finished IS NULL ORDER BY id DESC", (user,)).fetchone()
    return row if row and time.time() < row["began"] + LIMITS[split(row["section"])[0]] + GRACE else None


def view(db, user, attempt):
    """A finished test with all its answers."""
    row = get(db, user, attempt)
    if not row["finished"]:
        raise Refused("This test is not finished yet.")
    section, part = split(row["section"])
    heard = marking.scripts(test_id(row), part) if row["kind"] == "full" or section == "listening" else []
    return {"id": row["id"], "kind": row["kind"], "test": row["test"], "at": row["finished"], "band": row["band"],
            "results": json.loads(row["results"]), "scripts": heard}


def finished(db, user):
    return db.execute("SELECT id, kind, test, section, band, finished, results FROM attempts"
                      " WHERE user_id=? AND finished IS NOT NULL ORDER BY finished", (user,)).fetchall()


def open_until(db, user, preparatory, rows=None):
    results = {}
    for r in finished(db, user) if rows is None else rows:
        if r["kind"] == "full":
            results.setdefault(r["test"], []).append({"overall": r["band"], "listening": json.loads(r["results"])["listening"]["band"]})
    return marking.open_until(max(preparatory or 0, 2.5 if results else 0), results)


def state(db, user, preparatory):
    """The mock part of what every page knows about the candidate."""
    now = running(db, user)
    rows = finished(db, user)
    best, sets, history = {}, {}, []
    for r in rows:
        results = json.loads(r["results"])
        if r["kind"] == "full":
            line = {"id": r["id"], "band": r["band"], **{s: results[s]["band"] for s in ORDER}}
            old = best.get(str(r["test"]))
            if not old or line["band"] >= old["band"]:
                best[str(r["test"])] = line
            history.append({"at": r["finished"], "kind": "full", "test": r["test"], "id": r["id"], "band": r["band"],
                            **{s: line[s] for s in ORDER}})
        else:
            result = results[r["section"]]
            if r["section"] != "writing" or r["finished"] > NEW_WRITING:      # older results belong to other questions
                sets.setdefault(r["section"], {})[str(r["test"])] = {"id": r["id"], "band": r["band"], "right": result.get("right"), "of": result.get("of")}
            history.append({"at": r["finished"], "kind": "practice", "test": r["test"], "id": r["id"], "section": r["section"],
                            "band": r["band"], "right": result.get("right"), "of": result.get("of")})
    return {"open": open_until(db, user, preparatory, rows), "best": best, "sets": sets, "history": history[-200:],
            "running": now["test"] if now else None}
