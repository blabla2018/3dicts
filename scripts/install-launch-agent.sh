#!/bin/sh

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
TEMPLATE_PATH="$REPO_DIR/launchd/com.anatoly.3dicts.plist.template"

LABEL=${LABEL:-com.anatoly.3dicts}
HOST_VALUE=${HOST:-127.0.0.1}
PORT_VALUE=${PORT:-5002}
DEFAULT_PYTHON_BIN="$REPO_DIR/.venv/bin/python"
if [ -z "${PYTHON_BIN:-}" ] && [ -x "$DEFAULT_PYTHON_BIN" ]; then
    PYTHON_BIN="$DEFAULT_PYTHON_BIN"
else
    PYTHON_BIN=${PYTHON_BIN:-$(command -v python3)}
fi
BIND_VALUE="$HOST_VALUE:$PORT_VALUE"
LOG_DIR=${LOG_DIR:-"$HOME/Library/Logs/3dicts"}
LOG_FILE=${LOG_FILE:-"$LOG_DIR/3dicts.log"}
PLIST_PATH=${PLIST_PATH:-"$HOME/Library/LaunchAgents/$LABEL.plist"}
DOMAIN="gui/$(id -u)"
SERVICE_TARGET="$DOMAIN/$LABEL"

if [ ! -x "$PYTHON_BIN" ]; then
    echo "python executable not found: $PYTHON_BIN" >&2
    exit 1
fi

if [ ! -f "$REPO_DIR/app.py" ]; then
    echo "app.py not found: $REPO_DIR/app.py" >&2
    exit 1
fi

if ! "$PYTHON_BIN" -c "import gunicorn" >/dev/null 2>&1; then
    echo "gunicorn is not installed in: $PYTHON_BIN" >&2
    echo "Create the project environment and install dependencies first:" >&2
    echo "python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt" >&2
    exit 1
fi

mkdir -p "$(dirname "$PLIST_PATH")" "$LOG_DIR"

python3 - "$TEMPLATE_PATH" "$PLIST_PATH" "$LABEL" "$PYTHON_BIN" "$REPO_DIR" "$BIND_VALUE" "$LOG_FILE" <<'PY'
import sys
from pathlib import Path

template_path = Path(sys.argv[1])
output_path = Path(sys.argv[2])
replacements = {
    "__LABEL__": sys.argv[3],
    "__PYTHON_BIN__": sys.argv[4],
    "__WORKDIR__": sys.argv[5],
    "__BIND__": sys.argv[6],
    "__LOG_FILE__": sys.argv[7],
}

content = template_path.read_text()
for old, new in replacements.items():
    content = content.replace(old, new)
output_path.write_text(content)
PY

launchctl bootout "$DOMAIN" "$PLIST_PATH" >/dev/null 2>&1 || true
launchctl bootstrap "$DOMAIN" "$PLIST_PATH"
launchctl enable "$SERVICE_TARGET" >/dev/null 2>&1 || true
launchctl kickstart -k "$SERVICE_TARGET"

echo "Installed $LABEL"
echo "plist: $PLIST_PATH"
echo "log:   $LOG_FILE"
