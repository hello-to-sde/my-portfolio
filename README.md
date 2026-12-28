# Hello-To-SDE portfolio

A one-page portfolio website written in plain Python 3. It uses only the standard library, so there is nothing to install.

The page shows an introduction, work experience, skills, projects with links to their videos, education and contact details. Visitors can send a message through the contact form, and only the owner can read the messages, with a password.

## Run it

You need Python 3.9 or newer. From the project folder:

```
python app.py
```

Then open http://localhost:8000. Press Ctrl+C to stop. On Mac or Linux the command may be `python3`.

The server listens on your own computer only (`127.0.0.1`, port 8000).

## Read your messages

Messages from the contact form are shown at http://localhost:8000/messages, newest first. The page stays locked for everyone until you choose a password. Set it in the same terminal window, before you start the site.

Windows (PowerShell):

```powershell
$env:MESSAGES_PASSWORD = 'your-password'
python app.py
```

Mac or Linux:

```sh
export MESSAGES_PASSWORD='your-password'
python app.py
```

Your browser then asks for a username and a password. Any username works; only the password is checked.

- The password lasts until you close that terminal window. Set it again next time.
- The form works without a password too. Messages are still saved, and you can read them once you set one.
- Messages are stored in `messages.db`, in the project folder on the computer that runs the site. The file is created when it is first needed, and Git ignores it. It is not encrypted, so anyone who can open the file can read the messages.
- **Before you put the site online, set up HTTPS.** `app.py` only speaks plain HTTP, so without HTTPS your password and the messages can be read on the way.

## Test it

```
python -m unittest -v
```

There are 45 tests: 6 for the page and its files, and 39 for the contact form. You do not need to start the site first. Most tests call `handle()` in `app.py` directly, and a few start their own small server. They use a temporary file, never your real `messages.db`.

## Make it yours

Edit `profile_data.py`. It holds the name, job, about text, experience, skills, projects, education, contact and location. Restart `app.py` to see the change.

- A project's `picture` is the name of a file in `static/`.
- A skill's second value is the name of an icon in `static/icons/`, without `.svg`.

## What is inside

| Path | What it does |
| --- | --- |
| `app.py` | The web server. Every request goes through `handle()`. |
| `profile_data.py` | Everything the page says about the person. |
| `templates/` | The HTML: page layout, home page, messages page, "not found" page, short notices such as "Thank you!", and one file for each kind of card. |
| `static/` | Styles (`style.css`), font, pictures and icons. |
| `tests/` | The tests: `test_home.py` and `test_contact.py`. |
| `messages.db` | The saved messages. Not in Git; the site creates it. |
| `plan.md` | The rules and design of the contact form. |
| `CLAUDE.md`, `.claude/` | Project rules, settings, agents and the `build-feature` skill for Claude Code. |

## Credits

Icon sources and licenses are in `static/icons/LICENSE.txt`.
