"""
Settings de Producción para eki  
Resuelve todos los warnings de seguridad de Django

IMPORTANTE: 
- Usar SOLO en producción (Railway, Heroku, VPS)
- NO usar en desarrollo local
"""

import os
import sys
from pathlib import Path

# ============================================
# 🔥 FORZAR S3 **ANTES** DE CUALQUIER IMPORT
# ============================================
## sys.stderr.write("\n" + "="*70 + "\n")
## sys.stderr.write("SETTINGS_PRODUCTION.PY - FORZANDO S3\n")
## sys.stderr.write("="*70 + "\n")

# Establecer variables de entorno ANTES de que settings.py las lea
os.environ.setdefault('USE_S3', 'True')
os.environ['AWS_ACCESS_KEY_ID'] = os.environ.get('AWS_ACCESS_KEY_ID', '')
os.environ['AWS_SECRET_ACCESS_KEY'] = os.environ.get('AWS_SECRET_ACCESS_KEY', '')
os.environ['AWS_STORAGE_BUCKET_NAME'] = os.environ.get('AWS_STORAGE_BUCKET_NAME', 'eki-produccion')
os.environ['AWS_S3_REGION_NAME'] = os.environ.get('AWS_S3_REGION_NAME', 'us-east-2')

## sys.stderr.write(f"ENV VARS configuradas:\n")
## sys.stderr.write(f"  USE_S3 = {os.environ.get('USE_S3')}\n")
## sys.stderr.write(f"  BUCKET = {os.environ.get('AWS_STORAGE_BUCKET_NAME')}\n")
## sys.stderr.write(f"  KEY = {os.environ.get('AWS_ACCESS_KEY_ID')[:15]}...\n")

# AHORA sí importar settings base (que leerá las env vars)
from .settings import *

# Data lake raw: en prod publica el outbox a S3 salvo que EB lo apague.
if os.environ.get('DATA_LAKE_ENABLED', '').strip() == '':
    DATA_LAKE_ENABLED = True

# Siempre definir BASE_DIR aquí: si settings.py llegó vacío en un deploy, import * no lo trae.
BASE_DIR = Path(__file__).resolve().parent.parent

## sys.stderr.write(f"\nDESPUES DE IMPORTAR SETTINGS:\n")
## sys.stderr.write(f"  DEFAULT_FILE_STORAGE = {DEFAULT_FILE_STORAGE}\n")
## sys.stderr.write(f"  MEDIA_URL = {MEDIA_URL}\n")
## sys.stderr.write(f"  USE_S3 final = {USE_S3}\n")
## sys.stderr.write("="*70 + "\n\n")

# ============================================
# SEGURIDAD - Resolución de Warnings
# ============================================

# ?: (security.W018) DEBUG debe ser False en producción
DEBUG = False

# P0 seguridad: re-evaluar tras forzar DEBUG=False (settings base pudo calcular con DEBUG=True).
# Env explícito sigue ganando (TWILIO_VALIDATE_SIGNATURE / INTEGRACION_API_REQUIRE_KEY).
_twilio_vs_prod = os.environ.get('TWILIO_VALIDATE_SIGNATURE', '').strip().lower()
if _twilio_vs_prod in ('0', 'false', 'no', 'off'):
    TWILIO_VALIDATE_SIGNATURE = False
else:
    TWILIO_VALIDATE_SIGNATURE = True

# Firma de Meta en producción. Env false la apaga. No mergear hasta confirmar WHATSAPP_APP_SECRET.
_wa_sig_prod = os.environ.get('WHATSAPP_REQUIRE_SIGNATURE', 'true').strip().lower()
WHATSAPP_REQUIRE_SIGNATURE = _wa_sig_prod not in ('0', 'false', 'no', 'off')

_integracion_req_prod = os.environ.get('INTEGRACION_API_REQUIRE_KEY', '').strip().lower()
if _integracion_req_prod in ('0', 'false', 'no', 'off'):
    INTEGRACION_API_REQUIRE_KEY = False
else:
    INTEGRACION_API_REQUIRE_KEY = True

