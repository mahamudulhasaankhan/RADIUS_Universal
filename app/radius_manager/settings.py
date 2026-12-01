"""
Django settings for radius_manager project.

Configuration is environment-driven. Secrets must never be committed:
supported variables are documented in `.env.example` and written by
`deploy.sh` to `<project>/.env` at install time.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {'1', 'true', 'yes', 'on'}


def _env_list(name, default=''):
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(',') if item.strip()]


SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'insecure-dev-key-change-me')
DEBUG = _env_bool('DJANGO_DEBUG', False)
ALLOWED_HOSTS = _env_list('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1')
CSRF_TRUSTED_ORIGINS = _env_list('DJANGO_CSRF_TRUSTED_ORIGINS', '')

INSTALLED_APPS = [
    'jazzmin',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'radius_auth',  # Our app
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'radius_auth.middleware.IPAllowlistMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

try:  # whitenoise is installed by deploy.sh; keep local dev optional
    import whitenoise  # noqa: F401
    _HAS_WHITENOISE = True
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
except ImportError:  # pragma: no cover - depends on local env
    _HAS_WHITENOISE = False

# Admin mounted at root (no /admin/ prefix)
LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

ROOT_URLCONF = 'radius_manager.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'radius_manager.wsgi.application'

# ── Database ─────────────────────────────────────────────────────────
# MySQL in production (deploy.sh sets DJANGO_DB_*); SQLite fallback keeps
# `manage.py check` / tests usable without a database server.
_DB_ENGINE = os.environ.get(
    'DJANGO_DB_ENGINE',
    'django.db.backends.mysql' if os.environ.get('DJANGO_DB_NAME') else 'django.db.backends.sqlite3',
)

if _DB_ENGINE == 'django.db.backends.sqlite3':
    DATABASES = {
        'default': {
            'ENGINE': _DB_ENGINE,
            'NAME': os.environ.get('DJANGO_DB_NAME', str(BASE_DIR / 'db.sqlite3')),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': _DB_ENGINE,
            'NAME': os.environ.get('DJANGO_DB_NAME', 'radius'),
            'USER': os.environ.get('DJANGO_DB_USER', 'radius'),
            'PASSWORD': os.environ.get('DJANGO_DB_PASSWORD', ''),
            'HOST': os.environ.get('DJANGO_DB_HOST', 'localhost'),
            'PORT': os.environ.get('DJANGO_DB_PORT', '3306'),
            'OPTIONS': {'charset': 'utf8mb4'},
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = os.environ.get('DJANGO_TIME_ZONE', 'Asia/Dhaka')
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = os.environ.get('DJANGO_STATIC_ROOT', str(BASE_DIR / 'staticfiles'))

if _HAS_WHITENOISE:
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {
            # Non-manifest storage avoids 500s when a template references a
            # directory-like path (e.g. jazzmin's vendor/bootswatch) that is
            # not in the collectstatic manifest.
            'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
        },
    }

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ── TLS / reverse-proxy awareness (enable when served over HTTPS) ────
if _env_bool('DJANGO_BEHIND_TLS_PROXY', False):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

JAZZMIN_SETTINGS = {
    "site_title": "RADIUS Manager",
    "site_header": "RADIUS Manager",
    "site_brand": "RADIUS Manager",
    "welcome_sign": "Welcome to RADIUS Management Portal",
    "copyright": "RADIUS Network Management",

    "show_sidebar": True,
    "navigation_expanded": True,
    "show_ui_builder": False,
    "show_theme_chooser": False,

    "search_model": [
        "radius_auth.RadUser",
        "radius_auth.Nas",
        "radius_auth.RadAcct",
    ],

    "icons": {
        "radius_auth": "fas fa-network-wired",
        "radius_auth.raduser": "fas fa-users",
        "radius_auth.onlinesession": "fas fa-wifi",
        "radius_auth.radacct": "fas fa-history",
        "radius_auth.nas": "fas fa-server",
        "radius_auth.devicegroup": "fas fa-layer-group",
        "radius_auth.naspermission": "fas fa-user-shield",
        "radius_auth.callingstationid": "fas fa-network-wired",
        "radius_auth.radgroupreply": "fas fa-sliders-h",
        "auth.user": "fas fa-user",
        "auth.group": "fas fa-users-cog",
    },

    "order_with_respect_to": [
        "radius_auth",
        "radius_auth.raduser",
        "radius_auth.onlinesession",
        "radius_auth.radacct",
        "radius_auth.nas",
        "radius_auth.devicegroup",
        "radius_auth.naspermission",
        "radius_auth.callingstationid",
        "radius_auth.radgroupreply",
        "auth",
    ],

    "default_icon_parents": "fas fa-folder",
    "default_icon_children": "fas fa-circle",

    "related_modal_active": True,
    "changeform_format": "horizontal_tabs",
    "use_google_fonts_cdn": False,
}

JAZZMIN_UI_TWEAKS = {
    "theme": "cosmo",

    # Navbar
    "navbar": "navbar-dark",
    "navbar_theme": "navbar-primary",
    "navbar_fixed": True,

    # Sidebar
    "sidebar": "sidebar-dark-primary",
    "sidebar_fixed": True,
    "sidebar_nav_small_text": False,
    "sidebar_nav_child_indent": True,
    "sidebar_nav_compact_style": True,
    "sidebar_nav_legacy_style": False,
    "sidebar_nav_flat_style": True,

    # Footer
    "footer_fixed": False,

    # Content
    "body_small_text": False,
    "brand_small_text": False,

    # Actions
    "actions_sticky_top": True,
    "custom_css": "radius_auth/css/admin-custom.css",
    # Profile dropdown visibility
    "navbar_small_text": False,
    "no_navbar_border": False,
}
