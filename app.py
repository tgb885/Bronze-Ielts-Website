"""Bronze Ielts - accounts, email OTP and the preparatory exam."""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from datetime import date
from functools import wraps
from pathlib import Path

from dotenv import load_dotenv
from flask import (Flask, Response, abort, after_this_request, flash, g, jsonify, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import alumni
import engine
import mocks
import vocab
from countries import COUNTRIES
from mailer import send_email

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

SITE_NAME = "Bronze Ielts"
SLOGAN = "When you're tired, remember your dream"
SITE_URL = os.environ.get("SITE_URL", "https://bronzeielts.pythonanywhere.com")      # for Google

OTP_SECONDS = 5 * 60      # how long a code works
OTP_TRIES = 5             # wrong guesses allowed per code
OTP_WAIT = 60             # seconds between two codes
OTP_PER_HOUR = 5          # codes per email per hour
ROLES = ("candidate", "alumni")
# This account looks at the certificates and the reports. The email is confirmed with an OTP, so nobody else can use it.
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", os.environ.get("MAIL_USER", "")).lower()
LOGIN_FAILS = 10          # failed sign-ins allowed in 15 minutes
# Titles that are not really a first name, so "Md. Karim" becomes karim
TITLES = {"md", "md.", "mst", "mst.", "mr", "mr.", "mrs", "mrs.", "ms", "ms."}


def load_secret():
    """Use SECRET_KEY from .env, or create one the first time the app runs."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = BASE / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip()


app = Flask(__name__)


@app.url_defaults
def newest_file(endpoint, values):
    """Adds the time of the last change to every static address, so browsers never show an old copy after an update."""
    if endpoint == "static" and "filename" in values:
        try:
            values["v"] = int(os.path.getmtime(os.path.join(app.static_folder, values["filename"])))
        except OSError:
            pass


app.json.sort_keys = False      # keep results in the order we give them
app.config.update(
    SECRET_KEY=load_secret(),
    DATABASE=os.environ.get("DATABASE", str(BASE / "bronze.db")),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=7_000_000,       # the file of a certificate is the biggest thing we take
    SESSION_COOKIE_SECURE=os.environ.get("HTTPS_ONLY") == "1",
)

# ---------------------------------------------------------------- database

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    username TEXT NOT NULL UNIQUE,
    dob TEXT NOT NULL,
    country TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    password_version INTEGER NOT NULL DEFAULT 1
);
-- The username can never be changed, not even by a bug in our own code.
CREATE TRIGGER IF NOT EXISTS username_is_fixed
BEFORE UPDATE OF username ON users WHEN NEW.username <> OLD.username
BEGIN SELECT RAISE(ABORT, 'username cannot be changed'); END;
-- One row for each signup or reset that is waiting for its OTP.
CREATE TABLE IF NOT EXISTS challenges (
    id TEXT PRIMARY KEY,
    purpose TEXT NOT NULL,
    email TEXT NOT NULL,
    data TEXT NOT NULL,
    otp_hash TEXT NOT NULL,
    expires REAL NOT NULL,
    tries INTEGER NOT NULL DEFAULT 0
);
-- Used to limit OTP emails and failed sign-ins.
CREATE TABLE IF NOT EXISTS events (kind TEXT, who TEXT, at REAL);
-- The Customization page.
CREATE TABLE IF NOT EXISTS settings (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    goal REAL NOT NULL,
    style TEXT NOT NULL
);
-- One row for each exam section a candidate starts.
CREATE TABLE IF NOT EXISTS tests (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    section TEXT NOT NULL,
    items TEXT NOT NULL,
    score REAL,
    band REAL,
    finished REAL
);
""" + mocks.SCHEMA + alumni.SCHEMA + vocab.SCHEMA


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error):
    if "db" in g:
        g.pop("db").close()


def init_db():
    with app.app_context():
        db().executescript(SCHEMA)
        alumni.prepare(db())


def count_events(kind, who, seconds):
    return db().execute("SELECT COUNT(*) FROM events WHERE kind=? AND who=? AND at>?",
                        (kind, who, time.time() - seconds)).fetchone()[0]


