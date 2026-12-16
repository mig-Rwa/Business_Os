import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
APP_ENV = os.environ.get('APP_ENV', '').strip().lower()
if not APP_ENV:
    raise ImproperlyConfigured('APP_ENV must be explicitly set')
FAKE_MODEL_MODE = os.environ.get('FAKE_MODEL_MODE', 'normal').strip().lower()
if FAKE_MODEL_MODE not in {'normal', 'fail', 'malformed'}:
    FAKE_MODEL_MODE = 'normal'
MODEL_ADAPTER = os.environ.get('MODEL_ADAPTER', 'fake').strip().lower()
if MODEL_ADAPTER not in {'fake', 'http'}:
    raise ImproperlyConfigured('MODEL_ADAPTER must be fake or http')
MODEL_ADAPTER_URL = os.environ.get('MODEL_ADAPTER_URL', '').strip()
try:
    MODEL_ADAPTER_TIMEOUT = float(os.environ.get('MODEL_ADAPTER_TIMEOUT', '5'))
except ValueError:
    raise ImproperlyConfigured('MODEL_ADAPTER_TIMEOUT must be a number') from None
if MODEL_ADAPTER_TIMEOUT <= 0:
    raise ImproperlyConfigured('MODEL_ADAPTER_TIMEOUT must be positive')
if MODEL_ADAPTER == 'http':
    if not MODEL_ADAPTER_URL:
        raise ImproperlyConfigured('MODEL_ADAPTER_URL is required when MODEL_ADAPTER=http')
    if APP_ENV == 'production' and not MODEL_ADAPTER_URL.startswith('https://'):
        raise ImproperlyConfigured('Production MODEL_ADAPTER_URL must use HTTPS')
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be provided through the environment')

DEBUG = APP_ENV == 'local'
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,[::1]').split(',')
    if host.strip()
]
if APP_ENV == 'production' and not os.environ.get('DJANGO_ALLOWED_HOSTS'):
    raise ImproperlyConfigured('DJANGO_ALLOWED_HOSTS must be configured in production')

if APP_ENV == 'production':
    if os.environ.get('DB_ENGINE', '').lower() != 'postgresql':
        raise ImproperlyConfigured('Production requires PostgreSQL; SQLite is forbidden')
    required_db = ('DB_NAME', 'DB_USER', 'DB_PASSWORD', 'DB_HOST', 'DB_PORT')
    missing_db = [name for name in required_db if not os.environ.get(name)]
    if missing_db:
        raise ImproperlyConfigured(f"Missing production database settings: {', '.join(missing_db)}")
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ['DB_NAME'],
            'USER': os.environ['DB_USER'],
            'PASSWORD': os.environ['DB_PASSWORD'],
            'HOST': os.environ['DB_HOST'],
            'PORT': os.environ['DB_PORT'],
            'CONN_MAX_AGE': 0,
            'OPTIONS': {'sslmode': os.environ.get('DB_SSLMODE', 'require')},
        }
    }
elif APP_ENV in {'local', 'test'}:
    sqlite_name = ':memory:' if APP_ENV == 'test' else str(BASE_DIR / 'dev.sqlite3')
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': os.environ.get('SQLITE_NAME', sqlite_name),
        }
    }
else:
    raise ImproperlyConfigured('APP_ENV must be local, test, or production')

INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'core.apps.CoreConfig',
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

ROOT_URLCONF = 'config.urls'
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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
WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Kigali'
USE_I18N = True
USE_TZ = True
STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = APP_ENV == 'production'
CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SECURE = APP_ENV == 'production'
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'same-origin'
SECURE_SSL_REDIRECT = APP_ENV == 'production'
SECURE_HSTS_SECONDS = 31_536_000 if APP_ENV == 'production' else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = APP_ENV == 'production'
SECURE_HSTS_PRELOAD = APP_ENV == 'production'
