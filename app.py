"""A portfolio website. Plain Python, nothing to install.

Run it:   python app.py          then open http://localhost:8000
Test it:  python -m unittest -v
"""

from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from urllib.parse import urlsplit

import profile_data as profile

HERE = Path(__file__).parent
STATIC = HERE / "static"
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


def handle(method, address):
    """Answer one request. Returns (status, content type, body)."""
    path = urlsplit(address).path
    if method == "GET" and path == "/":
        return 200, HTML, home()

    if method == "GET" and path.startswith("/static/"):
        file = (STATIC / path.removeprefix("/static/")).resolve()
        if file.is_relative_to(STATIC.resolve()) and file.is_file() and file.suffix in FILE_TYPES:
            return 200, FILE_TYPES[file.suffix], file.read_bytes()

    return 404, HTML, page("Page not found", fill("missing.html"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.answer("GET")

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.answer("POST")

    def answer(self, method):
        status, content_type, body = handle(method, self.path)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Your portfolio is running at http://localhost:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
