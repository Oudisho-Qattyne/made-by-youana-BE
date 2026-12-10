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

## Deploy to Render (Docker)

The `Dockerfile` is at the repo root, so in Render choose **Docker**,
Dockerfile path `Dockerfile`, context `.`, health check `/api/health/`.
Set `config.settings.prod` and the env vars from `.env.example`
(`DATABASE_URL` from Supabase, the S3 storage values, hosts and origins).
The container runs `migrate` and collects static files on start.

## Main settings

Site name, logo, splash video, contacts, announcement, currency and delivery
fee live in the admin at `/admin/settings` and are read by the storefront
through `GET /api/site/`.

The storefront lives in a separate repo: made-by-youana-FE.
