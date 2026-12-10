"""Local development settings — sqlite unless DATABASE_URL says otherwise."""
from .base import *  # noqa: F401,F403

DEBUG = True
SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-secret-key-change-me")  # noqa: F405
ALLOWED_HOSTS = env_list(  # noqa: F405
    "DJANGO_ALLOWED_HOSTS", ["localhost", "127.0.0.1", "0.0.0.0", "[::1]"]
)

# Vite dev server + the registered preview origin.
CORS_ALLOWED_ORIGINS = env_list(  # noqa: F405
    "DJANGO_CORS_ALLOWED_ORIGINS",
    [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
)
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS

# The browsable API is useful locally only.
REST_FRAMEWORK = {  # noqa: F405
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ),
}

if not env("DATABASE_URL"):  # noqa: F405
    print("⚠  made by youana: using local sqlite (backend/db.sqlite3).")

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
