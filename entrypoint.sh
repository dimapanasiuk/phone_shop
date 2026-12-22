#!/bin/sh
set -eu

case "${1:-app}" in
  migrate)
    alembic upgrade head
    ;;
  app)
    exec uvicorn main:app --host 0.0.0.0 --port 8000 --proxy-headers
    ;;
  *)
    echo "Usage: entrypoint.sh [migrate|app]"
    exit 1
    ;;
esac
