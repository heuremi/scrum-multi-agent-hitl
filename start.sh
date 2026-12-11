#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

API_URL=http://127.0.0.1:8000/openapi.json
API_WAIT_SECONDS=90
REQUIREMENTS_STAMP=.venv/requirements.sha256
PACKAGE_LOCK_STAMP=frontend/node_modules/.package-lock.sha256

fail() {
    echo "$1" >&2
    exit 1
}

file_hash() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | cut -d ' ' -f 1
    else
        shasum -a 256 "$1" | cut -d ' ' -f 1
    fi
}

stamp_matches() {
    [ "$(cat "$1" 2>/dev/null)" = "$2" ]
}

find_python() {
    for candidate in python3.12 python3 python; do
        if command -v "$candidate" >/dev/null 2>&1 \
            && [ "$("$candidate" -c 'import sys; print(sys.version_info >= (3, 12))' 2>/dev/null)" = True ]; then
            echo "$candidate"
            return 0
        fi
    done
    return 1
}

venv_python() {
    if [ -x .venv/bin/python ]; then
        echo .venv/bin/python
    elif [ -x .venv/Scripts/python.exe ]; then
        echo .venv/Scripts/python.exe
    else
        return 1
    fi
}

[ -f .env ] || fail "No .env file: copy your team's .env into $(pwd)."

if ! python=$(venv_python); then
    base_python=$(find_python) || fail "Python 3.12 or later is required: install it and run this script again."
    echo "Creating the virtual environment (.venv)..."
    if ! "$base_python" -m venv .venv; then
        rm -rf .venv
        fail "Could not create the virtual environment (on Debian or Ubuntu, install python3.12-venv)."
    fi
    python=$(venv_python)
fi

requirements_hash=$(file_hash requirements.txt)
if ! stamp_matches "$REQUIREMENTS_STAMP" "$requirements_hash"; then
    echo "Installing the Python dependencies..."
    "$python" -m pip install --disable-pip-version-check -r requirements.txt
    printf '%s' "$requirements_hash" > "$REQUIREMENTS_STAMP"
fi

command -v node >/dev/null 2>&1 || fail "Node.js is required: install it from https://nodejs.org and run this script again."
node_version=$(node --version)
node_version=${node_version#v}
node_major=${node_version%%.*}
node_minor=${node_version#*.}
node_minor=${node_minor%%.*}
if ! { [ "$node_major" -ge 24 ] || { [ "$node_major" -eq 22 ] && [ "$node_minor" -ge 22 ]; }; }; then
    fail "Node.js $node_version is installed; the frontend needs 22 (from 22.22) or 24 and later."
fi

package_lock_hash=$(file_hash frontend/package-lock.json)
if ! stamp_matches "$PACKAGE_LOCK_STAMP" "$package_lock_hash"; then
    echo "Installing the frontend dependencies..."
    (cd frontend && npm ci)
    printf '%s' "$package_lock_hash" > "$PACKAGE_LOCK_STAMP"
fi

command -v opencode >/dev/null 2>&1 \
    || echo "OpenCode is not installed: the Developer will not work until you install it." >&2

echo "Starting the API..."
"$python" main.py api &
api_pid=$!

stop_api() {
    kill "$api_pid" 2>/dev/null || return 0
    for _ in 1 2 3 4 5 6 7 8 9 10; do
        kill -0 "$api_pid" 2>/dev/null || return 0
        sleep 0.5
    done
    kill -9 "$api_pid" 2>/dev/null || true
}
trap stop_api EXIT
trap 'exit 130' INT TERM

SECONDS=0
until "$python" -c "import urllib.request; urllib.request.urlopen('$API_URL', timeout=2)" 2>/dev/null; do
    kill -0 "$api_pid" 2>/dev/null || fail "The API stopped before it was ready: read the message above."
    [ "$SECONDS" -lt "$API_WAIT_SECONDS" ] || fail "The API did not answer in $API_WAIT_SECONDS seconds."
    sleep 0.5
done

echo "Starting the frontend. Ctrl+C stops the frontend and the API."
cd frontend
npm run dev -- --open
