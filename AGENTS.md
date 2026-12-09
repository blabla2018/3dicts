# Repository Guidelines

## Project Structure & Module Organization

`app.py` is the single Flask application: it fetches, sanitizes, caches, and
proxies dictionary content. HTML shells live in `templates/` (`index.html`,
`help.html`, `settings.html`). Browser code and styling are in `static/`, with
`static/index.js` and `static/index.css` serving the main UI. Keep small
deployment helpers in `scripts/` and LaunchAgent templates in `launchd/`.
Place Python regression tests in `tests/`.

## Build, Test, and Development Commands

Create a local environment and install runtime dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run locally at `http://127.0.0.1:5002/` with `python app.py`; use
`FLASK_DEBUG=1 python app.py` during development, or `PORT=5003 python app.py`
to choose a port. Run the full test suite with:

```bash
python -m unittest discover -s tests
```

For a production-like container, use `docker build -t 3dicts .` followed by
`docker run -p 5002:5002 3dicts`.

## Coding Style & Naming Conventions

Follow the existing Python style: four-space indentation, `snake_case` for
functions and variables, `UPPER_SNAKE_CASE` for configuration constants, and
short docstrings for non-obvious helpers. Keep proxy security checks explicit
and narrowly scoped to the supported dictionary hosts. Use descriptive
lowercase, hyphen-free static filenames; prefer extending `index.js` and
`index.css` over creating overlapping UI entry points. No formatter or linter
is configured, so preserve surrounding formatting and avoid unrelated rewrites.

## Testing Guidelines

Tests use the standard-library `unittest` framework and are named
`tests/test_*.py`; test methods begin with `test_`. Add focused regression
coverage for route behavior, sanitization, proxy validation, caching, or
compression whenever altering those paths. Avoid tests that depend on live
dictionary sites; use Flask's `app.test_client()` and direct helper calls.

## Commit & Pull Request Guidelines

Recent commits use imperative, concise subjects such as `Enhance search overlay
behavior...` and `Refactor: Consolidate JavaScript files...`. Write one focused
subject per change and explain user-visible behavior or security implications in
the PR description. Link related issues when available, list tests run, and add
desktop/mobile screenshots for UI changes. Do not commit local environments,
LaunchAgent-generated files, or secrets.
