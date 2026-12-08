#!/bin/sh
# Waits for the database, migrates it, then starts one Uvicorn worker (AD-3, AD-14).
# The app never migrates in its own startup. In the playtest Railway's preDeploy
# (.railway/railway.ts) migrates once per deploy, so the entrypoint doesn't: the old and
# the new instance overlap during a deploy (Story 1.9). Instead it refuses to start unless
# the schema is at the code's head, so a skipped preDeploy fails the deploy (and Railway
# keeps the old one) rather than running new code on an old schema.
# Locally it then seeds an empty database with the test users (Story 2.9); a failed seed
# is logged and Uvicorn still starts, since pytest catches a broken seed before a merge.
# Given arguments (a preDeploy command Railway passes to the entrypoint, or a one-off
# command), it runs exactly those and nothing else.
set -e

if [ "$#" -gt 0 ]; then
    exec "$@"
fi

python -m app.cli schema wait
if [ "${APP_ENV:-}" = "playtest" ]; then
    python -m app.cli schema check-head
else
    python -m app.cli schema upgrade
fi

if [ "${APP_ENV:-}" = "local" ]; then
    python -m app.cli seed --if-empty || echo "seed: failed; starting without the test users"
fi

# PORT is Railway's (.railway/railway.ts sets it, and its healthcheck calls it); 8000 elsewhere.
exec uvicorn --factory app.main:make_app \
    --host 0.0.0.0 --port "${PORT:-8000}" \
    --workers 1 --no-access-log
