# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

3dicts is a Flask web app that proxies and aggregates dictionary entries from Oxford, Cambridge, and Longman into a single comparison interface. It scrapes external dictionary sites, sanitizes their HTML, and presents them side-by-side.

## Development Commands

```bash
# Setup
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run (dev with hot reload)
FLASK_DEBUG=1 python app.py

# Custom port
PORT=5003 python app.py

# Docker
docker build -t 3dicts .
docker run -p 5002:5002 3dicts

# macOS LaunchAgent (background daemon)
sh scripts/install-launch-agent.sh
```

Default: `http://127.0.0.1:5002`. No test suite or linter configured.

## Architecture

### Backend (`app.py`)

Single-file Flask app. Core pipeline for each dictionary:
1. Fetch the dictionary page via `httpx`
2. Extract the relevant content `<div>` with BeautifulSoup (`get_dictionary_content_div`)
3. Strip ads/scripts/iframes (`clean_html`)
4. Rewrite relative URLs to go through the `/proxy` route (`modify_html`)
5. Inject browser-side CSS/JS for interactivity

Routes:
- `GET /` — main search UI (`?word=` param)
- `GET /proxy` — transparent HTTP proxy for dictionary assets and pages, with HTML sanitization
- `GET /help`, `GET /settings` — static info pages

### Frontend (`static/index.js`)

~1200-line vanilla JS file. Key responsibilities:
- **Dictionary navigation**: left/right arrows (desktop), swipe gestures (mobile), URL hash state
- **Search overlay**: triggered by `/`, Space, or FAB tap; shows history from `localStorage`
- **Autocomplete**: fetches from dictionary sites; 10 items desktop / 12 mobile
- **Scaling**: per-dictionary zoom stored in `localStorage`
- **Audio**: pronunciation playback with auto-play toggle
- **Mobile gestures**: swipe-to-navigate (threshold: 50px horizontal), pull-to-open-search (72px vertical)

All user preferences live in `localStorage` (history, current dictionary, scales, autoPlay, FAB position, calibration mode).

### Templates (`templates/`)

Jinja2 templates. `index.html` is the main shell; dictionary content is loaded dynamically into iframes or injected `<div>` elements via the proxy route.

### Supported Dictionaries

| ID | Site |
|----|------|
| longman | `ldoceonline.com` |
| cambridge | `dictionary.cambridge.org` |
| oxford | `oxfordlearnersdictionaries.com` |

### Version

Auto-generated as `yy.mm.dd` from the current date, or overridden by `APP_VERSION` env var.