# Module Builder: ON por defecto en prod; desactivar con EKI_MODULE_BUILDER_BETA=0.
_EKI_MB = os.environ.get('EKI_MODULE_BUILDER_BETA', '1').strip().lower()
EKI_MODULE_BUILDER_BETA = _EKI_MB not in ('0', 'false', 'no', 'off')

# Default `*`: Builder visible en todos los cursos aunque beta esté OFF.
# Restringir con env, ej. EKI_MODULE_BUILDER_CURSOS=impulso joven rural,cenipalma
EKI_MODULE_BUILDER_CURSOS = os.environ.get(
    'EKI_MODULE_BUILDER_CURSOS', '*'
)

# Reskin del Module Builder. Apagado salvo EKI_MODULE_BUILDER_UI_V2=1.
_EKI_MB_UI = os.environ.get('EKI_MODULE_BUILDER_UI_V2', '').strip().lower()
EKI_MODULE_BUILDER_UI_V2 = _EKI_MB_UI in ('1', 'true', 'yes', 'on')

# ?: (security.W009) SECRET_KEY debe ser largo y aleatorio
from django.core.exceptions import ImproperlyConfigured

_SECRET = (os.environ.get('SECRET_KEY') or '').strip()
_SECRET_DEV = {
    'django-insecure-mvp-clave-secreta-cambiar-en-produccion',
    'django-insecure-CAMBIAR-EN-PRODUCCION',
}
if not _SECRET or _SECRET in _SECRET_DEV or _SECRET.startswith('django-insecure'):
    raise ImproperlyConfigured(
        'SECRET_KEY de producción falta o es la clave de desarrollo'
    )
SECRET_KEY = _SECRET

# Hosts permitidos
_EB_CNAME = os.environ.get(
    'EB_CNAME_HOST',
    'eki-prod-final.eba-32krwxas.us-east-2.elasticbeanstalk.com',
)
_EKI_CSRF_CANONICAL = [
    'https://admin.eki.technology',
    'https://app.eki.technology',
    'https://aprende.eki.technology',
    'https://aula.eki.technology',
    'https://studio.eki.technology',
    'https://certificados.eki.technology',
    'https://margen.eki.technology',
    'https://videos.eki.technology',
    'https://eki.technology',
    'https://www.eki.technology',
    f'https://{_EB_CNAME}',
    f'http://{_EB_CNAME}',
]
_csrf_env = os.environ.get('CSRF_TRUSTED_ORIGINS', '').strip()
if not _csrf_env:
    raise ImproperlyConfigured('CSRF_TRUSTED_ORIGINS es obligatorio en producción')
_csrf_from_env = [o.strip() for o in _csrf_env.split(',') if o.strip()]
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(_csrf_from_env + _EKI_CSRF_CANONICAL))

_explicit_hosts = os.environ.get('EKI_ALLOWED_HOSTS', '').strip()
if not _explicit_hosts:
    raise ImproperlyConfigured('EKI_ALLOWED_HOSTS es obligatorio en producción')
if _explicit_hosts:
    ALLOWED_HOSTS = [h.strip() for h in _explicit_hosts.split(',') if h.strip()]
    if _EB_CNAME not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_EB_CNAME)
    # Verificación pública de certificados (QR)
    if 'certificados.eki.technology' not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append('certificados.eki.technology')
    if 'margen.eki.technology' not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append('margen.eki.technology')
    if 'videos.eki.technology' not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append('videos.eki.technology')
    if 'www.eki.technology' not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append('www.eki.technology')

# ============================================
# SSL/HTTPS - Resolución de Warnings
# ============================================

# ?: (security.W008) Redirigir todo a HTTPS
# DESACTIVADO: Cloudflare termina HTTPS; el origen EB (single instance) suele ser HTTP:80
SECURE_SSL_REDIRECT = False

# HSTS por entorno. El redirect HTTPS (W008) no se toca: Cloudflare termina TLS.
def _env_bool(nombre: str, default: bool = False) -> bool:
    raw = os.environ.get(nombre)
    if raw is None or not str(raw).strip():
        return default
    return str(raw).strip().lower() in ('1', 'true', 'yes', 'on')


