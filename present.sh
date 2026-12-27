#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then
  interpreter=.venv/bin/python
else
  interpreter=python
fi
exec "$interpreter" -m streamlit run demo.py --server.address 127.0.0.1 --server.port 8507 --server.headless true --browser.gatherUsageStats false
