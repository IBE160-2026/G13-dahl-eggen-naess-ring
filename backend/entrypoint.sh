#!/bin/sh
# Waits for the database, migrates it, then starts one Uvicorn worker (AD-3, AD-14).
# The app never migrates in its own startup.
set -e

python -m app.cli schema wait
python -m app.cli schema upgrade

exec uvicorn --factory app.main:make_app \
    --host 0.0.0.0 --port 8000 \
    --workers 1 --no-access-log
