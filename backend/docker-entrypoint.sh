#!/usr/bin/env bash
# api      bring the database to the newest version, then serve on port 8000
# worker   the background process
# migrate  only the database
# Anything else runs as it is.
set -euo pipefail

case "${1:-api}" in
  api)
    # Safe with several copies: they wait for each other (alembic/env.py).
    alembic upgrade head
    # The app reads X-Forwarded-For itself (TRUSTED_PROXY_HOPS). WEB_CONCURRENCY sets the
    # number of processes. No access log: its lines would hold people's coordinates.
    # Live lines carry short words only: small frames, and no packing, which takes memory.
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-proxy-headers --no-access-log \
      --ws-max-size 16384 --ws-per-message-deflate false
    ;;
  worker) exec python -m app.worker ;;
  migrate) exec alembic upgrade head ;;
  *) exec "$@" ;;
esac
