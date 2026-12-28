#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python ] && .venv/bin/python -c 'import sys; raise SystemExit(not ((3,10) <= sys.version_info[:2] < (3,14)))'; then
    :
elif [ -e .venv ]; then
    echo "The existing .venv uses an incompatible Python version. Rename it, then run this script again." >&2
    exit 1
elif command -v python3.12 >/dev/null 2>&1; then
    python3.12 -m venv .venv
elif command -v uv >/dev/null 2>&1; then
    uv venv --python 3.12 .venv
else
    echo "Install Python 3.12 or uv, then create .venv with Python 3.12." >&2
    exit 1
fi
if command -v uv >/dev/null 2>&1; then
    uv pip install --python .venv/bin/python -r requirements-studio.txt
else
    .venv/bin/python -m pip install -r requirements-studio.txt
fi
.venv/bin/python -c "import fastapi, psycopg, crewai, web.api"
echo "Launch the new studio with bash studio.sh"
