"""A portfolio website. Plain Python, nothing to install.

Run it:   python app.py          then open http://localhost:8000
Test it:  python -m unittest -v
"""

import hmac
import os
import sqlite3
from base64 import b64decode
from contextlib import closing
from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs, urlsplit

import profile_data as profile

HERE = Path(__file__).parent
STATIC = HERE / "static"
MESSAGES = HERE / "messages.db"
LONGEST = {"name": 100, "email": 100, "message": 500}  # characters
BIGGEST_FORM = 20_000  # bytes
FILE_TYPES = {".css": "text/css", ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".woff2": "font/woff2"}
HTML = "text/html; charset=utf-8"


def fill(file, /, **values):
    """Fill one template from the templates folder."""
    return Template((HERE / "templates" / file).read_text("utf-8")).substitute(values)


def rows(file, items):
    """Fill the same template once for each item in a list."""
    return "\n".join(fill(file, **item) for item in items)


def safe(item):
    """The same item with every text made safe for HTML. A list of texts becomes HTML."""
    tag = {"did": "li", "tools": "span"}
    return {
        key: "".join(f"<{tag[key]}>{escape(text)}</{tag[key]}>" for text in value)
        if isinstance(value, list)
        else escape(value)
        for key, value in item.items()
    }


def page(title, content):
    return fill("layout.html", title=escape(title), name=escape(profile.name), content=content)


def home():
    return page(
        f"Portfolio of {profile.name} - {profile.job}",
        fill(
            "home.html",
            name=escape(profile.name),
            job=escape(profile.job),
            code_skills=", ".join(f"'<i>{escape(skill)}</i>'" for skill in profile.skills_in_code),
            about=escape(profile.about),
            experience=rows("experience.html", map(safe, profile.experience)),
            skills=rows("skill.html", ({"name": escape(name), "icon": icon} for name, icon in profile.skills)),
            projects=rows("project.html", map(safe, profile.projects)),
            education=rows("education.html", map(safe, profile.education)),
            contact=escape(profile.contact),
            location=escape(profile.location),
        ),
    )


def notice(title, text, link="/", button="Go to the first page"):
    return page(title, fill("notice.html", title=escape(title), text=escape(text), link=link, button=button))


def open_messages():
    """Open the messages file. The table is created on first use."""
    db = sqlite3.connect(MESSAGES)
    db.execute(
        "CREATE TABLE IF NOT EXISTS messages"
        " (id INTEGER PRIMARY KEY, name TEXT, email TEXT, message TEXT, sent_at TEXT)"
    )
    return db


def read_form(form):
    """The name, email and message from the raw form, with the spaces at the ends removed."""
    fields = parse_qs(form.decode("utf-8", "replace"))
    return {key: fields.get(key, [""])[0].replace("\r\n", "\n").strip() for key in LONGEST}


def problem(sent):
    """What is wrong with the form, in one sentence. Empty if nothing is."""
    empty = [key for key in LONGEST if not sent[key]]
    if empty:
        return f"Please fill in your {', '.join(empty)}."
    for key, most in LONGEST.items():
        if len(sent[key]) > most:
            return f"Your {key} is too long. It can have up to {most} characters."
    before, _, after = sent["email"].partition("@")
    if not before or not after:
        return "Your email needs text on both sides of an @."
    return ""


def contact(form, cut_off):
    """Save one message from the contact form."""
    if cut_off:
        wrong = "Only part of it arrived. Please send it again."
    elif len(form) > BIGGEST_FORM:
        wrong = "The form is too big."
    else:
        sent = read_form(form)
        wrong = problem(sent)
    if wrong:
        return 400, HTML, notice("Your message was not sent.", wrong, "/#contact", "Back to the form")

    sent["sent_at"] = datetime.now().isoformat(" ", "seconds")
    with closing(open_messages()) as db, db:
        db.execute(
            "INSERT INTO messages (name, email, message, sent_at) VALUES (:name, :email, :message, :sent_at)", sent
        )
    return 303, HTML, "/thank-you"


def messages():
    with closing(open_messages()) as db:
        db.row_factory = sqlite3.Row
        saved = db.execute("SELECT name, email, message, sent_at FROM messages ORDER BY id DESC").fetchall()
    cards = rows("message.html", map(safe, map(dict, saved)))
    return page("Messages", fill("messages.html", messages=cards or "No messages yet."))


def unlocked(login):
    """Does this Authorization header have the right password? Any username will do."""
    password = os.environ.get("MESSAGES_PASSWORD", "")
    kind, _, code = login.partition(" ")
    try:
        typed = b64decode(code).partition(b":")[2]
    except ValueError:
        return False
    return password != "" and kind.lower() == "basic" and hmac.compare_digest(typed, password.encode("utf-8"))


def handle(method, address, form=b"", login="", cut_off=False):
    """Answer one request. Returns (status, content type, body). For a 303 the body is the address to go to."""
    path = urlsplit(address).path
    if method == "GET" and path == "/":
        return 200, HTML, home()

    if method == "POST" and path == "/contact":
        return contact(form, cut_off)

    if method == "GET" and path == "/thank-you":
        return 200, HTML, notice("Thank you!", "Your message has been sent.")

    if method == "GET" and path == "/messages":
        if unlocked(login):
            return 200, HTML, messages()
        return 401, HTML, notice("This page is locked.", "You need the right password to open it.")

    if method == "GET" and path.startswith("/static/"):
        file = (STATIC / path.removeprefix("/static/")).resolve()
        if file.is_relative_to(STATIC.resolve()) and file.is_file() and file.suffix in FILE_TYPES:
            return 200, FILE_TYPES[file.suffix], file.read_bytes()

    return 404, HTML, page("Page not found", fill("missing.html"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.answer("GET")

    def do_POST(self):
        size = max(0, min(int(self.headers.get("Content-Length", 0)), BIGGEST_FORM + 1))
        form = self.rfile.read(size)
        self.answer("POST", form, cut_off=len(form) < size)

    def answer(self, method, form=b"", cut_off=False):
        status, content_type, body = handle(method, self.path, form, self.headers.get("Authorization", ""), cut_off)
        self.send_response(status)
        if status == 303:
            self.send_header("Location", body)
            body = ""
        if status == 401:
            self.send_header("WWW-Authenticate", 'Basic realm="Messages", charset="UTF-8"')
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Your portfolio is running at http://localhost:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
