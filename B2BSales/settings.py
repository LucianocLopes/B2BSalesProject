import os
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured


BASE_DIR = Path(__file__).resolve().parent.parent


def _lista_env(nome, padrao=""):
    """Lê uma variável "a,b,c" e devolve ["a", "b", "c"] (ignora vazios/espaços)."""
    return [i.strip() for i in os.environ.get(nome, padrao).split(",") if i.strip()]


def _banco_de_dados():
    """Monta DATABASES a partir de DATABASE_URL; sem ela, usa SQLite (apenas dev)."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": BASE_DIR / "db.sqlite3",
            }
        }
    partes = urlparse(url)
    engines = {
        "postgres": "django.db.backends.postgresql",
        "postgresql": "django.db.backends.postgresql",
        "sqlite": "django.db.backends.sqlite3",
    }
    if partes.scheme not in engines:
        raise ImproperlyConfigured(
            f"DATABASE_URL com esquema não suportado: {partes.scheme!r}"
        )
    return {
        "default": {
            "ENGINE": engines[partes.scheme],
            "NAME": unquote(partes.path.lstrip("/")),
            "USER": unquote(partes.username or ""),
            "PASSWORD": unquote(partes.password or ""),
            "HOST": partes.hostname or "",
            "PORT": str(partes.port or ""),
            "CONN_MAX_AGE": 60,
        }
    }

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-insegura")

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

ALLOWED_HOSTS = ["*"] if DEBUG else _lista_env("DJANGO_ALLOWED_HOSTS")

CSRF_TRUSTED_ORIGINS = _lista_env("DJANGO_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    #MY APPS
    'accounts',
    'core',
    'stok',
    'crm',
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

ROOT_URLCONF = 'B2BSales.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'accounts.context_processors.navegacao',
            ],
        },
    },
]

WSGI_APPLICATION = 'B2BSales.wsgi.application'

DATABASES = _banco_de_dados()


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

LANGUAGE_CODE = "pt-br"

TIME_ZONE = "America/Sao_Paulo"

USE_I18N = True

USE_TZ = True

STATIC_URL = "static/"

USE_THOUSAND_SEPARATOR = True

# Destino do `collectstatic` (usado no Docker/produção).
STATIC_ROOT = BASE_DIR / "staticfiles"

# Pasta de estáticos do projeto (só entra se existir, evita warning do Django).
if (BASE_DIR / "static").is_dir():
    STATICFILES_DIRS = [BASE_DIR / "static"]

# WhiteNoise serve os estáticos direto pelo Gunicorn (sem Nginx para estáticos).
# É opcional: se o pacote não estiver instalado, o projeto roda normalmente.
if find_spec("whitenoise"):
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        # Sem "Manifest": não quebra se um arquivo referenciado em {% static %} não existir.
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
    }

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

#LOGIN_URL = "login"

#LOGIN_REDIRECT_URL = "dashboard"

#LOGOUT_REDIRECT_URL = "login"

# Cadência: avisa a partir de ALERTA dias; nunca deve passar de MAX dias sem interação
#CRM_DIAS_ALERTA = 25
#CRM_DIAS_MAX = 30

#ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

#ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")

# Atrás de proxy reverso com HTTPS (Nginx/Traefik): TRUST_PROXY=1
if os.environ.get("TRUST_PROXY", "0") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

from django.contrib.messages import constants as _m
MESSAGE_TAGS = {_m.ERROR: "danger"}

#CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "b2bsales"}}

# Contas e acessos
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:dashboard"
LOGOUT_REDIRECT_URL = "accounts:login"
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "B2B Sales <nao-responda@b2bsales.local>")
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24  # link de redefinição vale 24 horas


# Entrada com e-mail ou usuário, sem diferenciar maiúsculas e minúsculas (a senha continua diferenciando).
AUTHENTICATION_BACKENDS = [
    "accounts.backends.EmailOuUsuarioBackend",
    "django.contrib.auth.backends.ModelBackend",
]
