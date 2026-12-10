# made-by-youana-BE

Django REST Framework API for the "made by youana" handmade bracelet shop.

Orders are cash on delivery. There is no payment gateway and no card data
anywhere in this project.

## Run locally

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
cp .env.example .env          # optional; blank DATABASE_URL means sqlite
.venv/Scripts/python.exe manage.py migrate
.venv/Scripts/python.exe manage.py seed_catalog
.venv/Scripts/python.exe manage.py runserver 127.0.0.1:8000
```

On Linux/macOS use `.venv/bin/python`.

## Test

```bash
.venv/Scripts/python.exe manage.py test accounts catalog cart orders site_settings.tests
```

The app label is `site`, so `manage.py test site` finds no tests.

## Deploy to Render (Python runtime)

This repo deploys with Render's native Python runtime, not Docker.
`render.yaml` sets everything up:

- Build: `./build.sh` (installs requirements, collects static files, runs migrations)
- Start: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
- Health check: `/api/health/`
- Python version: `.python-version` (`3.12`)

To deploy by hand: New -> Web Service, Language **Python 3**, build command
`./build.sh`, start command
`gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`. Set the env vars from
`.env.example` (the S3 storage values, hosts and origins). `DATABASE_URL` is
optional: with Supabase it is used, without it the app uses sqlite on the
container disk. Gunicorn is in `requirements.txt`, so `build.sh` installs it.

## Main settings

Site name, logo, splash video, contacts, announcement, currency and delivery
fee live in the admin at `/admin/settings` and are read by the storefront
through `GET /api/site/`.

The storefront lives in a separate repo: made-by-youana-FE.
