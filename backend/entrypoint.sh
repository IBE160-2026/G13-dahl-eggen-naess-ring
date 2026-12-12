#!/bin/sh
# Waits for the database, migrates it, then starts one Uvicorn worker (AD-3, AD-14).
# The app never migrates in its own startup. In the playtest Railway's preDeploy
# (.railway/railway.ts) migrates once per deploy, so the entrypoint doesn't: the old and
# the new instance overlap during a deploy (Story 1.9). Instead it refuses to start unless
# the schema is at the code's head, so a skipped preDeploy fails the deploy (and Railway
# keeps the old one) rather than running new code on an old schema.
# Locally it then runs the test users' seed (Story 2.9) in the background on every start,
# and starts Uvicorn at once: playing every seeded life takes a minute or more (Story 10.5
# added eight lives to month 59), and compose's health check must answer meanwhile, or a
# slow machine marks the stack unhealthy before it serves. `seed --if-empty` makes the test
# users that are missing and finishes the ones a stopped seed left unfinished; a player who
# signed up meanwhile doesn't stop it, and a finished test user is never reset. When the
# seed is done it prints «seed: finished in <n> s» (CI waits for it before the e2e run). A
# failed seed is logged and Uvicorn keeps running, since pytest catches a broken seed
# before a merge.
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
    (
        started=$(date +%s)
        python -m app.cli seed --if-empty || echo "seed: failed; the app runs without the test users"
        echo "seed: finished in $(( $(date +%s) - started )) s"
    ) &
fi

# PORT is Railway's (.railway/railway.ts sets it, and its healthcheck calls it); 8000 elsewhere.
exec uvicorn --factory app.main:make_app \
    --host 0.0.0.0 --port "${PORT:-8000}" \
    --workers 1 --no-access-log
