"""Tests for the contact form. The number in each test name is the rule number in plan.md."""

import http.client
import os
import re
import socket
import sqlite3
import tempfile
import threading
import unittest
from base64 import b64encode
from contextlib import closing
from datetime import datetime
from html import unescape
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import urlencode

import app

REAL_FILE = getattr(app, "MESSAGES", None)  # read before any test replaces it
PASSWORD = "correct horse"
GOOD = {"name": "Asha Rao", "email": "asha@example.com", "message": "Hello, can we talk?"}


def form(**changes):
    """The form as a browser sends it. A field set to None is left out."""
    fields = {key: value for key, value in (GOOD | changes).items() if value is not None}
    return urlencode(fields).encode("ascii")


def login(password, user="owner"):
    return "Basic " + b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")


def words(body):
    """What a visitor reads on the page, without the menu and the footer."""
    content = body.partition("</nav>")[2].partition("</main>")[0]
    return unescape(re.sub(r"<[^>]*>", " ", content))


class ContactTest(unittest.TestCase):
    """Every test gets its own empty messages file and its own password."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)  # on Windows this fails if the app leaves the file open
        self.file = Path(folder.name) / "messages.db"
        self.replace(mock.patch.object(app, "MESSAGES", self.file, create=True))
        self.replace(mock.patch.dict(os.environ, {"MESSAGES_PASSWORD": PASSWORD}))

        # Safety net: the real messages.db must never be opened by a test.
        connect = sqlite3.connect

        def only_the_test_file(database, *args, **kwargs):
            if Path(database) != self.file:
                raise AssertionError(f"app.MESSAGES was not used, the app opened {database}")
            return connect(database, *args, **kwargs)

        self.replace(mock.patch.object(sqlite3, "connect", only_the_test_file))

    def replace(self, patch):
        patch.start()
        self.addCleanup(patch.stop)

    def saved(self):
        """Every saved message, oldest first."""
        if not self.file.exists():
            return []
        with closing(sqlite3.connect(self.file)) as db:
            found = db.execute("SELECT name FROM sqlite_master WHERE name = 'messages'").fetchone()
            if not found:
                return []
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute("SELECT * FROM messages ORDER BY id")]

    def send(self, **changes):
        return app.handle("POST", "/contact", form=form(**changes))

    def assert_sent(self, **changes):
        self.assertEqual(self.send(**changes)[0], 303)

    def assert_refused(self, raw):
        status, _, body = app.handle("POST", "/contact", form=raw)
        self.assertEqual(status, 400)
        self.assertEqual(self.saved(), [])
        return words(body)

    def read_messages(self):
        status, _, body = app.handle("GET", "/messages", login=login(PASSWORD))
        self.assertEqual(status, 200)
        return body


class SendingTheForm(ContactTest):
    def test_rule_1_valid_form_is_saved_with_date_and_time(self):
        before = datetime.now().replace(second=0, microsecond=0)  # the file may leave out the seconds
        self.assert_sent()
        after = datetime.now()

        [row] = self.saved()
        self.assertEqual({key: row[key] for key in GOOD}, GOOD)
        sent_at = datetime.fromisoformat(row["sent_at"]).replace(tzinfo=None)
        self.assertTrue(before <= sent_at <= after, f"{sent_at} is not the local time")

    def test_rule_1_valid_form_sends_the_browser_to_the_thank_you_page(self):
        status, _, address = self.send()
        self.assertEqual((status, address), (303, "/thank-you"))

    def test_rule_1_thank_you_page_opens(self):
        status, _, body = app.handle("GET", "/thank-you")
        self.assertEqual(status, 200)
        self.assertIn("thank", words(body).lower())

    def test_rule_1_messages_are_kept_in_the_project_folder(self):
        self.assertIsNotNone(REAL_FILE, "app.MESSAGES does not exist")
        self.assertEqual(Path(REAL_FILE).resolve(), (app.HERE / "messages.db").resolve())

    def test_rule_2_missing_empty_or_blank_field_is_refused_and_named(self):
        for field in GOOD:
            for value in (None, "", "   "):
                with self.subTest(field=field, value=value):
                    self.assertIn(field, self.assert_refused(form(**{field: value})).lower())

    def test_rule_2_each_missing_field_gets_its_own_answer(self):
        answers = {self.assert_refused(form(**{field: ""})) for field in GOOD}
        self.assertEqual(len(answers), 3)

    def test_rule_2_form_without_any_field_is_refused(self):
        self.assert_refused(b"")

    def test_rule_3_email_needs_text_on_both_sides_of_the_at_sign(self):
        for email in ("asha", "asha.example.com", "@", "@example.com", "asha@", "  asha@  ", "  @example.com"):
            with self.subTest(email=email):
                self.assertIn("email", self.assert_refused(form(email=email)).lower())

    def test_rule_3_wrong_email_is_not_reported_as_an_empty_one(self):
        self.assertNotEqual(self.assert_refused(form(email="asha")), self.assert_refused(form(email="")))

    def test_rule_3_shortest_email_with_text_on_both_sides_is_saved(self):
        self.assert_sent(email="a@b")
        self.assertEqual(self.saved()[0]["email"], "a@b")

    def test_rule_4_longest_allowed_texts_are_saved_whole(self):
        longest = {"name": "n" * 100, "email": "e" * 98 + "@x", "message": "m" * 500}
        self.assert_sent(**longest)
        [row] = self.saved()
        self.assertEqual({key: row[key] for key in longest}, longest)

    def test_rule_4_one_character_more_is_refused(self):
        for field, text in {"name": "n" * 101, "email": "e" * 99 + "@x", "message": "m" * 501}.items():
            with self.subTest(field=field):
                self.assert_refused(form(**{field: text}))

    def test_rule_4_a_line_break_counts_as_one_character(self):
        # Browsers send a line break as \r\n. 251 letters + 249 line breaks = 500.
        fits = "a\r\n" * 249 + "aa"
        self.assert_refused(form(message=fits + "a"))
        self.assert_sent(message=fits)
        self.assertEqual(self.saved()[0]["message"], fits.replace("\r\n", "\n"))

    def test_rule_4_an_emoji_or_hindi_letter_counts_as_one_character(self):
        for letter in ("\N{ROCKET}", "\N{DEVANAGARI LETTER KA}"):
            with self.subTest(letter=letter):
                self.assert_sent(message=letter * 500)
                self.assertEqual(self.saved()[-1]["message"], letter * 500)

    def test_rule_4_spaces_at_the_ends_are_not_counted(self):
        self.assert_sent(message="  " + "m" * 500 + "  ")
        self.assertEqual(self.saved()[0]["message"], "m" * 500)

    def test_rule_5_form_bigger_than_20000_bytes_is_refused(self):
        start = form() + b"&extra="
        self.assert_refused(start.ljust(20_001, b"x"))

    def test_rule_5_form_of_exactly_20000_bytes_is_saved(self):
        start = form() + b"&extra="
        self.assertEqual(app.handle("POST", "/contact", form=start.ljust(20_000, b"x"))[0], 303)
        self.assertEqual(len(self.saved()), 1)

    def test_rule_6_special_text_is_saved_and_shown_as_typed(self):
        special = [
            "\N{WAVING HAND SIGN} \N{ROCKET}",
            "नमस्ते दुनिया",
            "She said \"it's fine\"",
            "$name ${email} $$5 $",
            "<script>alert(1)</script>",
            "&lt;b&gt; & 50% + 1",
            "two  spaces inside",
        ]
        for text in special:
            with self.subTest(text=text):
                sent = {"name": text, "email": f"{text}@example.com", "message": text}
                self.assert_sent(**sent)
                row = self.saved()[-1]
                self.assertEqual({key: row[key] for key in sent}, sent)

                body = self.read_messages()
                self.assertGreaterEqual(words(body).count(text), 3)
                self.assertNotIn("<script", body.lower())

    def test_rule_6_only_spaces_at_the_ends_are_removed(self):
        self.assert_sent(name="  Asha  Rao ", email=" asha@example.com  ", message="  one  two\r\n  three  ")
        [row] = self.saved()
        self.assertEqual(
            (row["name"], row["email"], row["message"]),
            ("Asha  Rao", "asha@example.com", "one  two\n  three"),
        )

    def test_rule_7_sending_the_same_message_again_saves_a_second_copy(self):
        self.assert_sent()
        self.assert_sent()
        self.assertEqual([row["message"] for row in self.saved()], [GOOD["message"]] * 2)
        self.assertEqual(words(self.read_messages()).count(GOOD["message"]), 2)

    def test_rule_7_opening_or_refreshing_thank_you_saves_nothing(self):
        self.assert_sent()
        before = self.saved()
        for _ in range(3):
            self.assertEqual(app.handle("GET", "/thank-you")[0], 200)
        self.assertEqual(self.saved(), before)


class ReadingTheMessages(ContactTest):
    def test_rule_8_every_message_is_shown_newest_first(self):
        # Sent within the same second, so the time alone cannot decide the order.
        sent = [f"message number {number:02}." for number in range(30)]
        for number, text in enumerate(sent):
            self.assert_sent(name=f"Visitor {number:02}", email=f"v{number:02}@example.com", message=text)

        page = words(self.read_messages())
        self.assertEqual(re.findall(r"message number \d\d\.", page), sent[::-1])
        for number in range(30):
            self.assertIn(f"Visitor {number:02}", page)
            self.assertIn(f"v{number:02}@example.com", page)

    def test_rule_8_date_and_time_are_shown(self):
        self.assert_sent()
        with closing(sqlite3.connect(self.file)) as db, db:
            db.execute("UPDATE messages SET sent_at = '2025-03-09 14:37:52'")
        page = words(self.read_messages())
        self.assertRegex(page, r"2025-03-09|\b0?9 Mar(ch)? 2025|\bMar(ch)? 0?9,? 2025")
        self.assertRegex(page, r"14:37|\b0?2:37")

    def test_rule_8_line_breaks_are_shown(self):
        self.assert_sent(message="first line\r\nsecond line")
        body = self.read_messages()
        self.assertRegex(body, r"first line(\n|\s*<br\s*/?>\s*)second line")
        if "<br" not in body and "<pre" not in body:
            # A browser joins the lines unless a style keeps them. The rule for <pre> does not count.
            style = (app.STATIC / "style.css").read_text("utf-8")
            self.assertRegex(style, r"(?m)^(?!pre\b).*white-space:\s*(pre|break-spaces)")

    def test_rule_9_says_so_when_nothing_is_saved(self):
        self.assertIn("No messages yet.", words(self.read_messages()))

    def test_rule_9_does_not_say_so_when_there_is_a_message(self):
        self.assert_sent()
        self.assertNotIn("No messages yet.", words(self.read_messages()))

    def assert_locked(self, header):
        status, _, body = app.handle("GET", "/messages", login=header)
        self.assertEqual(status, 401)
        for text in GOOD.values():
            self.assertNotIn(text, unescape(body))

    def test_rule_10_no_login_or_wrong_password_is_refused(self):
        self.assert_sent()
        self.assertEqual(app.handle("GET", "/messages")[0], 401)
        wrong = ["", "wrong", PASSWORD + "x", PASSWORD[:-1], PASSWORD.upper(), "पासवर्ड"]
        for header in ["", *map(login, wrong), login("wrong", user=PASSWORD)]:
            with self.subTest(header=header):
                self.assert_locked(header)

    def test_rule_10_broken_login_header_is_refused_without_a_crash(self):
        self.assert_sent()
        no_colon = b64encode(PASSWORD.encode()).decode()
        not_text = b64encode(b"\xff\xfe:\xff").decode()
        for header in ("Basic", "Basic ", "Basic !!!", "Basic abc", "Basic é", f"Basic {no_colon}",
                       f"Basic {not_text}", "Bearer abc", PASSWORD):
            with self.subTest(header=header):
                self.assert_locked(header)

    def test_rule_10_right_password_opens_with_any_username(self):
        self.assert_sent()
        for user in ("", "owner", "someone else"):
            with self.subTest(user=user):
                status, _, body = app.handle("GET", "/messages", login=login(PASSWORD, user))
                self.assertEqual(status, 200)
                self.assertIn(GOOD["message"], words(body))

    def test_rule_10_password_may_contain_a_colon(self):
        os.environ["MESSAGES_PASSWORD"] = "one:two"
        self.assertEqual(app.handle("GET", "/messages", login=login("one:two"))[0], 200)
        self.assert_locked(login("two"))

    def test_rule_11_locked_for_everyone_when_no_password_is_set(self):
        self.assert_sent()
        for setting in (None, ""):
            os.environ.pop("MESSAGES_PASSWORD", None)
            if setting is not None:
                os.environ["MESSAGES_PASSWORD"] = setting
            for header in ("", login(""), login("", user=""), login("None"), login(PASSWORD)):
                with self.subTest(setting=setting, header=header):
                    self.assert_locked(header)


class ThroughTheServer(ContactTest):
    """Only what Handler does itself: read the form and the login, and send the headers."""

    def setUp(self):
        super().setUp()
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.port = server.server_port

    def ask(self, method, address, body=None, headers=None):
        """One request, without following redirects. Returns (status, headers, body)."""
        with closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)) as connection:
            connection.request(method, address, body, headers or {})
            answer = connection.getresponse()
            return answer.status, answer.headers, answer.read().decode("utf-8")

    def post(self, body):
        return self.ask("POST", "/contact", body, {"Content-Type": "application/x-www-form-urlencoded"})

    def test_rule_1_browser_is_sent_to_thank_you_with_an_empty_answer(self):
        status, headers, body = self.post(form())
        self.assertEqual((status, headers["Location"], body), (303, "/thank-you", ""))
        self.assertEqual({key: self.saved()[0][key] for key in GOOD}, GOOD)

    def test_rule_5_too_big_form_is_refused_by_the_server(self):
        status, _, _ = self.post((form() + b"&extra=").ljust(20_001, b"x"))
        self.assertEqual(status, 400)
        self.assertEqual(self.saved(), [])

    def test_rule_7_refreshing_after_sending_does_not_send_again(self):
        status, headers, _ = self.post(form())
        self.assertEqual(status, 303)
        for _ in range(3):
            self.assertEqual(self.ask("GET", headers["Location"])[0], 200)
        self.assertEqual(len(self.saved()), 1)

    def test_rule_10_browser_is_asked_for_the_password(self):
        status, headers, _ = self.ask("GET", "/messages")
        self.assertEqual(status, 401)
        self.assertRegex(headers["WWW-Authenticate"] or "", r"^Basic\b")

    def test_rule_10_login_from_the_browser_opens_the_messages(self):
        self.assertEqual(self.post(form())[0], 303)
        status, _, body = self.ask("GET", "/messages", headers={"Authorization": login(PASSWORD)})
        self.assertEqual(status, 200)
        self.assertIn(GOOD["message"], words(body))

    def assert_cut_off_form_is_refused(self, arrives, promised):
        """Promise more bytes than are sent, then close only the sending side and read the answer."""
        self.assertLess(len(arrives), promised)
        head = (
            "POST /contact HTTP/1.1\r\n"
            "Host: 127.0.0.1\r\n"
            "Content-Type: application/x-www-form-urlencoded\r\n"
            f"Content-Length: {promised}\r\n\r\n"
        )
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as connection:
            connection.sendall(head.encode("ascii") + arrives)
            connection.shutdown(socket.SHUT_WR)
            with closing(http.client.HTTPResponse(connection, method="POST")) as answer:
                answer.begin()
                body = answer.read().decode("utf-8")
        self.assertEqual(self.saved(), [], "a cut-off form was saved")
        self.assertEqual(answer.status, 400)
        self.assertIn("not sent", words(body).lower())

    def test_rule_12_form_cut_off_in_the_message_is_refused(self):
        # What arrives is a valid form by itself: only the length shows that the end is missing.
        whole = form()
        self.assert_cut_off_form_is_refused(whole.removesuffix(b"+talk%3F"), promised=len(whole))

    def test_rule_12_form_with_only_the_last_byte_missing_is_refused(self):
        whole = form(message="Hello, can we talk")
        self.assert_cut_off_form_is_refused(whole[:-1], promised=len(whole))

    def test_rule_12_cut_off_form_that_promised_more_than_the_limit_is_refused(self):
        # do_POST never reads more than 20,001 bytes, but here far fewer arrive.
        self.assert_cut_off_form_is_refused(form(), promised=30_000)