def add_event(kind, who):
    db().execute("DELETE FROM events WHERE at<?", (time.time() - 3600,))
    db().execute("INSERT INTO events VALUES (?,?,?)", (kind, who, time.time()))
    db().commit()

# ---------------------------------------------------------------- helpers


@app.before_request
def check_csrf():
    """Only accept forms that came from our own pages."""
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and not hmac.compare_digest(
            session["csrf"].encode(),
            (request.headers.get("X-CSRF") or request.form.get("csrf", "")).encode()):
        abort(400, "This form has expired. Go back, refresh the page and try again.")


@app.context_processor
def template_values():
    return {"site_name": SITE_NAME, "slogan": SLOGAN, "csrf": session.get("csrf", "")}


def current_user():
    user = db().execute("SELECT * FROM users WHERE id=?", (session.get("user_id"),)).fetchone()
    # A password reset raises password_version, which signs out old sessions.
    if user and user["password_version"] == session.get("password_version"):
        return user
    return None


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        g.user = current_user()
        if not g.user:
            return redirect(url_for("signin"))
        return view(*args, **kwargs)
    return wrapper


def first_name(name):
    """Md. Karim Rahman -> karim"""
    words = name.lower().split()
    while len(words) > 1 and words[0] in TITLES:
        words.pop(0)
    return re.sub(r"[^a-z]", "", words[0]) if words else ""


def is_admin(user):
    return bool(ADMIN_EMAIL) and user["email"] == ADMIN_EMAIL


def username_base(name, dob):
    """Karim Rahman, 2004-01-01 -> karim2004"""
    first = first_name(name)
    return f"{first}{dob[:4]}" if first else ""


def create_user(d):
    """Save the user. If karim2004 is taken, use karim2004_2, _3 and so on."""
    base = username_base(d["name"], d["dob"])
    number = 1
    while True:
        username = base if number == 1 else f"{base}_{number}"
        try:
            db().execute(
                "INSERT INTO users (name,email,username,dob,country,password_hash,role)"
                " VALUES (?,?,?,?,?,?,?)",
                (d["name"], d["email"], username, d["dob"], d["country"], d["password_hash"], d.get("role", "candidate")))
            return username
        except sqlite3.IntegrityError:
            if db().execute("SELECT 1 FROM users WHERE email=?", (d["email"],)).fetchone():
                return None
            number += 1


def password_error(password, confirm):
    if not 8 <= len(password) <= 128:
        return "Password must be 8 to 128 characters."
    if password != confirm:
        return "The two passwords do not match."
    return None

# ---------------------------------------------------------------- OTP


def hash_otp(challenge_id, otp):
    key = app.config["SECRET_KEY"].encode()
    return hmac.new(key, f"{challenge_id}:{otp}".encode(), hashlib.sha256).hexdigest()


def otp_limit_error(email):
    if count_events("otp", email, OTP_WAIT):
        return "Please wait one minute before asking for another code."
    if count_events("otp", email, 3600) >= OTP_PER_HOUR:
        return "Too many codes requested. Please try again in one hour."
    return None


def start_challenge(purpose, email, data):
    challenge_id = secrets.token_urlsafe(24)
    db().execute("DELETE FROM challenges WHERE expires<?", (time.time() - 3600,))
    db().execute("INSERT INTO challenges (id,purpose,email,data,otp_hash,expires)"
                 " VALUES (?,?,?,?,'',0)", (challenge_id, purpose, email, json.dumps(data)))
    db().commit()
    session["challenge"] = challenge_id
    session.pop("reset_ok", None)
    return issue_otp(challenge_id, purpose, email)


def issue_otp(challenge_id, purpose, email):
    """Create a new code and email it. Returns False if the email failed."""
    add_event("otp", email)
    otp = f"{secrets.randbelow(1_000_000):06d}"
    db().execute("UPDATE challenges SET otp_hash=?, expires=?, tries=0 WHERE id=?",
                 (hash_otp(challenge_id, otp), time.time() + OTP_SECONDS, challenge_id))
    db().commit()

    has_account = db().execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone()
    code_text = (f"Your {SITE_NAME} code is {otp}\n\nIt works for 5 minutes. "
                 "Do not share it with anyone.\nIf you did not ask for this, ignore this email.")
    if purpose == "signup":
        text = code_text if not has_account else (
            f"Someone tried to sign up to {SITE_NAME} with this email, but you already have "
            "an account.\nSign in, or use Forgot password if you need a new password.")
        return deliver(email, text)
    # Reset: the page looks the same whether or not the account exists, so
    # nobody can use it to find out who is registered.
    if has_account:
        deliver_later(email, code_text)
    return True


