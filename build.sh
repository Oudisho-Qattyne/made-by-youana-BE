#!/usr/bin/env bash
# Render build script for the made by youana API (native Python runtime).
set -o errexit

pip install -r requirements.txt

# WhiteNoise serves these from STATIC_ROOT.
python manage.py collectstatic --noinput

# The database is Supabase Postgres; DATABASE_URL must be set.
python manage.py migrate --noinput
