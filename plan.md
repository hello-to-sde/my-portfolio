# Plan: contact form

## Goal

Visitors can send a message through the contact form, every message is saved, and only you can read them at `/messages`.

## Rules

1. Sending a valid form saves the name, email, message, date and time in a file, then sends the browser on (303) to a thank-you page at `/thank-you` (200).
2. If the name, email or message is missing, empty or only spaces, nothing is saved. The page says which one to fill in (400).
3. If the email does not have text on both sides of an `@`, nothing is saved and the page says so (400).
4. Name and email can have up to 100 characters, the message up to 500. One more is refused (400), never cut short. A line break counts as one character.
5. A form bigger than 20,000 bytes in total is refused (400) and not saved.
6. Emoji, Hindi, quotes, `$name` and `<script>` are saved and shown as typed, and never run as code. Only spaces at the start and end are removed.
7. Sending the same name, email and message again saves a second copy. Opening or refreshing `/thank-you` saves nothing.
8. `/messages` shows every saved message, newest first, with name, email, date, time and line breaks.
9. With nothing saved, `/messages` says "No messages yet."
10. Without the right password, `/messages` answers 401 and shows no messages.
11. If no password has been set on the server, or it is empty, `/messages` stays locked for everyone (401).
12. If a form is cut off halfway (fewer bytes arrive than its `Content-Length` says), nothing is saved and the page says it was not sent (400).

## Design

**Storage:** one SQLite file, `messages.db`, in the project folder. `sqlite3` comes with Python, and `.gitignore` already skips `*.db`. One table, `messages`: `id`, `name`, `email`, `message`, `sent_at` (local time). Repeats are allowed, so there is no unique rule. The table is created on first use.

**`app.py`**
- `handle(method, address, form=b"", login="")` still returns `(status, content type, body)`, so the current tests keep working. `form` is the raw form body, `login` is the raw `Authorization` header.
- New routes: `POST /contact`, `GET /thank-you` and `GET /messages`.
- After saving, `handle()` returns `(303, HTML, "/thank-you")`: for a 303 the third value is the address to go to. `answer()` sends it as the `Location` header with an empty body. The browser then opens the thank-you page with a GET, so a refresh cannot send the form again.
- The file path is a constant, `MESSAGES`, looked up on every request so tests can use a temporary file. Close each connection, or Windows keeps the file locked.
- Change line breaks from `\r\n` to `\n` and trim the ends before checking lengths.
- `do_POST` reads at most 20,001 bytes, and `handle()` refuses anything over 20,000.
- If fewer bytes arrive than `do_POST` tried to read, it calls `handle()` with `cut_off=True` (normally `False`), and the form is refused.
- Password: the browser's built-in login box (HTTP Basic, any username). The password comes from the environment variable `MESSAGES_PASSWORD`, read on every request. A broken login header gives 401, not a crash. `answer()` adds the `WWW-Authenticate` header to a 401.

**Templates**
- `notice.html`: a heading, a sentence and a button. Used for thank-you, form errors and 401.
- `messages.html` and `message.html`: the list and one message, using the existing `.card` style.
- `home.html` does not change. Its form already has the right fields, limits and address.

**`static/style.css`:** one small rule so messages keep their line breaks and long words wrap.

**Left out:** email alerts, deleting, search, pages of results, spam filter, a menu link to `/messages`.

## Answers from the owner (plan approved)

1. **Who can open `/messages`?** Only me, with a password.
2. **Same message twice: one copy or both?** Both, every message is kept. But refreshing the thank-you page must not send it again.
3. **Added after the first review (rule 12):** if a message is cut off halfway, don't save it, and say it was not sent.

If the site goes online, it also needs HTTPS to keep the password private.
