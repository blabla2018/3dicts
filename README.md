# 3dicts

`3dicts` is a small web app for comparing English dictionary entries from three sources in one place:

- Longman
- Cambridge
- Oxford

Search once and read the same word across all three dictionaries without opening multiple tabs.

## What It Does
- shows cleaned dictionary entries in one interface
- keeps navigation inside the app
- supports pronunciation audio
- stores recent words locally in the browser
- works on desktop and mobile
- supports PWA installation on iPhone/iPad

## Layout

### Desktop
- Wide window: all three dictionaries are visible at once.
- Narrow window: one dictionary is visible at a time.
- `/` opens search.
- `Space` plays pronunciation.
- `Escape` closes search.
- `←` and `→` switch dictionaries in narrow mode.

### Mobile
- One dictionary is visible at a time.
- Swipe left and right to switch dictionaries.
- A floating round search button opens full-screen search.
- Mobile loads the current dictionary first and loads the others on demand.

## Settings
The app includes a dedicated settings page with:

- auto-play pronunciation
- per-dictionary scale:
  - Longman
  - Cambridge
  - Oxford
- calibration mode for quick mobile tuning

## Missing Words
If a word is not found, the app shows either:

- the dictionary’s suggestion state, when available
- or a minimal built-in status page such as `Not found` or `Not available`

## Local Storage
The app stores user-specific state in the browser, including:

- recent search history
- current dictionary in narrow/mobile mode
- search draft
- dictionary scale settings
- calibration mode
- floating search button position
- pronunciation auto-play preference

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5002/`.

For development:

```bash
FLASK_DEBUG=1 python app.py
```

For a custom port:

```bash
PORT=5003 python app.py
```

On macOS, install a user LaunchAgent with:

```bash
sh scripts/install-launch-agent.sh
```

It generates `~/Library/LaunchAgents/com.anatoly.3dicts.plist`, runs the app through `gunicorn`, and writes logs to `~/Library/Logs/3dicts/3dicts.log`.

## Docker
Build and run:

```bash
docker build -t 3dicts .
docker run -p 5002:5002 3dicts
```

## Hosted App

The app is also deployed at https://dict-142151613861.europe-west1.run.app/.

- Google Cloud project: `project-03236f6b-2503-4444-8e7`
- Cloud Run service: `dict`, region: `europe-west1` (Belgium)
- Request-based billing, minimum 0 and maximum 1 instance, 1 vCPU, 256 MiB RAM
- Continuous deployment from `blabla2018/3dicts` through Cloud Build

The billing account has a monthly €3 alert budget for all services. A separate
monthly €2 spend cap, `3dicts Cloud Run monthly cap`, pauses Cloud Run usage in
this project when its threshold is exceeded and resets at the start of the next
month. This leaves some room for builds and image storage. Enforcement can be
delayed, and the Cloud Run cap does not cover other services, so these settings
do not guarantee a €3 maximum bill.

Search history and settings belong to each browser and site address; they do not
automatically transfer from localhost to the hosted app or between devices.
Before removing the local installation, check search and pronunciation from the
other laptop and stop the `com.anatoly.3dicts` LaunchAgent, which uses this checkout.