try:
    SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', '86400') or 86400)
except (TypeError, ValueError):
    SECURE_HSTS_SECONDS = 86400
SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool('SECURE_HSTS_INCLUDE_SUBDOMAINS', False)
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True

_behind_cloudflare = os.environ.get('EKI_BEHIND_CLOUDFLARE', 'true').lower() in ('1', 'true', 'yes')
EKI_BEHIND_CLOUDFLARE = _behind_cloudflare
if _behind_cloudflare:
    # Cloudflare envía X-Forwarded-Proto: https aunque el origen sea HTTP
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    USE_X_FORWARDED_HOST = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
else:
    SESSION_COOKIE_SECURE = False

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
# Cookies por host (default): aísla admin / app / studio / aprende.
# Ignorar .eki.technology salvo override explícito EKI_ALLOW_SHARED_SESSION=1
# (compartir sesión entre productos ya no es el diseño deseado).
_session_domain = os.environ.get('SESSION_COOKIE_DOMAIN', '').strip()
_allow_shared = os.environ.get('EKI_ALLOW_SHARED_SESSION', '').lower() in ('1', 'true', 'yes')
if _session_domain in ('.eki.technology', 'eki.technology') and not _allow_shared:
    _session_domain = ''
if _session_domain:
    SESSION_COOKIE_DOMAIN = _session_domain
    CSRF_COOKIE_DOMAIN = os.environ.get('CSRF_COOKIE_DOMAIN', _session_domain).strip() or _session_domain
else:
    SESSION_COOKIE_DOMAIN = None
    CSRF_COOKIE_DOMAIN = None

# URLs públicas canónicas (handoff Studio→Aprende y redirects de host)
ADMIN_PUBLIC_URL = os.environ.get('ADMIN_PUBLIC_URL', 'https://admin.eki.technology').rstrip('/')
APP_PUBLIC_URL = os.environ.get('APP_PUBLIC_URL', 'https://app.eki.technology').rstrip('/')
STUDIO_PUBLIC_URL = os.environ.get('STUDIO_PUBLIC_URL', 'https://studio.eki.technology').rstrip('/')
APRENDE_PUBLIC_URL = os.environ.get('APRENDE_PUBLIC_URL', 'https://aprende.eki.technology').rstrip('/')
# QR públicos — mismo EB; DNS CNAME certificados → EB (no usar admin.*)
CERTIFICADOS_PUBLIC_URL = os.environ.get(
    'CERTIFICADOS_PUBLIC_URL',
    'https://certificados.eki.technology',
).rstrip('/')
if not os.environ.get('CERTIFICADO_VERIFICACION_BASE_URL', '').strip():
    CERTIFICADO_VERIFICACION_BASE_URL = CERTIFICADOS_PUBLIC_URL
EKI_DISABLE_HOST_ISOLATION = os.environ.get('EKI_DISABLE_HOST_ISOLATION', '').lower() in ('1', 'true', 'yes')

# ?: (security.W016) CSRF cookies seguras
if not _behind_cloudflare:
    CSRF_COOKIE_SECURE = False
# HttpOnly=False: Unfold/HTMX y module_builder leen csrftoken de document.cookie.
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = 'Lax'

# Otros headers de seguridad
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
X_FRAME_OPTIONS = 'DENY'
# YouTube embeds: Error 153 si Referrer-Policy oculta el Referer (p.ej. same-origin)
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'


# ============================================
# BASE DE DATOS - Producción (FORZAR POSTGRES)
# ============================================
import os

# Opciones comunes para RDS (timeout TCP; sslmode vía env si hace falta)
_POSTGRES_CONNECT_TIMEOUT = int(os.environ.get('POSTGRES_CONNECT_TIMEOUT', '20'))

def _postgres_options():
    opts = {'connect_timeout': _POSTGRES_CONNECT_TIMEOUT}
    sslmode = os.environ.get('PGSSLMODE', '').strip()
    if sslmode:
        opts['sslmode'] = sslmode
    return opts

