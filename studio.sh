#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
export CREWAI_DISABLE_TELEMETRY=true OTEL_SDK_DISABLED=true CREWAI_TRACING_ENABLED=false CREWAI_DISABLE_TRACING=true
if [[ -z "${DATABASE_URL:-}" ]]; then
  db="${XDG_DATA_HOME:-$HOME/.local/share}/powerwise"
  mkdir -p "$db"
  chmod 700 "$db"
  if [[ ! -f "$db/pg/PG_VERSION" ]]; then
    initdb -D "$db/pg" -U powerwise --auth-local=trust --auth-host=reject --encoding=UTF8 --locale=C >/dev/null
  fi
  if ! pg_ctl -D "$db/pg" status >/dev/null; then
    pg_ctl -D "$db/pg" -l "$db/server.log" -o "-k '$db' -p 55481 -h ''" start
  fi
  export DATABASE_URL="dbname=postgres user=powerwise host='$db' port=55481"
fi
if [[ "${1:-}" == "--check" ]]; then exec .venv/bin/python -m web.check_db; fi
exec .venv/bin/python -m uvicorn web.api:app --host 127.0.0.1 --port "${POWERWISE_PORT:-8550}"