def deliver_later(email, text):
    """Sends the email after the page is with the user, so nobody waits for it."""
    @after_this_request
    def add(response):
        response.call_on_close(lambda: deliver(email, text))
        return response


def deliver(email, text):
    try:
        send_email(email, f"{SITE_NAME} account", text)
        return True
    except Exception:
        app.logger.exception("Could not send email")
        return False


def get_challenge():
    return db().execute("SELECT * FROM challenges WHERE id=?",
                        (session.get("challenge"),)).fetchone()


def otp_is_correct(challenge, otp):
    # Count the try first, so parallel guesses cannot pass the limit.
    counted = db().execute(
        "UPDATE challenges SET tries=tries+1 WHERE id=? AND tries<? AND expires>?",
        (challenge["id"], OTP_TRIES, time.time())).rowcount
    db().commit()
    fresh = db().execute("SELECT otp_hash FROM challenges WHERE id=?",
                         (challenge["id"],)).fetchone()
    return bool(counted and fresh and hmac.compare_digest(
        fresh["otp_hash"], hash_otp(challenge["id"], otp)))


def finish_challenge(challenge):
    """Delete it so it works once. False if another request already used it."""
    used = db().execute("DELETE FROM challenges WHERE id=?", (challenge["id"],)).rowcount
    session.pop("challenge", None)
    session.pop("reset_ok", None)
    return used == 1

# ---------------------------------------------------------------- pages


@app.route("/")
def home():
    """The website for a signed-in user, and a page that everyone (and Google) can read for the others."""
    g.user = current_user()
    if g.user:
        return render_template("main.html", user=g.user, admin=is_admin(g.user), countries=COUNTRIES)
    return render_template("landing.html", site_url=SITE_URL, google_code=os.environ.get("GOOGLE_CODE", ""))


