# Hello-To-SDE portfolio

A one-page portfolio website written in plain Python 3. It uses only the standard library, so there is nothing to install.

The page shows an introduction, work experience, skills, projects with links to their videos, education and contact details.

## Run it

You need Python 3.9 or newer. From the project folder:

```
python app.py
```

Then open http://localhost:8000. Press Ctrl+C to stop.

The server listens on your own computer only (`127.0.0.1`, port 8000).

## Test it

```
python -m unittest -v
```

There are 6 tests. They call `handle()` in `app.py` directly, so the server does not need to be running.

## Make it yours

Edit `profile_data.py`. It holds the name, job, about text, experience, skills, projects, education, contact and location. Restart `app.py` to see the change.

- A project's `picture` is the name of a file in `static/`.
- A skill's second value is the name of an icon in `static/icons/`, without `.svg`.

## What is inside

| Path | What it does |
| --- | --- |
| `app.py` | The web server. Every request goes through `handle()`. |
| `profile_data.py` | Everything the page says about the person. |
| `templates/` | The HTML: page layout, home page, "not found" page, and one file for each kind of card. |
| `static/` | Styles (`style.css`), font, pictures and icons. |
| `tests/` | The tests. |
| `CLAUDE.md`, `.claude/settings.json` | Project rules and settings for Claude Code. |

## Not working yet

The contact form is on the page, but nothing receives it. Sending a message opens the "not found" page, and the message is not saved.

## Credits

Icon sources and licenses are in `static/icons/LICENSE.txt`.
