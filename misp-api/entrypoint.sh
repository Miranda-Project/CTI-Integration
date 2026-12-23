#!/bin/sh
set -eu

# Prefer gunicorn if available
python - <<'PY'
import importlib.util, sys
sys.exit(0 if importlib.util.find_spec("gunicorn") else 1)
PY
if [ $? -eq 0 ]; then
  exec gunicorn --worker-tmp-dir /dev/shm \
    --workers "${WORKERS:-2}" --threads "${THREADS:-2}" \
    --timeout "${TIMEOUT:-60}" \
    --bind "0.0.0.0:${PORT:-8000}" \
    "${APP_MODULE:-misp_api.main:app}"
fi

# Else run as plain Python script if present
if [ -f "${APP_FILE:-misp_api/main.py}" ]; then
  exec python "${APP_FILE:-misp_api/main.py}"
fi

# Else try Flask dev server
if [ -n "${FLASK_APP:-}" ]; then
  exec flask run --host=0.0.0.0 --port="${PORT:-8000}"
fi

echo "❌ Could not determine how to start the app." >&2
exit 1
