#!/usr/bin/env bash
# Render build script for the made by youana API (native Python runtime).
set -o errexit

# collectstatic reads the production settings, which demand these values.
# Use placeholders for the build only; the running server still needs the real
# values and fails at start if they are missing.
export DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:-build-only}"
export DJANGO_ALLOWED_HOSTS="${DJANGO_ALLOWED_HOSTS:-localhost}"

pip install -r requirements.txt

# WhiteNoise serves these from STATIC_ROOT.
python manage.py collectstatic --noinput

# The database is Supabase Postgres; DATABASE_URL must be set.
python manage.py migrate --noinput

# First deploy: create the owner login. Does nothing if it already exists.
python manage.py ensure_owner
