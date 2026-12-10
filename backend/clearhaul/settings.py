import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BASE_DIR.parent
load_dotenv(PROJECT_DIR / ".env")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "clearhaul-local-development-only")
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
    "testserver",
    ".vercel.app",
    *filter(None, os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")),
]
ROOT_URLCONF = "clearhaul.urls"
WSGI_APPLICATION = "clearhaul.wsgi.application"
INSTALLED_APPS = ["django.contrib.staticfiles", "rest_framework", "planner"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [PROJECT_DIR / "frontend" / "dist"],
        "APP_DIRS": True,
    }
]
DATABASES = {}
USE_TZ = True
TIME_ZONE = "UTC"
APPEND_SLASH = False
STATIC_URL = "/assets/"
STATIC_ROOT = PROJECT_DIR / "staticfiles"
STATICFILES_DIRS = [PROJECT_DIR / "frontend" / "dist" / "assets"] if (
    PROJECT_DIR / "frontend" / "dist" / "assets"
).is_dir() else []
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "EXCEPTION_HANDLER": "planner.views.exception_handler",
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": "30/min"},
}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
TOMTOM_API_KEY = os.environ.get("TOMTOM_API_KEY", "")


def bounded_limit(name, maximum):
    try:
        return min(maximum, max(1, int(os.environ.get(name, str(maximum)))))
    except ValueError:
        return maximum


TOMTOM_REQUESTS_PER_MINUTE = bounded_limit("TOMTOM_REQUESTS_PER_MINUTE", 6)
TOMTOM_REQUESTS_PER_DAY = bounded_limit("TOMTOM_REQUESTS_PER_DAY", 120)
DATA_UPLOAD_MAX_MEMORY_SIZE = 20_000
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