@app.route("/robots.txt")
def robots():
    return Response(f"User-agent: *\nDisallow: /api/\n\nSitemap: {SITE_URL}/sitemap.xml\n", mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap():
    pages = "".join(f"<url><loc>{SITE_URL}{url_for(name)}</loc></url>" for name in ("home", "signup"))
    return Response(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{pages}</urlset>\n',
                    mimetype="application/xml")


# ---------------------------------------------------------------- exam
# static/main.js calls these with JSON and draws the pages.

STYLES = ("answers", "reasons", "try")


def user_state():
    row = db().execute("SELECT goal, style FROM settings WHERE user_id=?", (g.user["id"],)).fetchone()
    state = dict(row) if row else {"goal": None, "style": "reasons"}
    rows = db().execute("SELECT section, band, score, finished FROM tests WHERE user_id=? AND finished IS NOT NULL"
                        " ORDER BY id", (g.user["id"],)).fetchall()
    state["results"] = {r["section"]: {"band": r["band"], "score": r["score"]} for r in rows}    # the newest of each
    state["tests"] = [{"at": r["finished"], "section": r["section"], "band": r["band"]} for r in rows[-200:]]
    bands = [r["band"] for r in state["results"].values()]
    state["overall"] = engine.overall(bands) if len(bands) == 4 else None
    state["mocks"] = mocks.state(db(), g.user["id"], state["overall"])
    state["news"] = alumni.news(db(), g.user)
    return state


@app.post("/api/<action>")
def api(action):
    g.user = current_user()
    if not g.user:
        return jsonify(error="Please sign in again."), 401
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="Bad request."), 400
    me = g.user["id"]

    if action == "settings":
        try:
            goal = float(body.get("goal"))
        except (TypeError, ValueError):
            goal = 0
        if goal * 2 != int(goal * 2) or not 2 <= goal <= 9 or body.get("style") not in STYLES:
            return jsonify(error="Choose your goal and how you like to understand."), 400
        db().execute("INSERT INTO settings VALUES (?,?,?) ON CONFLICT(user_id)"
                     " DO UPDATE SET goal=excluded.goal, style=excluded.style", (me, goal, body["style"]))
        db().commit()

    elif action == "start":
        section = body.get("section")
        if section not in engine.SECTIONS:
            return jsonify(error="Unknown section."), 400
        old = db().execute("SELECT items FROM tests WHERE user_id=? AND section=?", (me, section))
        ids = engine.new_task(section, [i for row in old for i in json.loads(row["items"])])
        test = db().execute("INSERT INTO tests (user_id, section, items) VALUES (?,?,?)",
                            (me, section, json.dumps(ids))).lastrowid
        db().commit()
        return jsonify(test=test, task=engine.public(section, ids))

    elif action == "submit":
        row = db().execute("SELECT * FROM tests WHERE id=? AND user_id=? AND finished IS NULL",
                           (body.get("test") if isinstance(body.get("test"), int) else 0, me)).fetchone()
        if not row:
            return jsonify(error="This test is already finished. Please start a new one."), 409
        result = engine.score(row["section"], json.loads(row["items"]), body.get("answers"))
        db().execute("UPDATE tests SET score=?, band=?, finished=? WHERE id=?",
                     (result["score"], result["band"], time.time(), row["id"]))
        db().commit()
        return jsonify(result=result, state=user_state())

    elif action.startswith("mock_"):
        try:
            if action == "mock_start":
                return jsonify(mocks.start(db(), me, user_state()["overall"], body))
            if action == "mock_open":
                row = mocks.practising(db(), me) if body.get("practice") else mocks.running(db(), me)
                return jsonify(mocks.task(row) if row else None)
            if action == "mock_save":
                mocks.save(db(), me, body)
                return jsonify(ok=True)
            if action == "mock_submit":
                reply = mocks.submit(db(), me, body)
                return jsonify(**reply, **({"state": user_state()} if "result" in reply else {}))
            if action == "mock_view":
                return jsonify(mocks.view(db(), me, body.get("id")))
        except mocks.Refused as reason:
            return jsonify(error=str(reason)), 409
        return jsonify(error="Not found."), 404

    elif action.startswith("alumni_"):
        try:
            return alumni_api(action[7:], body)
        except alumni.Refused as reason:
            return jsonify(error=str(reason)), 409

    elif action.startswith("words_"):
        try:
            if action == "words_menu":
                return jsonify(vocab.menu(db(), me))
            if action == "words_list":
                return jsonify(vocab.one_list(db(), me, body.get("key")))
            if action == "words_check":
                return jsonify(vocab.check(db(), me, body))
            if action == "words_look":
                return jsonify(vocab.look_up(body.get("word") or ""))
            if action == "words_add":
                return jsonify(vocab.add(db(), me, body))
            if action == "words_remove":
                vocab.remove(db(), me, body.get("word"))
                return jsonify(ok=True)
        except vocab.Refused as reason:
            return jsonify(error=str(reason)), 409
        return jsonify(error="Not found."), 404

    elif action != "state":
        return jsonify(error="Not found."), 404
    return jsonify(user_state())


def tell(user, line):
    """One short email, so people know that somebody is waiting. The message itself is only on the website."""
    if alumni.may_email(db(), user["id"]):
        deliver_later(user["email"], f"{line}\n\nSign in to read it: {SITE_URL}/\n\nWe send this email at most once in six hours.")