# Configuración de Base de Datos Robusta
DB_NAME = os.environ.get('DB_NAME')
DB_USER = os.environ.get('DB_USER')
DB_PASSWORD = os.environ.get('DB_PASSWORD')
DB_HOST = os.environ.get('DB_HOST')
DB_PORT = os.environ.get('DB_PORT', '5432')
DATABASE_URL = os.environ.get('DATABASE_URL')
_ON_ELASTIC_BEANSTALK = bool(os.environ.get('ELASTIC_BEANSTALK'))

if DB_NAME and DB_USER and DB_PASSWORD and DB_HOST:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': DB_NAME,
            'USER': DB_USER,
            'PASSWORD': DB_PASSWORD,
            'HOST': DB_HOST,
            'PORT': DB_PORT,
            'OPTIONS': _postgres_options(),
        }
    }
    print("[OK] [SETTINGS] PostgreSQL configurado via DB_* vars")
elif DATABASE_URL:
    import urllib.parse

    parsed = urllib.parse.urlparse(DATABASE_URL)

    def _database_url_to_django():
        return {
            'default': {
                'ENGINE': 'django.db.backends.postgresql',
                'NAME': parsed.path.lstrip('/'),
                'USER': parsed.username or '',
                'PASSWORD': parsed.password or '',
                'HOST': parsed.hostname or 'localhost',
                'PORT': str(parsed.port or 5432),
                'OPTIONS': _postgres_options(),
            }
        }

    # En EB siempre usar la URL de la app. En laptop: no pisar el fallback a SQLite
    # que ya aplicó mvp_project.settings si el RDS no respondió al ping inicial.
    if _ON_ELASTIC_BEANSTALK:
        DATABASES = _database_url_to_django()
        print(f"[OK] [SETTINGS] PostgreSQL via DATABASE_URL: {parsed.hostname}/{parsed.path.lstrip('/')}")
    else:
        try:
            import psycopg

            conn = psycopg.connect(
                host=parsed.hostname,
                port=parsed.port or 5432,
                user=parsed.username,
                password=parsed.password,
                dbname=parsed.path.lstrip('/'),
                connect_timeout=_POSTGRES_CONNECT_TIMEOUT,
            )
            conn.close()
            DATABASES = _database_url_to_django()
            print(f"[OK] [SETTINGS] PostgreSQL via DATABASE_URL: {parsed.hostname}/{parsed.path.lstrip('/')}")
        except Exception as conn_err:
            print(
                f"[WARN] [SETTINGS] DATABASE_URL no alcanzable desde esta máquina ({conn_err}). "
                f"Se mantiene la base definida en settings base (ENGINE={DATABASES.get('default', {}).get('ENGINE', '?')})."
            )
else:
    missing_vars = [v for v in ['DB_NAME', 'DB_USER', 'DB_PASSWORD', 'DB_HOST'] if not os.environ.get(v)]
    raise Exception(f"[ERROR] Faltan variables de entorno para PostgreSQL: {', '.join(missing_vars)}. Configura DB_* o DATABASE_URL.")

# Reusar conexiones en producción para menor latencia y menor churn de conexiones.
if DATABASES.get('default', {}).get('ENGINE') == 'django.db.backends.postgresql':
    DATABASES['default']['CONN_MAX_AGE'] = int(os.environ.get('DB_CONN_MAX_AGE', '60') or '60')
    DATABASES['default']['CONN_HEALTH_CHECKS'] = True

# ============================================
# ARCHIVOS ESTÁTICOS - Producción
# ============================================

# Directorio donde collectstatic guarda los archivos
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATIC_URL = '/static/'

# WhiteNoise para servir archivos estáticos con compresión
MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
STATICFILES_STORAGE = 'mvp_project.staticfiles_storage.EkiManifestStaticFilesStorage'

# Configuración de WhiteNoise optimizada
WHITENOISE_MAX_AGE = 31536000  # 1 año de cache
WHITENOISE_ALLOW_ALL_ORIGINS = False
WHITENOISE_SKIP_COMPRESS_EXTENSIONS = ['jpg', 'jpeg', 'png', 'gif', 'webp', 'zip', 'gz', 'tgz', 'bz2', 'tbz', 'xz', 'br', 'swf', 'flv', 'woff', 'woff2', 'mp3', 'mp4', 'm4a', 'wav']

