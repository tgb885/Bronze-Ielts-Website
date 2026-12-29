"""Reads an IELTS Test Report Form (PDF, JPG, PNG or Word) and checks that its parts agree with each other.

It works like a careful clerk: it finds the bands, the dates and the numbers on the form and compares them. A made-up form
often has a small contradiction, because the long number at the bottom repeats the year, the country, the candidate number, the
name, the centre and the module. It cannot ask IELTS itself: only registered organisations can do that.
Needs the free programs tesseract and poppler-utils. Both are on PythonAnywhere.
"""
import csv
import difflib
import html
import io
import math
import re
import shutil
import subprocess
import tempfile
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

import engine

Image.MAX_IMAGE_PIXELS = 60_000_000
MOST_BYTES, PREVIEW_BYTES = 5_000_000, 1_200_000
SKILLS = ("listening", "reading", "writing", "speaking")
MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
EDITORS = ("photoshop", "canva", "gimp", "illustrator", "picsart", "pixelmator", "photopea", "snapseed", "pixellab", "coreldraw", "inkscape",
           "affinity", "figma", "pdfescape", "sejda", "smallpdf", "ilovepdf", "foxit phantom", "pdf editor", "word", "powerpoint", "libreoffice")


class Unreadable(Exception):
    """The tool cannot use this file. The text says what to do."""


def run(*command, data=None, seconds=25):
    program = shutil.which(command[0]) or f"/usr/bin/{command[0]}"
    try:
        done = subprocess.run([program, *map(str, command[1:])], input=data, capture_output=True, timeout=seconds, env={"OMP_THREAD_LIMIT": "1", "PATH": "/usr/bin:/bin:/usr/local/bin"})
    except (OSError, subprocess.TimeoutExpired):
        raise Unreadable("The tool could not read this file. Use the PDF from your IELTS account, or a sharp picture.") from None
    return done.stdout

# ---------------------------------------------------------------- from a file to words with their places
# A word is (text, left, top, right, bottom).


def open_picture(data):
    try:
        image = Image.open(io.BytesIO(data), formats=("JPEG", "PNG"))
        made_by = str(image.getexif().get(305, "") or image.info.get("Software", ""))        # 305 is the "Software" field
        image = ImageOps.exif_transpose(image)
        if image.mode in ("RGBA", "LA", "P"):
            image = image.convert("RGBA")
            paper = Image.new("RGBA", image.size, "white")
            paper.alpha_composite(image)
            image = paper
        return image.convert("RGB"), made_by
    except Unreadable:
        raise
    except Exception:
        raise Unreadable("The tool could not open this picture. Try another JPG or PNG.") from None