def alumni_api(action, body):
    me, who = g.user, first_name(g.user["name"]).title()
    if action == "news":
        return jsonify(alumni.news(db(), me))
    if action == "chats":
        return jsonify(chats=alumni.chats(db(), me), calls=alumni.calls(db(), me))
    if action == "chat":
        return jsonify(alumni.chat(db(), me, body))
    if action == "send":
        tell(alumni.send(db(), me, body), f"{who} sent you a message on {SITE_NAME}.")
        return jsonify(alumni.chat(db(), me, body))
    if action == "block":
        alumni.block(db(), me, body)
        return jsonify(alumni.chat(db(), me, body))
    if action == "report":
        alumni.report(db(), me, body)
        return jsonify(alumni.chat(db(), me, body))

    if me["role"] == "alumni":
        if action == "mine":
            return jsonify(alumni.mine(db(), me))
        if action == "save":
            return jsonify(alumni.save(db(), me, body))
        if action == "photo":
            return jsonify(alumni.save_photo(db(), me, body))
        if action == "certificate":
            if count_events("certificate", str(me["id"]), 3600) >= 6:
                raise alumni.Refused("You tried many times. Please wait one hour.")
            add_event("certificate", str(me["id"]))
            return jsonify(alumni.send_certificate(db(), me, body, app.config["SECRET_KEY"]))
        if action == "answer":
            tell(alumni.answer_call(db(), me, body), f"{who} answered your question about a call on {SITE_NAME}.")
            return jsonify(calls=alumni.calls(db(), me))
    else:
        if action == "list":
            return jsonify(alumni=alumni.listed(db()), adult=alumni.age(me["dob"]) >= alumni.ADULT)
        if action == "profile":
            return jsonify({**alumni.public_profile(db(), body.get("id")), "adult": alumni.age(me["dob"]) >= alumni.ADULT})
        if action == "call":
            tell(alumni.ask_call(db(), me, body), f"{who} asks for a call on {SITE_NAME}.")
            return jsonify(alumni.chat(db(), me, body))
        if action == "finish":
            alumni.finish(db(), me, body)
            return jsonify(alumni.chat(db(), me, body))

    if is_admin(me):
        if action == "waiting":
            return jsonify(alumni.waiting(db()))
        if action == "decide":
            user = db().execute("SELECT * FROM users WHERE id=?", (alumni.decide(db(), body),)).fetchone()
            deliver_later(user["email"], f"There is news about your alumni profile on {SITE_NAME}.\n\nSign in to read it: {SITE_URL}/")
            return jsonify(alumni.waiting(db()))
        if action == "report_done":
            alumni.report_done(db(), body)
            return jsonify(alumni.waiting(db()))
    return jsonify(error="Not found."), 404


@app.get("/photo/<int:user_id>")
@login_required
def photo(user_id):
    row = db().execute("SELECT * FROM alumni WHERE user_id=?", (user_id,)).fetchone()
    if not row or not row["photo"] or not (alumni.is_public(row) or user_id == g.user["id"] or db().execute(
            "SELECT 1 FROM messages WHERE alumni=? AND candidate=?", (user_id, g.user["id"])).fetchone()):
        abort(404)
    return Response(row["photo"], mimetype="image/jpeg", headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=86400"})


@app.get("/certificate/<int:user_id>")
@login_required
def certificate(user_id):
    row = db().execute("SELECT picture FROM alumni WHERE user_id=?", (user_id,)).fetchone()
    if not is_admin(g.user) or not row or not row["picture"]:
        abort(404)
    return Response(row["picture"], mimetype="image/jpeg", headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})


DUMMY_HASH = generate_password_hash("not-a-real-password")


@app.route("/signin", methods=["GET", "POST"])
def signin():
    if request.method == "GET":
        if current_user():
            return redirect(url_for("home"))
        return render_template("signin.html", login=session.pop("new_username", ""))

    login = request.form.get("login", "").strip().lower()
    if count_events("login", login, 900) >= LOGIN_FAILS:
        flash("Too many failed attempts. Please try again in 15 minutes.", "error")
        return render_template("signin.html", login=login), 429
    user = db().execute("SELECT * FROM users WHERE email=? OR username=?",
                        (login, login)).fetchone()
    # Always check a hash, so a missing account takes the same time.
    ok = check_password_hash(user["password_hash"] if user else DUMMY_HASH,
                             request.form.get("password", ""))
    if not (user and ok):
        add_event("login", login)
        flash("Wrong email, username or password.", "error")
        return render_template("signin.html", login=login), 401
    session.clear()
    session["user_id"] = user["id"]
    session["password_version"] = user["password_version"]
    return redirect(url_for("home"))


