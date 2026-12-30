from pathlib import Path
import os
import dj_database_url
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("OWNERHUB_SECRET_KEY", "owner-hub-dev-secret-change-me")
DEBUG = os.getenv("OWNERHUB_DEBUG", "False") == "True"

ALLOWED_HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "*").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [
    "https://*.onrender.com",
    "http://127.0.0.1:8080",
    "http://localhost:8080",
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "storages",
    "hub",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# قاعدة البيانات: محلياً SQLite، وعلى Render Postgres عبر DATABASE_URL
if os.getenv("DATABASE_URL"):
    DATABASES = {
        "default": dj_database_url.config(conn_max_age=600, ssl_require=True)
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "owner_hub.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "ar"
TIME_ZONE = "Africa/Khartoum"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# Supabase S3 لحفظ الشعارات وإشعارات الدفع على Render
AWS_ACCESS_KEY_ID = os.getenv("SUPABASE_S3_ACCESS_KEY")
AWS_SECRET_ACCESS_KEY = os.getenv("SUPABASE_S3_SECRET_KEY")
AWS_STORAGE_BUCKET_NAME = os.getenv("SUPABASE_BUCKET", "bonyan")
AWS_S3_ENDPOINT_URL = os.getenv(
    "SUPABASE_S3_ENDPOINT",
    "https://dydboezlkfylxlvumcbq.supabase.co/storage/v1/s3"
)
AWS_S3_REGION_NAME = "eu-west-1"
AWS_S3_FILE_OVERWRITE = False
AWS_DEFAULT_ACL = "private"
AWS_QUERYSTRING_AUTH = True
AWS_QUERYSTRING_EXPIRE = 3600

if AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY:
    STORAGES["default"] = {"BACKEND": "storages.backends.s3boto3.S3Boto3Storage"}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/login/"

# الاتصال بنظام Bonyan
BONYAN_BRIDGE_URL = os.getenv("BONYAN_BRIDGE_URL", "http://127.0.0.1:9090").rstrip("/")
BONYAN_BRIDGE_KEY = os.getenv("OWNER_BRIDGE_KEY", "").strip()

# ===== WebAuthn / Passkey للمالك =====
OWNERHUB_WEBAUTHN_RP_ID = os.getenv('OWNERHUB_WEBAUTHN_RP_ID', '').strip()
OWNERHUB_WEBAUTHN_ORIGIN = os.getenv('OWNERHUB_WEBAUTHN_ORIGIN', '').strip()
OWNERHUB_WEBAUTHN_RP_NAME = os.getenv('OWNERHUB_WEBAUTHN_RP_NAME', 'STARS ERP Owner Hub').strip()

# إجبار S3 Signature V4 (Supabase يرفض V2)
AWS_S3_SIGNATURE_VERSION = 's3v4'
# تأجيل انتهاء الروابط الموقعة (24 ساعة) لتجنب انتهاء الرابط في الكاش
AWS_QUERYSTRING_EXPIRE = int(os.environ.get('AWS_QUERYSTRING_EXPIRE', 86400))



# S3 Signature V4 for Supabase
AWS_S3_REGION_NAME = 'eu-west-1'
AWS_S3_ENDPOINT_URL = 'https://dydboezlkfylxlvumcbq.supabase.co/storage/v1/s3'
AWS_S3_SIGNATURE_VERSION = 's3v4'
AWS_S3_ADDRESSING_STYLE = 'path'
