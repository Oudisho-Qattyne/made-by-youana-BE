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

## Deploy to Render (Python web service)

Deploy this repo as a normal Render **Web Service**. It does not use a
Blueprint.

1. Render Dashboard -> New -> Web Service. Pick this repo.
2. Language: **Python 3**. Branch: `main`. Region: Frankfurt.
3. Build command: `./build.sh`
4. Start command: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
5. Health check path: `/api/health/`
6. Add the env vars from `.env.example`. Required:
   `DJANGO_SETTINGS_MODULE=config.settings.prod`,
   `DJANGO_SECRET_KEY` (long random value),
   `DJANGO_ALLOWED_HOSTS` (the onrender.com host),
   `DJANGO_CORS_ALLOWED_ORIGINS` and `DJANGO_CSRF_TRUSTED_ORIGINS`
   (the frontend URL).
   Optional: `DATABASE_URL` (Supabase Postgres, add `?sslmode=require`) and the
   five S3 storage values. Without `DATABASE_URL` the app uses sqlite on the
   container disk.

   With Supabase Storage, make the bucket public. Public file URLs are built
   from `AWS_S3_ENDPOINT_URL` automatically, so images load without a
   signature.
7. Click **Create Web Service**.

Python version comes from `.python-version` (`3.12`). Gunicorn comes from
`requirements.txt`, so `build.sh` installs it.

After the first deploy, open the service Shell and run
`python manage.py seed_catalog`.

The first deploy creates the owner login with `ensure_owner`:
`owner@madebyyouana.com` / `Youana-Owner-2026!`. Change it on the live shop.
Override the defaults with `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD`
and `DJANGO_SUPERUSER_NAME`, or run
`python manage.py ensure_owner --password 'new-pass' --reset-password`.

## Main settings

Site name, logo, splash video, contacts, announcement, currency and delivery
fee live in the admin at `/admin/settings` and are read by the storefront
through `GET /api/site/`.

The storefront lives in a separate repo: made-by-youana-FE.
