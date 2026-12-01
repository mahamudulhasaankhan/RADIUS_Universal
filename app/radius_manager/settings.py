"""
Django settings for radius_manager project.
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = 'django-insecure-ChangeThisInProduction'
DEBUG = True
ALLOWED_HOSTS = ['*']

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
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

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

# Database - MySQL connection

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
# ===== injected by deploy.sh =====
SECRET_KEY = 'REDACTED'
TIME_ZONE = 'Asia/Dhaka'
USE_TZ = True
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'radius',
        'USER': 'radius',
        'PASSWORD': 'REDACTED',
        'HOST': 'localhost',
        'PORT': '3306',
        'OPTIONS': {'charset': 'utf8mb4'},
    }
}
ALLOWED_HOSTS = ['*']
STATIC_ROOT = '/opt/radius_manager/staticfiles'
MIDDLEWARE = ['whitenoise.middleware.WhiteNoiseMiddleware'] + MIDDLEWARE
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'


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

#JAZZMIN_UI_TWEAKS = {
#    "theme": "cosmo",
#    "navbar": "navbar-dark",
#    "navbar_theme": "navbar-primary",
#    "sidebar": "sidebar-dark-primary",
#    "sidebar_nav_compact_style": True,
#    "sidebar_nav_child_indent": True,
#    "sidebar_nav_flat_style": True,
#    "navbar_fixed": True,
#    "sidebar_fixed": True,
#    "actions_sticky_top": True,
#}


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
