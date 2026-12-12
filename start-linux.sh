#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
if ! cmp -s requirements.txt .venv/deps-installed; then
    .venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
    cp requirements.txt .venv/deps-installed
fi
exec .venv/bin/python -B app.py
