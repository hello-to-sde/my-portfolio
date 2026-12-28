# Portfolio website

- Plain Python 3, standard library only. No new packages.
- Run: `python app.py`, then open http://localhost:8000
- Test: `python -m unittest -v`
- Everything about the person is in `profile_data.py`.
- Every page goes through `handle()` in `app.py`, so tests don't need a running server.
- Pages are in `templates/`, all styles in `static/style.css`. Reuse the colours and the button that are there.