# ============================================
# LOGGING - Producción
# ============================================

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{levelname}] {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'WARNING',  # Reducir verbosidad
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'core': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'models_extras': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
}

# ============================================
# EMAIL - Producción (SendGrid recomendado)
# ============================================

if 'SENDGRID_API_KEY' in os.environ:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = 'smtp.sendgrid.net'
    EMAIL_PORT = 587
    EMAIL_USE_TLS = True
    EMAIL_HOST_USER = 'apikey'
    EMAIL_HOST_PASSWORD = os.environ['SENDGRID_API_KEY']
    DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'noreply@eki.com')

# ============================================
# PERFORMANCE - Producción
# ============================================

# True: sin Redis externo el proceso no arranca. Bloque 2: default on en producción.
# Override EKI_REDIS_FAIL_CLOSED=false solo para rollback de emergencia.
EKI_REDIS_FAIL_CLOSED = os.environ.get('EKI_REDIS_FAIL_CLOSED', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
from django.core.exceptions import ImproperlyConfigured

from mvp_project.infra_redis import RedisDeProduccionObligatorio, exigir_redis_externo

_broker_env_prod = (os.environ.get('CELERY_BROKER_URL') or os.environ.get('REDIS_URL') or '').strip()
try:
    exigir_redis_externo(_broker_env_prod, fail_closed=EKI_REDIS_FAIL_CLOSED)
except RedisDeProduccionObligatorio as exc:
    raise ImproperlyConfigured(str(exc)) from exc

# Cache: Redis compartido web+workers si hay broker (evita LocMem stale en encode video).
_redis_for_cache = (
    (os.environ.get('REDIS_CACHE_URL') or os.environ.get('REDIS_URL') or os.environ.get('CELERY_BROKER_URL') or '')
    .strip()
)
if _redis_for_cache:
    _cache_loc = _redis_for_cache
    if _cache_loc.endswith('/0'):
        _cache_loc = _cache_loc[:-1] + '1'
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': _cache_loc,
        }
    }
else:
    # Sin REDIS_URL: el Redis local del Procfile (db 1, el broker usa db 0).
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': 'redis://127.0.0.1:6379/1',
        }
    }

# Templates en caché
for template_engine in TEMPLATES:
    if template_engine['BACKEND'] == 'django.template.backends.django.DjangoTemplates':
        # Desactivar APP_DIRS cuando se usan loaders personalizados
        template_engine['APP_DIRS'] = False
        template_engine['OPTIONS']['loaders'] = [
            ('django.template.loaders.cached.Loader', [
                'django.template.loaders.filesystem.Loader',
                'django.template.loaders.app_directories.Loader',
            ]),
        ]

# Optimizaciones adicionales
DATA_UPLOAD_MAX_MEMORY_SIZE = 110 * 1024 * 1024  # 110 MB — clases video Aprende ≤100 MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10 MB en RAM; el resto a disco temp


# Sesiones en base de datos (más estable que cache para login)
SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_AGE = 1209600  # 2 semanas
SESSION_SAVE_EVERY_REQUEST = False

# Compresión GZip
MIDDLEWARE.append('django.middleware.gzip.GZipMiddleware')

# Deployment note: ensure SESSION_ENGINE is not indented in deployed copy
# This comment forces a clean commit to push the validated local file to EB

# ============================================
# CHROMA DB — persistir fuera de /var/app/current (sobrevive deploys EB)
# Preferir EFS montado + CHROMA_DB_DIR=/mnt/efs/chroma_data (ver docs/RUNBOOK_REDIS_CHROMA.md)
# ============================================
CHROMA_DB_DIR = os.environ.get('CHROMA_DB_DIR', '/var/app/chroma_data')