def open_pdf(data):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "file.pdf"
        path.write_bytes(data)
        info = run("pdfinfo", path).decode("utf-8", "replace")
        pages = int((re.search(r"^Pages:\s+(\d+)", info, re.M) or [0, 0])[1])
        if not pages:
            raise Unreadable("This PDF does not open. It may have a password.")
        made_by = ", ".join(dict.fromkeys(re.findall(r"^(?:Creator|Producer):\s+(.*)$", info, re.M)))
        for page in range(1, min(pages, 3) + 1):
            found = run("pdftotext", "-bbox", "-f", page, "-l", page, path, "-").decode("utf-8", "replace")
            words = [(html.unescape(t).strip(), float(a), float(b), float(c), float(d)) for a, b, c, d, t in
                     re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', found)]
            if page == min(pages, 3) or looks_right(words):
                break
        else:
            page = 1
        if not looks_right(words):
            words, page = [], 1 if pages == 1 else page
        picture = run("pdftoppm", "-r", 200, "-f", page, "-l", page, "-jpeg", "-singlefile", "-scale-to", 2400, path)
        if not picture:
            raise Unreadable("This PDF does not open. Try a JPG picture.")
        return open_picture(picture)[0], made_by, words


def open_word(data):
    """A Word file is a zip. The certificate is the biggest picture in it."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            pictures = [i for i in z.infolist() if re.fullmatch(r"word/media/[^/]+\.(jpe?g|png)", i.filename, re.I) and i.file_size < 15_000_000]
            if not pictures:
                raise Unreadable("There is no picture of a certificate in this document. Put the JPG or the PDF here.")
            return z.read(max(pictures, key=lambda i: i.file_size))
    except (zipfile.BadZipFile, RuntimeError, KeyError):
        raise Unreadable("The tool could not open this document.") from None


def read_words(image, mode):
    """Text recognition. mode 6 reads the page as one block, and 11 finds single words anywhere."""
    out = io.BytesIO()
    image.save(out, "PNG", compress_level=1)
    table = run("tesseract", "stdin", "stdout", "-l", "eng", "--psm", mode, "tsv", data=out.getvalue()).decode("utf-8", "replace")
    words = []
    for r in csv.DictReader(io.StringIO(table), delimiter="\t", quoting=csv.QUOTE_NONE):
        text = (r.get("text") or "").strip()
        if r.get("level") == "5" and text:
            x, y, w, h = (int(r[k]) for k in ("left", "top", "width", "height"))
            words.append((text, x, y, x + w, y + h))
    return words


def prepare(image):
    grey = ImageOps.autocontrast(ImageOps.grayscale(image), cutoff=1)
    wide = 2200 / max(1, min(grey.size)) if min(grey.size) < 1500 else min(1, 2400 / min(grey.size))
    return grey.resize((round(grey.width * min(wide, 3)), round(grey.height * min(wide, 3))), Image.LANCZOS)


def without_frames(page):
    """Even light everywhere, and no long lines. The frames around the answers hide letters from the reader."""
    grey = np.asarray(page, dtype=np.float32)
    light = np.asarray(page.resize((page.width // 8, page.height // 8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(6)).resize(page.size, Image.BILINEAR), dtype=np.float32)
    even = np.clip(grey / np.maximum(light, 1) * 255, 0, 255)
    dark, lines = even < 190, np.zeros(grey.shape, bool)
    for across in (True, False):
        d = dark if across else dark.T
        thick = d.copy()
        thick[1:] |= d[:-1]                                     # a line that climbs one pixel is still one line
        long = max(60, page.width // 28)
        sums = np.cumsum(np.pad(thick, ((0, 0), (1, 0))), axis=1, dtype=np.int32)
        full = sums[:, long:] - sums[:, :-long] >= long * 0.97
        hit = np.zeros(d.shape, np.int32)
        hit[:, :full.shape[1]] += full
        hit[:, long:] -= full[:, :hit.shape[1] - long]
        found = np.cumsum(hit, axis=1) > 0
        found[:-1] |= found[1:]
        lines |= found if across else found.T
    even[lines] = 255
    return Image.fromarray(even.astype(np.uint8))


def looks_right(words):
    text = " ".join(w[0] for w in words).lower()
    return sum(x in text for x in ("report", "listening", "reading", "writing", "speaking", "overall", "candidate", "centre")) >= 6

# ---------------------------------------------------------------- finding the parts of the form


def as_band(text):
    text = text.strip("|[](){}_—-:;., ").replace(",", ".").replace("O", "0").replace("o", "0").replace("S", "5")
    m = re.fullmatch(r"([0-9])[.\s]?([05])", text) or re.fullmatch(r"([0-9])()", text)
    value = float(f"{m[1]}.{m[2] or 0}") if m else None
    return value if value is not None and value <= 9 else None


def result_row(words):
    """The row with the four skills: their boxes from left to right. The words Reading and Writing are also in a note at the top."""
    def like(w, name):
        t = re.sub(r"[^a-z]", "", w[0].lower())
        return t == name or len(t) == len(name) and sum(a != b for a, b in zip(t, name)) <= 1
    for first in reversed([w for w in words if like(w, "listening")]):
        row, high = [first], max(8, first[4] - first[2])
        for name in SKILLS[1:]:
            near = [w for w in words if like(w, name) and w[1] > row[-1][3] and abs((w[2] + w[4]) - (first[2] + first[4])) < 5 * high]
            if not near:
                break
            row.append(min(near, key=lambda w: w[1]))
        else:
            return row, high
    return None, 0


def find_bands(words, image):
    """The four bands and the overall band. Reads a small cut-out again when the first look missed a number."""
    row, high = result_row(words)
    if not row:
        return {}
    centre = lambda w: (w[2] + w[4]) / 2
    slope = (centre(row[3]) - centre(row[0])) / max(1, row[3][1] - row[0][1])        # a photo is never quite straight
    level = lambda x: centre(row[0]) + slope * (x - row[0][1])
    step, right = (row[3][1] - row[0][1]) / 3, max(w[3] for w in words)
    inside = lambda a, b, reach: sorted((w for w in words if a - 2 <= w[1] and w[3] <= b + 2 and abs(centre(w) - level(w[1])) < reach * high), key=lambda w: w[1])
    found = {}
    for i, name in enumerate(SKILLS):
        start = row[i][3]
        end = row[i + 1][1] if i < 3 else row[3][1] + step * 1.02
        value = next((v for v in (as_band(w[0]) for w in inside(start, end, 1.6)) if v is not None), None)
        found[name] = value if value is not None or image is None else second_look(image, start, end, level((start + end) / 2), high)
    start = row[3][1] + step * 0.98
    numbers = [v for v in (as_band(w[0]) for w in inside(start, min(right, start + step * 1.5) + 2, 1.6)) if v is not None]
    if numbers:
        found["overall"] = numbers[0]
    elif image is not None:         # the number stands after the words "Overall Band Score"
        words_end = max([w[3] for w in inside(start, start + step * 1.2, 2.6) if re.search(r"(?i)over|band|scor", w[0])] or [start + step * 0.3])
        found["overall"] = second_look(image, words_end, words_end + step * 0.42, level(words_end), high)
    return {k: v for k, v in found.items() if v is not None}


def find_level(words):
    """The CEFR level stands at the end of the row with the results."""
    row, high = result_row(words)
    if not row:
        return ""
    step, middle = (row[3][1] - row[0][1]) / 3, (row[3][2] + row[3][4]) / 2
    for w in sorted((w for w in words if w[1] > row[3][1] + step and abs((w[2] + w[4]) / 2 - middle) < 2 * high), key=lambda w: -w[1]):
        t = re.sub(r"[^A-Z0-9]", "", w[0].upper())
        if re.fullmatch(r"[ABC8][12LIZ]", t):
            return t[0].replace("8", "B") + t[1].translate(DIGIT)
    return ""


def second_look(image, a, b, middle, high):
    """Cuts out one number, takes the frame and the dirt away, and reads it again."""
    box = (max(0, int(a) + 1), max(0, int(middle - 1.7 * high)), min(image.width, int(b)), min(image.height, int(middle + 1.7 * high)))
    if box[2] - box[0] < 12 or box[3] - box[1] < 12:
        return None
    cut = ImageOps.autocontrast(image.crop(box).filter(ImageFilter.MedianFilter(3)), cutoff=1)
    w, h = cut.size
    counts = cut.histogram()                                    # Otsu: the grey that separates ink from paper best
    total, whole, best, limit, seen, dark = w * h, sum(i * n for i, n in enumerate(counts)), 0, 128, 0, 0
    for i, n in enumerate(counts):
        seen += n
        dark += i * n
        if 0 < seen < total:
            gap = (whole * seen / total - dark) ** 2 / (seen * (total - seen))
            if gap > best:
                best, limit = gap, i
    ink = {(i % w, i // w) for i, v in enumerate(cut.tobytes()) if v <= limit}
    keep = []
    while ink:                                                  # every connected spot of ink
        spot, todo = [], [ink.pop()]
        while todo:
            x, y = todo.pop()
            spot.append((x, y))
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1), (x + 1, y + 1), (x - 1, y - 1), (x + 1, y - 1), (x - 1, y + 1)):
                if q in ink:
                    ink.remove(q)
                    todo.append(q)
        xs, ys = [q[0] for q in spot], [q[1] for q in spot]
        keep.append((min(xs), min(ys), max(xs) + 1, max(ys) + 1, spot))
    digits = [k for k in keep if 0.55 * high < k[3] - k[1] < 2 * high and 0.1 * high < k[2] - k[0] < 1.5 * high and len(k[4]) > 0.06 * high * high]
    if not digits:
        return None
    left, top, right_, low = min(k[0] for k in digits), min(k[1] for k in digits), max(k[2] for k in digits), max(k[3] for k in digits)
    dots = [k for k in keep if k not in digits and left < k[0] < right_ and k[3] <= low + 0.15 * high and k[1] > top + 0.55 * (low - top) and len(k[4]) > 0.008 * high * high]
    clean = Image.new("L", (right_ - left, low - top + 4), 255)
    for k in digits + dots:
        for x, y in k[4]:
            if 0 <= x - left < clean.width and 0 <= y - top < clean.height:
                clean.putpixel((x - left, y - top), 0)
    size = 60 / max(1, clean.height)
    clean = ImageOps.expand(clean.resize((max(1, round(clean.width * size)), 60), Image.LANCZOS), 24, 255)
    out = io.BytesIO()
    clean.save(out, "PNG")
    for mode in (7, 8):
        text = run("tesseract", "stdin", "stdout", "-l", "eng", "--psm", mode, "-c", "tessedit_char_whitelist=0123456789.", data=out.getvalue()).decode("utf-8", "replace")
        value = as_band("".join(text.split()))
        if value is not None:
            return value
    return None


DIGIT, LETTER = str.maketrans("OQDILSBZG", "000115826"), str.maketrans("015826", "OISBZG")


def find_number(words):
    """Such as 21IN507577PATR855A. The reader mixes up O and 0 or I and 1, and the place in the number tells which one is right."""
    for joined in [w[0] for w in words] + ["".join(w[0] for w in words[i:i + 2]) for i in range(len(words) - 1)]:
        t = re.sub(r"[^A-Z0-9]", "", joined.upper())
        for digits in (6, 5):
            if len(t) == 12 + digits:
                n = t[:2].translate(DIGIT) + t[2:4].translate(LETTER) + t[4:4 + digits].translate(DIGIT) + t[4 + digits:8 + digits].translate(LETTER) + (t[8 + digits].replace("O", "0").replace("I", "1") + t[9 + digits:11 + digits].translate(DIGIT)) + t[-1].translate(LETTER)
                m = re.fullmatch(r"(\d\d)([A-Z]{2})(\d{5,6})([A-Z]{4})([A-Z0-9]\d\d)([AG])", n)
                if m:
                    return {"number": n, "year": 2000 + int(m[1]), "country": m[2], "candidate": m[3], "letters": m[4], "centre": m[5], "module": m[6]}
    return None


def after(words, *label, most=4):
    """The words to the right of a label, on the same line."""
    clean = lambda t: re.sub(r"[^a-z]", "", t.lower())
    for i in range(len(words) - len(label) + 1):
        if all(clean(words[i + k][0]) == label[k] for k in range(len(label))):
            end = words[i + len(label) - 1]
            line = [w for w in words if w[1] >= end[3] - 2 and abs((w[2] + w[4]) - (end[2] + end[4])) < 1.6 * max(8, end[4] - end[2])]
            if line:
                return [w[0] for w in sorted(line, key=lambda w: w[1])[:most]]
    return []


def find_dates(words):
    text = " ".join(w[0] for w in words).upper()
    tested = None
    for d, m, y in re.findall(r"(\d{2})\W{0,3}[IL1]?(" + "|".join(MONTHS) + r")\W{0,3}[IL1]?((?:19|20)\d{2})", text):
        try:
            tested = date(int(y), MONTHS.index(m) + 1, int(d))
            break
        except ValueError:
            continue
    born = None
    m = re.search(r"(\d{2})\W{1,2}(\d{2})\W{1,2}((?:19|20)\d{2})", " ".join(after(words, "date", "of", "birth")))
    if m:
        try:
            born = date(int(m[3]), int(m[2]), int(m[1]))
        except ValueError:
            pass
    return tested, born


def open_file(data):
    """The picture, the program that made the file, and the words when the file already has them."""
    if len(data) > MOST_BYTES:
        raise Unreadable("This file is too big. Send a file smaller than 5 MB.")
    if data.startswith(b"PK\x03\x04"):
        data = open_word(data)
    if data[:1024].lstrip().startswith(b"%PDF"):
        return open_pdf(data)
    if data.startswith((b"\xff\xd8\xff", b"\x89PNG")):
        return *open_picture(data), []
    raise Unreadable("Send a PDF, a JPG, a PNG or a Word document (.docx).")


def read(data):
    """Everything the tool finds in the file. Raises Unreadable when that is not enough."""
    image, made_by, words = open_file(data)
    digital = bool(words)
    if digital:
        looks = [(words, None)]
    else:
        page = prepare(image)
        looks = [(read_words(page, 11), page)]
        if not looks_right(looks[0][0]) and page.height < page.width * 1.1:       # maybe the picture lies on its side
            for turn in (90, 270):
                turned = page.rotate(turn, expand=True)
                again = read_words(turned, 11)
                if looks_right(again):
                    looks, image, page = [(again, turned)], image.rotate(turn, expand=True), turned
                    break
        if not looks_right(looks[0][0]):
            raise Unreadable("This does not look like an IELTS Test Report Form, or the picture is not clear. Use the PDF from your IELTS account, or take a sharp picture of the whole page from above.")
        row, _ = result_row(looks[0][0])
        if row:                                         # the row with the results tells how crooked the page is
            tilt = math.degrees(math.atan2((row[3][2] + row[3][4] - row[0][2] - row[0][4]) / 2, row[3][1] - row[0][1]))
            if abs(tilt) > 0.35:
                page = page.rotate(tilt, expand=True, fillcolor=255, resample=Image.BICUBIC)
                looks.insert(0, (read_words(page, 11), page))
        clean = without_frames(page)
        looks[1:1] = [(read_words(clean, 11), clean), (read_words(clean, 4), clean)]
    found = {"bands": {}, "tested": None, "born": None, "number": None, "candidate": "", "centre": "", "family": [], "first": [], "levels": [], "module": ""}
    for words, page in looks:
        for k, v in find_bands(words, page).items():
            found["bands"].setdefault(k, v)
        tested, born = find_dates(words)
        text = " ".join(w[0] for w in words)
        plain = " ".join(re.findall(r"[A-Z0-9]+", text.upper()))
        module = "G" if re.search(r"GENERAL TRAINING(?! READING)", plain) and not re.search(r"\bACADEMIC\b(?! READING| AND| OR| INST)", plain) else "A" if re.search(r"\bACADEMIC\b(?! READING| AND| OR| INST)", plain) else ""
        for k, v in dict(tested=tested, born=born, number=find_number(words), module=module,
                         candidate=next((t for t in (re.sub(r"[^A-Z0-9]", "", w.upper()).translate(DIGIT) for w in after(words, "candidate", "number", most=2)) if re.fullmatch(r"\d{5,6}", t)), ""),
                         centre=next((t[:2].translate(LETTER) + t[2:].translate(DIGIT) for t in (re.sub(r"[^A-Z0-9]", "", w.upper()) for w in after(words, "centre", "number", most=2)) if re.fullmatch(r"[A-Z0-9]{2}[0-9OISBZ]{3}", t)), ""),
                         family=re.findall(r"[A-Z]{2,}", " ".join(after(words, "family", "name")).upper()),
                         first=re.findall(r"[A-Z]{2,}", " ".join(after(words, "first", "name") or after(words, "first", "names")).upper())).items():
            found[k] = found[k] or v
        found["text"] = found.get("text", "") + " " + plain
        found["levels"] += filter(None, [find_level(words)])
    return {**found, "made_by": made_by, "digital": digital, "picture": small(image)}


def small(image):
    """A picture for the person who decides. The file itself is not kept."""
    image = image.copy()
    image.thumbnail((1700, 1700))
    for quality in (85, 70, 50, 30):
        out = io.BytesIO()
        image.save(out, "JPEG", quality=quality)
        if out.tell() < PREVIEW_BYTES:
            break
    return out.getvalue()


def preview(data):
    """Only the picture, for a file that the tool cannot read."""
    return small(open_file(data)[0])

# ---------------------------------------------------------------- do the parts agree?

LEVELS = ((8.5, "C2"), (7, "C1"), (5.5, "B2"), (4, "B1"))


def check(found, name, dob, today=None):
    """Raises Unreadable for a clear problem. Otherwise a list of [state, sentence] for a person: "ok", "look" or "none"."""
    today, bands, list_ = today or date.today(), found["bands"], []
    say = lambda state, text: list_.append([state, text])
    if re.search(r"\bS ?A ?M ?P ?L ?E\b", found["text"]):
        raise Unreadable("This is a sample and not a real certificate.")
    missing = [k for k in (*SKILLS, "overall") if k not in bands] + ([] if found["tested"] else ["the date of the test"])
    if missing:
        raise Unreadable(f"The tool could not read this: {', '.join(missing)}. Use the PDF from your IELTS account, or a sharper picture.")
    right = engine.overall([bands[s] for s in SKILLS])
    if bands["overall"] != right:
        raise Unreadable(f"The tool read {', '.join(f'{s.title()} {bands[s]:.1f}' for s in SKILLS)} and overall {bands['overall']:.1f}. These bands make {right:.1f}, so they do not fit. If the tool read them wrong, use the PDF or a sharper picture.")
    say("ok", f"The four bands make the overall band {right:.1f}.")
    if not date(1995, 1, 1) <= found["tested"] <= today:
        raise Unreadable("The date of the test cannot be right.")

    own = [w for w in re.findall(r"[A-Z]+", name.upper()) if len(w) > 2 and w not in ("MST", "MRS")]
    near = set(re.findall(r"[A-Z]{3,}", found["text"]))
    same = [w for w in own if w in near or difflib.get_close_matches(w, near, 1, 0.8)]
    if own and not same and (found["family"] or found["first"]):
        raise Unreadable(f"The name {name} is not on this certificate. The account and the certificate must belong to the same person.")
    say("ok" if same and len(same) == len(own) else "look", f"{len(same)} of {len(own)} parts of the name {name} are on the form.")
    if found["born"] and found["born"].isoformat() != dob:
        raise Unreadable("The date of birth on this certificate is not the same as in your account.")
    say("ok" if found["born"] else "none", "The date of birth is the same as in the account." if found["born"] else "The tool could not read the date of birth. Compare it with the account.")

    n = found["number"]
    if not n:
        say("look", "The tool could not find a Test Report Form number in the usual form, such as 21IN507577PATR855A.")
    else:
        say("ok" if n["year"] == found["tested"].year else "look", f"The number says the test was in {n['year']}, and the form says {found['tested'].year}.")
        if found["candidate"]:
            say("ok" if found["candidate"].lstrip("0") == n["candidate"].lstrip("0") else "look", f"The candidate number is {found['candidate']}, and the long number has {n['candidate']}.")
        else:
            say("none", "The tool could not read the candidate number.")
        if found["centre"]:
            say("ok" if found["centre"][:2].translate(LETTER) == n["country"] and found["centre"][2:5].translate(DIGIT) == n["centre"].translate(DIGIT) else "look",
                f"The centre number is {found['centre']}, and the long number has {n['country']} and {n['centre']}.")
        else:
            say("none", "The tool could not read the centre number.")
        if found["family"] and found["first"]:
            want = ("".join(found["family"])[:3] + found["first"][0][:1])
            say("ok" if want == n["letters"] else "look", f"The name on the form gives the letters {want}, and the long number has {n['letters']}.")
        else:
            fits = set(n["letters"]) <= set("".join(re.findall(r"[A-Z]", name.upper())))
            say("ok" if fits else "look", f"The letters {n['letters']} in the long number {'fit' if fits else 'do not fit'} the name.")
        if found["module"]:
            say("ok" if found["module"] == n["module"] else "look", f"The form is {'Academic' if found['module'] == 'A' else 'General Training'}, and the long number ends with {n['module']}.")
    if found["levels"]:
        level = next((l for limit, l in LEVELS if right >= limit), "")
        if level:
            seen = level if level in found["levels"] else found["levels"][0]
            say("ok" if seen == level else "look", f"The CEFR level is {seen}, and band {right:.1f} is {level}.")
    editor = next((e for e in EDITORS if re.search(rf"\b{e}\b", found["made_by"].lower())), "")
    say("look" if editor else "ok" if found["digital"] else "none", f"The file was saved with {found['made_by'][:80]}. That program can change a form." if editor
        else "This is a PDF with real text, as IELTS makes it." if found["digital"] else "This is a picture. Look for other fonts, crooked numbers and unclean places.")
    return list_
