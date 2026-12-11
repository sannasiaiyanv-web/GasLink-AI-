
"""
Django settings for GasLink AI (lpg_system).

Generated using Django 6.0.6.
"""

import os
from pathlib import Path
from dotenv import load_dotenv


# Base directory and environment configuration
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)


# Security configuration
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

DEBUG = False

ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
    "karl-anywhere-coal-historic.trycloudflare.com",
]

CSRF_TRUSTED_ORIGINS = [
    "https://karl-anywhere-coal-historic.trycloudflare.com",
]

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True


# Application definition
INSTALLED_APPS = [
    # Real-time WebSocket support
    'daphne',
    'channels',

    # Django default apps
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Project apps
    'accounts',
    'products',
    'orders',
    'recommendations',
    'reports',
    'notifications.apps.NotificationsConfig',
    'payments',
]


MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


ROOT_URLCONF = 'lpg_system.urls'


TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [
            BASE_DIR / 'templates',
        ],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]


# WSGI and ASGI applications
WSGI_APPLICATION = 'lpg_system.wsgi.application'
ASGI_APPLICATION = 'lpg_system.asgi.application'


# PostgreSQL database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'lpg_db',
        'USER': 'lpg_user',
        'PASSWORD': os.environ["DB_PASSWORD"],
        'HOST': 'localhost',
        'PORT': '5432',
    }
}


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kuala_Lumpur'

USE_I18N = True
USE_TZ = True


# Static files
STATIC_URL = '/static/'

STATIC_ROOT = BASE_DIR / 'staticfiles'

STATICFILES_DIRS = [
    BASE_DIR / 'static',
]


# Login and logout redirects
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'customer_dashboard'
LOGOUT_REDIRECT_URL = 'login'


# Real-time WebSocket channel layer
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels.layers.InMemoryChannelLayer',
    },
}


# =====================================================
# GASLINK AI - EMAIL NOTIFICATIONS (BREVO SMTP)
# =====================================================

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

EMAIL_HOST = os.getenv(
    "BREVO_SMTP_HOST",
    "smtp-relay.brevo.com"
)

# Enable automatic email notifications
GASLINK_EMAIL_NOTIFICATIONS_ENABLED = os.getenv(
    "GASLINK_EMAIL_NOTIFICATIONS_ENABLED",
    "false"
).strip().lower() in {"1", "true", "yes", "on"}


EMAIL_PORT = int(
    os.getenv("BREVO_SMTP_PORT", "587")
)


# STARTTLS encryption
EMAIL_USE_TLS = True
EMAIL_USE_SSL = False


# Brevo SMTP credentials
EMAIL_HOST_USER = os.getenv("BREVO_SMTP_LOGIN", "")
EMAIL_HOST_PASSWORD = os.getenv("BREVO_SMTP_KEY", "")


# Verified sender address
BREVO_SENDER_EMAIL = os.getenv("BREVO_SENDER_EMAIL", "")

DEFAULT_FROM_EMAIL = (
    f"GasLink AI <{BREVO_SENDER_EMAIL}>"
    if BREVO_SENDER_EMAIL
    else ""
)


# Network timeout
EMAIL_TIMEOUT = 15


# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# Admin notification recipients
GASLINK_ADMIN_NOTIFICATION_USERS = ["admin"]