@app.post("/signout")
def signout():
    session.clear()
    return redirect(url_for("signin"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    form = request.form
    role = form.get("role") or request.args.get("as")
    role = role if role in ROLES else "candidate"
    page = lambda: render_template("signup.html", form=form, countries=COUNTRIES, role=role,
                                   today=date.today().isoformat(), titles=sorted(TITLES))
    if request.method == "GET":
        return page()

    name = " ".join(form.get("name", "").split())
    email = form.get("email", "").strip().lower()
    password = form.get("password", "")
    try:
        dob = date.fromisoformat(form.get("dob", ""))
        dob_ok = date(1900, 1, 1) <= dob < date.today()
    except ValueError:
        dob_ok = False

    error = None
    if not re.fullmatch(r"[A-Za-z][A-Za-z .'\-]{1,79}", name):
        error = "Write your name in English letters."
    elif not dob_ok:
        error = "Select your date of birth."
    elif role == "alumni" and alumni.age(dob.isoformat()) < alumni.ADULT:
        error = "An alumni must be 18 or older."
    elif not username_base(name, dob.isoformat()):
        error = "Write your first name in English letters."
    elif form.get("country") not in COUNTRIES:
        error = "Select your country."
    elif len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        error = "Enter a valid email address."
    else:
        error = password_error(password, form.get("confirm", "")) or otp_limit_error(email)
    if error:
        flash(error, "error")
        return page(), 400

    sent = start_challenge("signup", email, {
        "name": name, "email": email, "dob": dob.isoformat(),
        "country": form["country"], "role": role, "password_hash": generate_password_hash(password)})
    if not sent:
        flash("We could not send the email. Check the address and try again in a minute.", "error")
        return page(), 502
    return redirect(url_for("verify"))


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "GET":
        return render_template("forgot.html")
    email = request.form.get("email", "").strip().lower()
    error = otp_limit_error(email) if "@" in email else "Enter your email address."
    if error:
        flash(error, "error")
        return render_template("forgot.html", email=email), 400
    start_challenge("reset", email, {})
    return redirect(url_for("verify"))


def verify_page(challenge):
    return render_template("verify.html", challenge=challenge, first=first_name(json.loads(challenge["data"]).get("name", "")))


@app.route("/verify", methods=["GET", "POST"])
def verify():
    challenge = get_challenge()
    if not challenge:
        return redirect(url_for("signin"))
    if request.method == "GET":
        return verify_page(challenge)

    otp = re.sub(r"\s", "", request.form.get("otp", ""))
    if not otp_is_correct(challenge, otp):
        flash("Wrong or expired code. Check it, or ask for a new one.", "error")
        return verify_page(challenge), 400

    if challenge["purpose"] == "reset":
        session["reset_ok"] = challenge["id"]
        return redirect(url_for("reset"))

    if not finish_challenge(challenge):
        return redirect(url_for("signin"))
    username = create_user(json.loads(challenge["data"]))
    db().commit()
    if username:
        session["new_username"] = username
        flash(f"Account confirmed. Your username is {username}. Please sign in.", "ok")
    else:
        flash("This email already has an account. Please sign in.", "error")
    return redirect(url_for("signin"))


@app.post("/resend")
def resend():
    challenge = get_challenge()
    if not challenge:
        return redirect(url_for("signin"))
    error = otp_limit_error(challenge["email"])
    if not error and not issue_otp(challenge["id"], challenge["purpose"], challenge["email"]):
        error = "We could not send the email. Please try again in a minute."
    flash(error or "A new code is on its way.", "error" if error else "ok")
    return redirect(url_for("verify"))


@app.route("/reset", methods=["GET", "POST"])
def reset():
    challenge = get_challenge()
    # The new password must be saved within 10 minutes of the code expiring.
    if (not challenge or session.get("reset_ok") != challenge["id"]
            or time.time() > challenge["expires"] + 600):
        return redirect(url_for("forgot"))
    if request.method == "GET":
        return render_template("reset.html")
    password = request.form.get("password", "")
    error = password_error(password, request.form.get("confirm", ""))
    if error:
        flash(error, "error")
        return render_template("reset.html"), 400
    if finish_challenge(challenge):
        db().execute("UPDATE users SET password_hash=?, password_version=password_version+1"
                     " WHERE email=?", (generate_password_hash(password), challenge["email"]))
        db().commit()
        flash("Password changed. Please sign in.", "ok")
    return redirect(url_for("signin"))


init_db()

if __name__ == "__main__":
    app.run(port=5000)