# ============================================
# CELERY + REDIS (Elastic Beanstalk)
# ============================================
# Preferido: CELERY_BROKER_URL o REDIS_URL → ElastiCache (fuera de la caja).
# Sin ElastiCache / sin env: mismo fallback histórico → redis://127.0.0.1:6379/0
# Ver mvp_project.infra_redis + docs/RUNBOOK_REDIS_CHROMA.md
from mvp_project.infra_redis import env_truthy_local_redis, resolve_eb_celery_redis

_broker_env = (os.environ.get('CELERY_BROKER_URL') or os.environ.get('REDIS_URL') or '').strip()
_use_local_redis = env_truthy_local_redis(os.environ.get('USE_LOCAL_REDIS'))
_broker_resolved, _backend_resolved, _redis_mode = resolve_eb_celery_redis(
    broker_env=_broker_env,
    result_backend_env=os.environ.get('CELERY_RESULT_BACKEND') or '',
    use_local_redis=_use_local_redis,
    on_elastic_beanstalk=_ON_ELASTIC_BEANSTALK,
    fail_closed=EKI_REDIS_FAIL_CLOSED,
)
if _redis_mode != 'unchanged':
    CELERY_BROKER_URL = _broker_resolved
    CELERY_RESULT_BACKEND = _backend_resolved

def _flag_async(nombre: str) -> bool:
    """True salvo que la variable de entorno lo apague."""
    bruto = os.environ.get(nombre, 'True').strip().lower()
    return bruto in ('1', 'true', 'yes', 'on')


# El webhook responde 200 y la lógica corre en Celery. Apagar con *_CELERY_ASYNC=false.
NAT_WEBHOOK_CELERY_ASYNC = _flag_async('NAT_WEBHOOK_CELERY_ASYNC')
WEBHOOK_CELERY_ASYNC = _flag_async('WEBHOOK_CELERY_ASYNC')
SANDBOX_CELERY_ASYNC = _flag_async('SANDBOX_CELERY_ASYNC')
# Bloque 2: el runtime ya no duerme; el setting queda por compat (default on).
EKI_ENTREGA_DELAYS_CELERY = os.environ.get('EKI_ENTREGA_DELAYS_CELERY', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Bloque 4: versiones de cohorte. Default apagado = entrega como hoy.
EKI_CURSO_VERSIONES = os.environ.get('EKI_CURSO_VERSIONES', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
EKI_CONSTRUCTOR_CURSOS = os.environ.get('EKI_CONSTRUCTOR_CURSOS', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
EKI_PORTAL_AUTORIA = os.environ.get('EKI_PORTAL_AUTORIA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Piloto de dos botones solo para la ficha interna 2478. Va aquí porque en el bloque
# de variables de EB no caben más (tope CFN 4096, verificado 2026-12-30). Una variable explícita manda.
EKI_DOS_BOTONES_ENABLED = _env_bool('EKI_DOS_BOTONES_ENABLED', True)
EKI_DOS_BOTONES_ESTUDIANTES = os.environ.get('EKI_DOS_BOTONES_ESTUDIANTES', '2478')
PUBLICAR_MODULO_HEAD_QA = os.environ.get('PUBLICAR_MODULO_HEAD_QA', 'True').lower() in (
    '1', 'true', 'yes', 'on',
)
PUBLICAR_MODULO_REQUIRE_MEDIA_QA = os.environ.get(
    'PUBLICAR_MODULO_REQUIRE_MEDIA_QA', 'True'
).lower() in ('1', 'true', 'yes', 'on')

# Chroma en webhook Nat bloquea t3.medium (240s+). Fallback documental + LLM hasta reactivar.
BOT_COMERCIAL_RAG_VECTORIAL = os.environ.get('BOT_COMERCIAL_RAG_VECTORIAL', 'False').lower() in (
    '1', 'true', 'yes', 'on',
)

# ============================================
# FORZAR BACKEND DE ARCHIVOS S3 EN PRODUCCIÓN
# ============================================
DEFAULT_FILE_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'

# Safety net: si alguien corre tests con este módulo, no exigir manifest/S3.
if 'test' in sys.argv or os.environ.get('DJANGO_TEST') == '1':
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    }
    STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.StaticFilesStorage'
    DEFAULT_FILE_STORAGE = 'django.core.files.storage.FileSystemStorage'
