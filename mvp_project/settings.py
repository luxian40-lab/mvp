from decimal import Decimal
from pathlib import Path
import os
import sys
from dotenv import load_dotenv

# 1. RUTAS DEL PROYECTO
BASE_DIR = Path(__file__).resolve().parent.parent
# Cargar .env si existe (tanto local como produccion). settings_test no lo lee:
# las líneas, planes y cortes del .env local cambiarían el resultado frente a CI.
env_file = BASE_DIR / '.env'
if env_file.exists() and not os.environ.get('DJANGO_SETTINGS_MODULE', '').endswith('.settings_test'):
    load_dotenv(env_file)

# 2. SEGURIDAD
SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-mvp-clave-secreta-cambiar-en-produccion')
DEBUG = os.environ.get('DJANGO_DEBUG', 'True') == 'True'  # False en producción

# Module Builder WA (admin módulos).
# settings.py (local): ON por defecto — aunque .env traiga DJANGO_DEBUG=False.
# settings_production.py: OFF salvo EKI_MODULE_BUILDER_BETA=1.
# Allowlist: `*` = todos los cursos (aunque beta OFF).
_EKI_MB = os.environ.get('EKI_MODULE_BUILDER_BETA', '').strip().lower()
if _EKI_MB in ('0', 'false', 'no', 'off'):
    EKI_MODULE_BUILDER_BETA = False
elif _EKI_MB in ('1', 'true', 'yes', 'on'):
    EKI_MODULE_BUILDER_BETA = True
else:
    EKI_MODULE_BUILDER_BETA = True

# Allowlist de cursos con Builder ON aunque el flag global esté OFF (piloto por curso).
# Tokens: id, subcadena de nombre, o `*` / `all` = todos.
EKI_MODULE_BUILDER_CURSOS = os.environ.get(
    'EKI_MODULE_BUILDER_CURSOS', '*'
)

# Reskin del Module Builder. Apagado = plantilla, JS y CSS actuales.
_EKI_MB_UI = os.environ.get('EKI_MODULE_BUILDER_UI_V2', '').strip().lower()
EKI_MODULE_BUILDER_UI_V2 = _EKI_MB_UI in ('1', 'true', 'yes', 'on')

# Admin de agentes (bandeja y pantallas nuevas). Apagado = el admin actual.
# Un superusuario lo ve con ?ui=v2. No cambia prompts ni RAG.
_AGENTES_V2 = os.environ.get('ADMIN_AGENTES_V2', '').strip().lower()
ADMIN_AGENTES_V2 = _AGENTES_V2 in ('1', 'true', 'yes', 'on')

def _entero_env(nombre, default):
    try:
        return max(1, int(os.environ.get(nombre, str(default))))
    except (TypeError, ValueError):
        return default

LABORATORIO_TOPE_HORA = _entero_env('LABORATORIO_TOPE_HORA', 20)
LABORATORIO_TOPE_PRUEBAS = _entero_env('LABORATORIO_TOPE_PRUEBAS', 10)

# ALLOWED_HOSTS: acepta múltiples dominios separados por coma
# testserver: httpx de pytest-django / django.test Client
allowed_hosts_str = os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1,testserver,eki-mvp.onrender.com,eki-prod-docker.eba-84g5zn3s.us-east-2.elasticbeanstalk.com')
ALLOWED_HOSTS = [host.strip() for host in allowed_hosts_str.split(',')]
# Permitir todos los dominios de ngrok
ALLOWED_HOSTS.append('.ngrok-free.dev')
ALLOWED_HOSTS.append('.ngrok.io')

# CONFIGURACION DE SEGURIDAD PARA PRODUCCION
if not DEBUG:
    # HTTPS y seguridad
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000  # 1 año
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    
    # Seguridad adicional
    X_FRAME_OPTIONS = 'DENY'
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_BROWSER_XSS_FILTER = True
    # YouTube embeds requieren Referer (Error 153 si same-origin/no-referrer)
    SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

# 3. APLICACIONES INSTALADAS
INSTALLED_APPS = [
    'unfold',                   # Debe ir antes de django.contrib.admin
    'formulario',               # GEI / encuestas. ready() registra puentes antes del admin.
    'portal',                   # Portal web para clientes B2B
    'aprende',                  # Aula web estudiantes / profesores
    'studio',                   # Catálogo / creadores (separado del aula)
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'storages',                 # <--- AWS S3 para almacenar audios
    'core',                     # <--- Orquestador + modelos compartidos
    'learning',                 # Bounded context educación (migración gradual)
    'agents_edu',               # Darío, Claudia, tutor
    'agents_commercial',        # Nati, RAG comercial
    'analytics',                # Dashboards, métricas, Excel
    'integrations',             # API LXP / Angular
    'calculadora_margen',       # MVP público: ¿estoy ganando plata?
    'mercado_gtm',              # MVP público: Encuentra tu mercado (TAM/SAM/SOM + GTM)
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',  # Para servir archivos estáticos en producción
    'core.middleware.RequestContextMiddleware',  # request_id y latencia básica
    'core.analitica.host_isolation.HostIsolationMiddleware',  # admin/portal/studio/aprende por host
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'portal.middleware.SuscripcionMiddleware',
    'aprende.middleware.AprendeEstudianteMiddleware',
    'studio.middleware.StudioCuentaMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'core.middleware.RateLimitMiddleware',  # 🔒 Rate limiting
    'core.middleware.CertificadoAccessMiddleware',  # 🔐 Auditoría de acceso a certificados
]

# Wompi (Studio — pagos cursos)
WOMPI_PUBLIC_KEY = os.environ.get('WOMPI_PUBLIC_KEY', '')
WOMPI_PRIVATE_KEY = os.environ.get('WOMPI_PRIVATE_KEY', '')
WOMPI_INTEGRITY_SECRET = os.environ.get('WOMPI_INTEGRITY_SECRET', '')
# Pruebas Studio: permite «Simular pago» aunque haya llaves Wompi (solo si lo activas en EB).
STUDIO_ALLOW_PAYMENT_SIMULATION = os.environ.get(
    'STUDIO_ALLOW_PAYMENT_SIMULATION', ''
).strip().lower() in ('1', 'true', 'yes', 'on')

ROOT_URLCONF = 'mvp_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        # 👇 CAMBIO 1: Agregamos la ruta de templates para que encuentre el HTML del dashboard
        'DIRS': [BASE_DIR / 'templates'], 
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'portal.context_processors.pqrs_pendientes',
                'portal.context_processors.portal_organizacion',
                'aprende.context_processors.aprende_social',
            ],
        },
    },
]

WSGI_APPLICATION = 'mvp_project.wsgi.application'

# 4. BASE DE DATOS
import os

# Prioridad: variables individuales DB_* → DATABASE_URL → SQLite
_ON_EB = bool(
    os.environ.get('ELASTIC_BEANSTALK')
    or os.environ.get('AWS_EXECUTION_ENV')
    or os.environ.get('AWS_EB_ENVIRONMENT_NAME')
)
_USE_REMOTE_DB = _ON_EB or os.environ.get('EKI_USE_REMOTE_DB', '').strip().lower() in (
    '1', 'true', 'yes', 'on',
)

if (
    os.environ.get('DB_NAME')
    and os.environ.get('DB_USER')
    and os.environ.get('DB_PASSWORD')
    and os.environ.get('DB_HOST')
):
    print('[OK] MODO PRODUCCION DETECTADO: Conectando a PostgreSQL (DB_* vars)...')
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ['DB_NAME'],
            'USER': os.environ['DB_USER'],
            'PASSWORD': os.environ['DB_PASSWORD'],
            'HOST': os.environ['DB_HOST'],
            'PORT': os.environ.get('DB_PORT', '5432'),
        }
    }
elif os.environ.get('DATABASE_URL') and _USE_REMOTE_DB:
    # Parsear DATABASE_URL (formato: postgresql://user:pass@host:port/dbname)
    import urllib.parse
    db_url = os.environ['DATABASE_URL']
    try:
        parsed = urllib.parse.urlparse(db_url)
        print(f'[OK] PostgreSQL via DATABASE_URL: {parsed.hostname}/{parsed.path.lstrip("/")}')
        DATABASES = {
            'default': {
                'ENGINE': 'django.db.backends.postgresql',
                'NAME': parsed.path.lstrip('/'),
                'USER': parsed.username or '',
                'PASSWORD': parsed.password or '',
                'HOST': parsed.hostname or 'localhost',
                'PORT': str(parsed.port or 5432),
                'OPTIONS': {
                    'connect_timeout': 5,
                },
            }
        }
        # Verificar conexion real; si falla (ej. local sin acceso a RDS), usar SQLite.
        # En `manage.py test` no sondear RDS: ahorra ~3s por arranque y evita ruido.
        if not _ON_EB:
            running_tests = (
                'test' in sys.argv
                or os.environ.get('DJANGO_TEST') == '1'
            )
            if running_tests:
                print('[OK] Tests: usando SQLite (sin sondear RDS).')
                DATABASES = {
                    'default': {
                        'ENGINE': 'django.db.backends.sqlite3',
                        'NAME': BASE_DIR / 'db.sqlite3',
                    }
                }
            else:
                try:
                    import psycopg
                    conn = psycopg.connect(
                        host=parsed.hostname,
                        port=parsed.port or 5432,
                        user=parsed.username,
                        password=parsed.password,
                        dbname=parsed.path.lstrip('/'),
                        connect_timeout=3,
                    )
                    conn.close()
                    print('[OK] Conexion PostgreSQL verificada.')
                except Exception as conn_err:
                    print(f'[WARN] PostgreSQL no accesible localmente ({conn_err}). Usando SQLite.')
                    DATABASES = {
                        'default': {
                            'ENGINE': 'django.db.backends.sqlite3',
                            'NAME': BASE_DIR / 'db.sqlite3',
                        }
                    }
    except Exception as e:
        print(f'[WARN] Error parseando DATABASE_URL: {e}. Usando SQLite.')
        DATABASES = {
            'default': {
                'ENGINE': 'django.db.backends.sqlite3',
                'NAME': BASE_DIR / 'db.sqlite3',
            }
        }
elif os.environ.get('DATABASE_URL') and not _USE_REMOTE_DB:
    print('[OK] Local: SQLite (DATABASE_URL del .env ignorada; EKI_USE_REMOTE_DB=1 para RDS).')
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
else:
    print('[WARN] MODO LOCAL DETECTADO: Usando SQLite.')
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# Reusar conexiones DB para reducir overhead en webhooks concurrentes.
if DATABASES.get('default', {}).get('ENGINE') == 'django.db.backends.postgresql':
    DATABASES['default']['CONN_MAX_AGE'] = int(os.environ.get('DB_CONN_MAX_AGE', '60') or '60')
    DATABASES['default']['CONN_HEALTH_CHECKS'] = True

# 5. VALIDACIÓN DE CONTRASEÑAS
AUTH_PASSWORD_VALIDATORS = [
    { 'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator', },
    { 'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', },
    { 'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator', },
    { 'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator', },
]

# 6. IDIOMA Y ZONA HORARIA (Colombia)
LANGUAGE_CODE = 'es-co'
TIME_ZONE = 'America/Bogota'
USE_I18N = True
USE_TZ = True
# es-co ya es el idioma del proceso. No se usa LocaleMiddleware: el navegador
# no puede cambiar el admin a inglés. Las cadenas de Unfold que Django no trae
# viven en locale/es_CO.
LOCALE_PATHS = [BASE_DIR / 'locale']

# 7. ARCHIVOS ESTÁTICOS
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]
# WhiteNoise para servir archivos estáticos en producción
STATICFILES_STORAGE = 'mvp_project.staticfiles_storage.EkiManifestStaticFilesStorage'

# Middlewares de seguridad para producción
csrf_origins_str = os.environ.get('CSRF_TRUSTED_ORIGINS', 'http://localhost:8000,https://eki-mvp.onrender.com')
CSRF_TRUSTED_ORIGINS = [origin.strip() for origin in csrf_origins_str.split(',')]

# Configuración para producción
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
CSRF_TRUSTED_ORIGINS = os.environ.get('CSRF_TRUSTED_ORIGINS', 'http://localhost:8000').split(',')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ==========================================
# 8. CONFIGURACIÓN VISUAL — django-unfold
# ==========================================
# Jazzmin retirado. Config: mvp_project/unfold_admin.py
from mvp_project.unfold_admin import UNFOLD  # noqa: E402

# ==========================================
# 🔌 CREDENCIALES WHATSAPP CLOUD API (META)
# ==========================================
# Verificado 2026-10-04 en https://developers.facebook.com/docs/graph-api/changelog/versions/
# v19.0 dejó de estar disponible el 2026-05-21. El default no se cambia aquí.
WHATSAPP_API_VERSION = os.environ.get('WHATSAPP_API_VERSION', 'v19.0')
# Acciones por código de Cloud API. Textos verificados 2026-10-03 en
# https://developers.facebook.com/docs/whatsapp/cloud-api/support/error-codes/
# El backoff en segundos no lo publica Meta: 60 es margen local, no un umbral oficial.
META_ERROR_BACKOFF_SEGUNDOS = int(os.environ.get('META_ERROR_BACKOFF_SEGUNDOS', '60'))
# Tamaños de media saliente. Verificado 2026-10-04 en
# https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media/
# Audio 16 MB, imagen 5 MB, video 16 MB. Los avisos de 3G siguen en media_entrega.
WHATSAPP_AUDIO_MAX_BYTES = int(os.environ.get('WHATSAPP_AUDIO_MAX_BYTES', str(16 * 1024 * 1024)))
WHATSAPP_IMAGE_MAX_BYTES = int(os.environ.get('WHATSAPP_IMAGE_MAX_BYTES', str(5 * 1024 * 1024)))
WHATSAPP_VIDEO_MAX_BYTES = int(os.environ.get('WHATSAPP_VIDEO_MAX_BYTES', str(16 * 1024 * 1024)))
# Acciones por código de error Meta (Cloud API). Familias del Corte M
# (plan estabilización, 1-dic-2026). Códigos nuevos de M1 verificados contra
# la tabla de familias del plan el 2026-12-01; umbrales no van fijos aquí.
META_ERROR_ACCIONES = {
    '130429': 'reintentar',
    '131056': 'reintentar',
    '131047': 'ventana_cerrada',
    '131026': 'no_reintentar',
    '131048': 'no_reintentar',
    '131049': 'no_reintentar',
    '131050': 'no_reintentar',  # M1: opt-out / usuario bloqueó
    '130403': 'no_reintentar',  # M1: bloqueo / elegibilidad
    '131052': 'media_fallida',
    '131053': 'media_fallida',
    '131042': 'pausar_cuenta',  # M1: billing / pago de la WABA
    '132000': 'plantilla_fallida',  # M1: plantilla
    '132001': 'plantilla_fallida',  # M1: plantilla no APPROVED / inexistente
    '132012': 'plantilla_fallida',
    '132015': 'plantilla_fallida',
    '132016': 'plantilla_fallida',
    '190': 'token_invalido',
}
# Inventario de trabados (corte T0, solo lectura). Ventana de 24 h de Meta: verificada el 30-nov-2026.
# Los códigos son los que enumera el plan (Corte T). Los "1320xx" de media no se listan aún:
# no hay un catálogo verificado en el repo (el runbook citado en el plan no está en main).
TRABADOS_LOCK_LECCION_SEG = int(os.environ.get('TRABADOS_LOCK_LECCION_SEG', '90'))
TRABADOS_PENDING_HORAS = int(os.environ.get('TRABADOS_PENDING_HORAS', '2'))
TRABADOS_VENTANA_HORAS = int(os.environ.get('TRABADOS_VENTANA_HORAS', '23'))
TRABADOS_CODIGOS_META_P0 = frozenset(
    c.strip() for c in os.environ.get(
        'TRABADOS_CODIGOS_META_P0', '131047,131042,131049,131052,131053',
    ).split(',') if c.strip()
)
WHATSAPP_TOKEN = os.environ.get('WHATSAPP_TOKEN', '')  # Access Token de Meta
WHATSAPP_PHONE_ID = os.environ.get('WHATSAPP_PHONE_ID', '')  # Phone Number ID
# Segunda línea de la misma app. Vacío = solo la principal. La respuesta sale por el número al que escribieron.
WHATSAPP_PHONE_NUMBER_ID_2 = os.environ.get('WHATSAPP_PHONE_NUMBER_ID_2', '')
WHATSAPP_NUMERO_2_E164 = os.environ.get('WHATSAPP_NUMERO_2_E164', '')
# Línea 3 (registro por Flow). Las cuatro vacías = no existe la línea y nada cambia.
# Verificado el 30 de octubre de 2026 en Meta, no van como default:
# número 573019018929, phone id 1477762615411333, WABA 1560693046090506,
# Flow eki_registro 1644555950738838.
EKI_LINEA_REGISTRO_E164 = os.environ.get('EKI_LINEA_REGISTRO_E164', '')
EKI_LINEA_REGISTRO_PHONE_ID = os.environ.get('EKI_LINEA_REGISTRO_PHONE_ID', '')
EKI_LINEA_REGISTRO_WABA_ID = os.environ.get('EKI_LINEA_REGISTRO_WABA_ID', '')
EKI_LINEA_REGISTRO_FLOW_ID = os.environ.get('EKI_LINEA_REGISTRO_FLOW_ID', '')
# AgriCapital en línea 3. Vacío = sin bienvenida/carrusel/cohorte especiales.
# Prod: cliente 26. Grupo OP1 opcional; vacío = se crea «AgriCapital · cohorte noviembre».
EKI_AGRICAPITAL_CLIENTE_ID = os.environ.get('EKI_AGRICAPITAL_CLIENTE_ID', '').strip()
EKI_AGRICAPITAL_GRUPO_ID = os.environ.get('EKI_AGRICAPITAL_GRUPO_ID', '').strip()
EKI_AGRICAPITAL_CURSO_ID = os.environ.get('EKI_AGRICAPITAL_CURSO_ID', '').strip()
# Línea 3 AgriCapital: no volcar MULTI_MSG de sesión si la ventana Meta está cerrada.
# Default off. Se prende en Configuración Global (registro_respeta_ventana) sin eb setenv:
# el bloque EnvironmentVariables de EB no cabe otro valor (tope CFN 4096, 2026-11-19).
EKI_REGISTRO_RESPETA_VENTANA = os.environ.get(
    'EKI_REGISTRO_RESPETA_VENTANA', 'false'
).strip().lower() in ('1', 'true', 'yes', 'on')
EKI_REGISTRO_VENTANA_BD = os.environ.get(
    'EKI_REGISTRO_VENTANA_BD', 'true'
).strip().lower() in ('1', 'true', 'yes', 'on')
# Plantilla UTILITY de retoma en L3 cuando la ventana está cerrada.
# Default en código (no hace falta eb setenv: el bloque de EB ya está al tope).
# Vacío = solo omitir la lección de sesión, sin plantilla.
EKI_REGISTRO_REENGANCHE_PLANTILLA = os.environ.get(
    'EKI_REGISTRO_REENGANCHE_PLANTILLA', 'eki_avance_curso_img',
).strip()
EKI_REGISTRO_REENGANCHE_IMAGEN = os.environ.get(
    'EKI_REGISTRO_REENGANCHE_IMAGEN',
    'https://eki-produccion.s3.us-east-2.amazonaws.com/media/campanas/plantillas_push/recordatorio_curso.jpg',
).strip()
# eki Entrevistas. Off = no entra a WhatsApp para todos. El comando entrevista_local sí corre.
# El número de prueba ve la fila aunque el flag esté apagado.
EKI_ENTREVISTAS_ENABLED = os.environ.get(
    'EKI_ENTREVISTAS_ENABLED', 'false'
).strip().lower() in ('1', 'true', 'yes', 'on')
EKI_ENTREVISTAS_TELEFONOS = os.environ.get(
    'EKI_ENTREVISTAS_TELEFONOS', '573026480629',
).strip()
# Líneas de más. Vacío = se usan las dos de arriba y nada cambia.
# Formato: phone_id|e164|nombre;phone_id|e164|nombre
META_LINEAS = os.environ.get('META_LINEAS', '')
# True: las líneas activas del admin (Líneas de WhatsApp) reemplazan a META_LINEAS.
# Sin filas activas o con la tabla caída, sigue META_LINEAS y lo de arriba.
EKI_LINEAS_BD_ENABLED = os.environ.get('EKI_LINEAS_BD_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
EKI_LINEAS_BD_CACHE_SEG = int(os.environ.get('EKI_LINEAS_BD_CACHE_SEG', '60') or 60)
# True: twilio.rest.Client se instala una vez y decide el canal por ContextVar (seguro con hilos).
# False: cada turno cambia el atributo global y lo restaura, como siempre.
EKI_CLIENTE_CANAL_PERMANENTE = os.environ.get('EKI_CLIENTE_CANAL_PERMANENTE', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: cada turno y cada campaña de Meta copian estado_chat, estado_onboarding y contexto_temporal
# a la fila de su línea (EstadoLinea). El código sigue leyendo Estudiante; nada cambia para el usuario.
EKI_ESTADO_LINEA_ESCRITURA = os.environ.get('EKI_ESTADO_LINEA_ESCRITURA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: al empezar un turno de Meta, el estudiante toma el estado de la fila de esa línea (si la tiene).
# Cada línea sigue su propio curso. Prende también la escritura. Correr antes backfill_estado_linea --aplicar.
EKI_ESTADO_LINEA_LECTURA = os.environ.get('EKI_ESTADO_LINEA_LECTURA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# E4: al salir del turno o de la campaña, Estudiante no conserva el estado de esa línea.
# La fila EstadoLinea sí. Off = espejo en las columnas, como hoy. No prender hasta el listado por línea.
EKI_ESTADO_LINEA_SIN_ESPEJO = os.environ.get('EKI_ESTADO_LINEA_SIN_ESPEJO', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# G6: log / validar (warn) transiciones de estado. Off = el mismo setattr de siempre.
EKI_LOG_TRANSICIONES_ESTADO = os.environ.get('EKI_LOG_TRANSICIONES_ESTADO', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
EKI_VALIDAR_TRANSICIONES = os.environ.get('EKI_VALIDAR_TRANSICIONES', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: los mensajes del mismo teléfono se aplican en el orden de llegada a la base.
# False: el candado Redis evita simultáneos, pero un reintento puede adelantar al siguiente.
EKI_BANDEJA_ENTRADA = os.environ.get('EKI_BANDEJA_ENTRADA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: cada envío por Sender deja fila PENDIENTE/ENVIANDO/ENVIADO/ERROR/INCIERTO.
# False: no se escribe outbox; el Sender sigue igual. Distinto de EventOutbox (lago).
EKI_OUTBOX_ENVIO = os.environ.get('EKI_OUTBOX_ENVIO', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: en EB, sin Redis externo el proceso no arranca. False: cae a 127.0.0.1 como hoy.
EKI_REDIS_FAIL_CLOSED = os.environ.get('EKI_REDIS_FAIL_CLOSED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: el worker de eki-prod-final no escucha media_encode; lo deja a eki-ai-workers.
# False: las dos cajas lo escuchan, como hoy. Lo lee scripts/run_worker.sh (el env, no Django).
EKI_MEDIA_ENCODE_SOLO_AI = os.environ.get('EKI_MEDIA_ENCODE_SOLO_AI', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: eki-prod-final no indexa RAG (run_worker_rag.sh duerme); solo eki-ai-workers.
# False: las dos cajas escuchan rag_index, como hoy. Lo lee el script (el env, no Django).
EKI_RAG_INDEX_SOLO_AI = os.environ.get('EKI_RAG_INDEX_SOLO_AI', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Compat: bloque 2 ya no duerme el worker; las pausas siempre van a Celery countdown.
# El setting se lee en pocos tests viejos; el runtime ignora el valor.
EKI_ENTREGA_DELAYS_CELERY = os.environ.get('EKI_ENTREGA_DELAYS_CELERY', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: publicar crea versión inmutable y la cohorte queda fijada a la de inscripción.
# False: tablas pueden existir; la entrega sigue el curso vivo (bloque 4, default seguro).
EKI_CURSO_VERSIONES = os.environ.get('EKI_CURSO_VERSIONES', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: superficie constructor oficial (bloque 5) puede escribir módulos/bloques/mensajes.
# False: lectura de estructura ok; mutaciones no escriben (default seguro).
EKI_CONSTRUCTOR_CURSOS = os.environ.get('EKI_CONSTRUCTOR_CURSOS', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: portal B2B usa constructor/autoría (solo cursos de la org o eki_ops). Default apagado.
EKI_PORTAL_AUTORIA = os.environ.get('EKI_PORTAL_AUTORIA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: una línea con cursos en Líneas de WhatsApp ofrece solo esos (cursos empezados, primer módulo al confirmar).
# Con la lectura prendida, la línea de curso lineal pone en foco su único curso abierto. Lista vacía = todos.
EKI_CURSOS_POR_LINEA = os.environ.get('EKI_CURSOS_POR_LINEA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# True: al cerrar o abrir un estado del motor, contexto_temporal conserva curso en foco, certificado
# por enviar y empleabilidad (core.conversacion.claves_contexto). False: se pisa entero, como siempre.
EKI_CONTEXTO_CONSERVA_CLAVES = os.environ.get('EKI_CONTEXTO_CONSERVA_CLAVES', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Log eki.motor.turno con la duración de cada turno por estado y línea. Solo mide.
EKI_MEDIR_TURNO = os.environ.get('EKI_MEDIR_TURNO', 'true').strip().lower() in ('1', 'true', 'yes', 'on')
# Corte G — frase «Parte N de M» al cerrar módulo en el mismo turno (P-progreso). Default apagado.
EKI_FRASE_PROGRESO_TURNO = os.environ.get('EKI_FRASE_PROGRESO_TURNO', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Corte L3 — tras el Flow AgriCapital, oferta de cursos y cero menú Formación/Asesoría. Default apagado.
EKI_L3_SIN_MENU_TRAS_REGISTRO = os.environ.get(
    'EKI_L3_SIN_MENU_TRAS_REGISTRO', 'false',
).strip().lower() in ('1', 'true', 'yes', 'on')
# P-hecho — señal oficio+municipio en L1 o L3. No agrega, no guarda el texto. Default apagado.
EKI_HECHO_OFICIO_ENABLED = os.environ.get('EKI_HECHO_OFICIO_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# k-anonimato territorial por personas distintas y eventos aprendizaje.* en las dimensiones. Verificado 2026-12-30.
EKI_TERRITORIO_K_PERSONAS = os.environ.get('EKI_TERRITORIO_K_PERSONAS', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Señal de oficio para los cinco asesores y clasificador de reglas en sombra sobre sus turnos. Verificado 2026-12-30.
EKI_SENALES_ASESORES = os.environ.get('EKI_SENALES_ASESORES', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Asesoría de la línea principal: una pregunta abierta y el modelo elige el agente. Off = lista de agentes.
EKI_ASESORIA_PREGUNTA = os.environ.get('EKI_ASESORIA_PREGUNTA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
EKI_ASESORIA_MODELO = os.environ.get('EKI_ASESORIA_MODELO', 'gpt-6.1-terra')
# Indagación de la charla de entrada. Misma API. Precio el 30 de octubre de 2026:
# gpt-6-luna, $0.10 entrada y $0.50 salida por millón de tokens (contexto corto).
EKI_ASESORIA_ENTRADA_MODELO = os.environ.get('EKI_ASESORIA_ENTRADA_MODELO', 'gpt-6-luna')
# Ficha del negocio: contexto al derivar y a los agentes, tres preguntas y medición. Off = igual que antes.
EKI_ASESORIA_CONTEXTO = os.environ.get('EKI_ASESORIA_CONTEXTO', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Charla antes de derivar: cómo está, de dónde es y a qué se dedica. Off = la pregunta de siempre.
# No suma el cupo de las 60. Ver docs/PLAN_ENTRADA_ASESORIA.md (29 de octubre de 2026).
EKI_ASESORIA_ENTRADA = os.environ.get('EKI_ASESORIA_ENTRADA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
WHATSAPP_BUSINESS_ACCOUNT_ID = os.environ.get('WHATSAPP_BUSINESS_ACCOUNT_ID', '')  # WABA ID para crear templates
# Segunda cuenta de WhatsApp (línea 2). Vacío = no se listan plantillas de la principal en esa línea.
WHATSAPP_BUSINESS_ACCOUNT_ID_2 = os.environ.get('WHATSAPP_BUSINESS_ACCOUNT_ID_2', '')
WHATSAPP_APP_ID = os.environ.get('WHATSAPP_APP_ID', '')  # App ID: sube las fotos del carrusel
# App Secret de Meta: firma X-Hub-Signature-256 de message_template_status_update.
WHATSAPP_APP_SECRET = os.environ.get('WHATSAPP_APP_SECRET', '')
# False: sin secreto el POST de mensajes sigue (comportamiento actual).
# True: secreto vacío o firma inválida responden 403 antes de reclamar.
WHATSAPP_REQUIRE_SIGNATURE = os.environ.get('WHATSAPP_REQUIRE_SIGNATURE', 'False').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Campaña Meta (Graph). Apagar con EKI_CAMPANA_META_ENABLED=false. No afecta Campana Twilio.
EKI_CAMPANA_META_ENABLED = os.environ.get('EKI_CAMPANA_META_ENABLED', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Al entregar el último paso activo sin PreguntaModulo/examen: crear ModuloCompletado
# y posicionar en el siguiente módulo (evita OOB paso > n). Apagar: PASOS_AUTO_CERRAR_MODULO_SIN_PREGUNTA=false
PASOS_AUTO_CERRAR_MODULO_SIN_PREGUNTA = os.environ.get(
    'PASOS_AUTO_CERRAR_MODULO_SIN_PREGUNTA', 'true'
).strip().lower() in ('1', 'true', 'yes', 'on')

# ==========================================
# 📱 CREDENCIALES TWILIO
# ==========================================
TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN')
TWILIO_PHONE_NUMBER = os.environ.get('TWILIO_PHONE_NUMBER')
TWILIO_WHATSAPP_NUMBER = os.environ.get('TWILIO_WHATSAPP_NUMBER')
WHATSAPP_VERIFY_TOKEN = os.environ.get('WHATSAPP_VERIFY_TOKEN', 'eki_webhook_verify_token')
# URL completa POST para callbacks de estado (delivered/read/failed). Ej: https://tudominio.com/webhook/whatsapp/
TWILIO_STATUS_CALLBACK_URL = os.environ.get('TWILIO_STATUS_CALLBACK_URL', '').strip()
try:
    TWILIO_HTTP_TIMEOUT = float(os.environ.get('TWILIO_HTTP_TIMEOUT', '15') or '15')
except ValueError:
    TWILIO_HTTP_TIMEOUT = 15.0

# Firma Twilio (HMAC) en webhooks. Env explícito gana; si no: True en prod, False en DEBUG/tests.
_twilio_validate_sig = os.environ.get('TWILIO_VALIDATE_SIGNATURE', '').strip().lower()
_is_testing_runtime = (
    'test' in sys.argv
    or 'pytest' in ' '.join(sys.argv).lower()
    or os.environ.get('DJANGO_TEST') == '1'
)
if _twilio_validate_sig in ('1', 'true', 'yes', 'on'):
    TWILIO_VALIDATE_SIGNATURE = True
elif _twilio_validate_sig in ('0', 'false', 'no', 'off'):
    TWILIO_VALIDATE_SIGNATURE = False
else:
    TWILIO_VALIDATE_SIGNATURE = (not DEBUG) and (not _is_testing_runtime)
# Base pública (https://host) si el ALB/proxy firma una URL distinta a build_absolute_uri()
TWILIO_WEBHOOK_PUBLIC_URL = os.environ.get('TWILIO_WEBHOOK_PUBLIC_URL', '').strip()

# Slack ops (alertas módulos borrador, campañas). Vacío = desactivado.
EKI_SLACK_OPS_WEBHOOK = os.environ.get('EKI_SLACK_OPS_WEBHOOK', '').strip()
# Email a EMAIL_SOPORTE cuando media WA queda fallida tras reintentos (63019/63021).
EKI_MEDIA_FAIL_EMAIL = os.environ.get('EKI_MEDIA_FAIL_EMAIL', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Correos del pulso semanal de clientes (lunes 08:00 America/Bogota). Vacío = no envía.
EKI_REPORTE_CLIENTES_EMAIL = [
    parte.strip()
    for parte in os.environ.get('EKI_REPORTE_CLIENTES_EMAIL', '').split(',')
    if parte.strip() and parte.strip().count('@') == 1 and ' ' not in parte.strip()
]
# Base pública del admin (link del correo a /admin/novedades-eki/).
EKI_PUBLIC_BASE_URL = os.environ.get(
    'EKI_PUBLIC_BASE_URL', 'https://admin.eki.technology'
).rstrip('/')

# 📢 Templates de Twilio para envío masivo (deben estar aprobados)
TWILIO_TEMPLATE_ANUNCIO_GRUPAL = os.environ.get('TWILIO_TEMPLATE_ANUNCIO_GRUPAL', '')  # Content SID del template de anuncios
TWILIO_TEMPLATE_INVITACION_GRUPO = os.environ.get('TWILIO_TEMPLATE_INVITACION_GRUPO', '')  # Content SID del template de invitación
# Content SID histórico. El reenganche de las 08:00 ya no lo usa.
TWILIO_TEMPLATE_DRIP_REENGANCHE = os.environ.get('TWILIO_TEMPLATE_DRIP_REENGANCHE', '')
# Reenganche drip solo por Graph. Apagado hasta tener plantilla Utility aprobada.
META_REENGANCHE_ENABLED = os.environ.get('META_REENGANCHE_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
META_TEMPLATE_DRIP_REENGANCHE = os.environ.get('META_TEMPLATE_DRIP_REENGANCHE', '')
META_TEMPLATE_DRIP_IDIOMA = os.environ.get('META_TEMPLATE_DRIP_IDIOMA', 'es')
# Aviso «Módulo disponible» por calendario del cliente (admin → Avisos de módulo). Apagado por defecto.
EKI_AVISO_MODULO_DISPONIBLE_ENABLED = os.environ.get('EKI_AVISO_MODULO_DISPONIBLE_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Recordatorio a quien no avanza (admin → Recordatorios de curso). Apagado por defecto.
EKI_RECORDATORIO_CURSO_ENABLED = os.environ.get('EKI_RECORDATORIO_CURSO_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# P7 retención de texto en WhatsappLog (días). 0 = apagado; anonimizar_logs_viejos no-op.
LOG_RETENCION_DIAS = int(os.environ.get('LOG_RETENCION_DIAS', '0') or 0)
# P7: beat escribe y paneles leen ResumenDiarioCurso; con false, tareas no-op y KPIs en vivo.
EKI_RESUMEN_DIARIO_ENABLED = os.environ.get('EKI_RESUMEN_DIARIO_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Días sin reintentar recordatorio tras un error Meta con acción 'no_reintentar'
# (META_ERROR_ACCIONES: 131026, 131048, 131049; verificados 2026-10-03). 0 = sin bloqueo.
EKI_RECORDATORIO_DIAS_BLOQUEO_ERROR = int(os.environ.get('EKI_RECORDATORIO_DIAS_BLOQUEO_ERROR', '7') or 0)
# Apagado: los textos del Formador y el Compañero siguen como antes. Prender después de llenar
# "A quién va dirigido" en Cliente/Curso.
EKI_CONTEXTO_PARTICIPANTES_ENABLED = os.environ.get('EKI_CONTEXTO_PARTICIPANTES_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
EKI_AVISO_MODULO_VENTANA_HORAS = float(os.environ.get('EKI_AVISO_MODULO_VENTANA_HORAS', '24') or '24')
# Pausa entre plantillas, muy por debajo de WA_META_MPS (throughput verificado el 2026-10-25).
EKI_AVISO_MODULO_PAUSA_SEG = float(os.environ.get('EKI_AVISO_MODULO_PAUSA_SEG', '0.35') or '0.35')
# Vacío = diploma por imagen de sesión (ventana de 24 h). El nombre que se llena
# en Configuración Global manda si esta variable está vacía.
# Verificado 2026-10-08: header image + body {{1}} {{2}} {{3}} es el contrato de Graph.
META_TEMPLATE_DIPLOMA = os.environ.get('META_TEMPLATE_DIPLOMA', '')
META_TEMPLATE_DIPLOMA_IDIOMA = os.environ.get('META_TEMPLATE_DIPLOMA_IDIOMA', 'es')
# C3: si True, con cert ya emitido no se deja limbo en esperando_respuesta_reto.
# Default false = comportamiento actual. Verificado plan fricción 2026-11-14.
EKI_RETO_SI_CERT_EMITIDO = os.environ.get('EKI_RETO_SI_CERT_EMITIDO', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# C5: permite --aplicar en reconciliar_certificados_wa. Default off.
EKI_RECONCILIA_CERT_WA_APLICAR = os.environ.get(
    'EKI_RECONCILIA_CERT_WA_APLICAR', 'false'
).strip().lower() in ('1', 'true', 'yes', 'on')
# Piloto «Seguir» / «Tengo una duda» en líneas con menú y asesores. Listas de ids separadas por coma;
# vacías = nadie. Espera de la duda y tope diario de dudas de clase. Verificado 2026-12-30.
EKI_DOS_BOTONES_ENABLED = os.environ.get('EKI_DOS_BOTONES_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
EKI_DOS_BOTONES_ESTUDIANTES = os.environ.get('EKI_DOS_BOTONES_ESTUDIANTES', '')
EKI_DOS_BOTONES_CLIENTES = os.environ.get('EKI_DOS_BOTONES_CLIENTES', '')
EKI_DOS_BOTONES_ESPERA_SEG = int(os.environ.get('EKI_DOS_BOTONES_ESPERA_SEG', '1800') or '1800')
EKI_DOS_BOTONES_DUDAS_DIA = int(os.environ.get('EKI_DOS_BOTONES_DUDAS_DIA', '10') or '10')
# Puerta ACTIVO en lección: tip (media/lección) en vez de «No entendí».
# Default false = copy actual. Sin LLM. Verificado plan fricción 2026-11-17.
EKI_TURNO_LECCION_TIP = os.environ.get('EKI_TURNO_LECCION_TIP', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Puerta ACTIVO: una respuesta del Compañero a una pregunta clara, sin abrir reto.
# Default false. No cambia estado ni avanza el curso. Verificado plan fricción 2026-11-17.
EKI_TURNO_LECCION_COMPANERO = os.environ.get('EKI_TURNO_LECCION_COMPANERO', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Margen bajo las 24 h de Meta (131047). 23 h evita un texto libre rechazado por desfase de reloj.
# Verificado 2026-10-03: la tabla oficial dice más de 24 h desde la última respuesta del usuario.
try:
    WA_VENTANA_HORAS = int(os.environ.get('WA_VENTANA_HORAS', '23') or '23')
except (TypeError, ValueError):
    WA_VENTANA_HORAS = 23
# Centro de Éxito: días sin WhatsApp entrante para reenganche automático
try:
    DIAS_INACTIVIDAD_REENGANCHE = int(os.environ.get('DIAS_INACTIVIDAD_REENGANCHE', '7') or 7)
except (TypeError, ValueError):
    DIAS_INACTIVIDAD_REENGANCHE = 7
try:
    REENGANCHE_INACTIVOS_LIMITE = int(os.environ.get('REENGANCHE_INACTIVOS_LIMITE', '40') or 40)
except (TypeError, ValueError):
    REENGANCHE_INACTIVOS_LIMITE = 40
try:
    REENGANCHE_INACTIVOS_COOLDOWN_DIAS = int(
        os.environ.get('REENGANCHE_INACTIVOS_COOLDOWN_DIAS', '5') or 5
    )
except (TypeError, ValueError):
    REENGANCHE_INACTIVOS_COOLDOWN_DIAS = 5
EKI_NUMERO_WA_ESTADO_ENABLED = os.environ.get('EKI_NUMERO_WA_ESTADO_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
EKI_PAUSA_CAMPANA_CALIDAD_ROJA = os.environ.get('EKI_PAUSA_CAMPANA_CALIDAD_ROJA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
EKI_MEDIA_ID_ENABLED = os.environ.get('EKI_MEDIA_ID_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
REENGANCHE_INACTIVOS_ENABLED = os.environ.get('REENGANCHE_INACTIVOS_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
REENGANCHE_AB_ENABLED = os.environ.get('REENGANCHE_AB_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
EKI_ENTORNO_CARGA = os.environ.get('EKI_ENTORNO_CARGA', '').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
WA_HORARIO_SILENCIO = os.environ.get('WA_HORARIO_SILENCIO', '20:00-07:00')
try:
    WA_PROACTIVO_MAX_SEMANA = int(os.environ.get('WA_PROACTIVO_MAX_SEMANA', '3') or 3)
except (TypeError, ValueError):
    WA_PROACTIVO_MAX_SEMANA = 3
META_TEMPLATE_INACTIVOS_REENGANCHE = os.environ.get('META_TEMPLATE_INACTIVOS_REENGANCHE', '')
META_TEMPLATE_INACTIVOS_REENGANCHE_A = os.environ.get('META_TEMPLATE_INACTIVOS_REENGANCHE_A', '')
META_TEMPLATE_INACTIVOS_REENGANCHE_B = os.environ.get('META_TEMPLATE_INACTIVOS_REENGANCHE_B', '')

# ==========================================
# 🤖 OPENAI API
# ==========================================
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')

# ==========================================
# 🎬 COURSE ENGINE (feat/course-engine — local-first, no prod por defecto)
# ==========================================
COURSE_ENGINE_ENABLED = os.environ.get('COURSE_ENGINE_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
COURSE_ENGINE_TTS_PROVIDER = os.environ.get('COURSE_ENGINE_TTS_PROVIDER', 'elevenlabs').strip().lower()
COURSE_ENGINE_TTS_FALLBACK_OPENAI = os.environ.get('COURSE_ENGINE_TTS_FALLBACK_OPENAI', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
COURSE_ENGINE_LOCAL_DIR = os.environ.get('COURSE_ENGINE_LOCAL_DIR', '')
# ElevenLabs — voz natural ES: crear/clonar voz en elevenlabs.io → Voice Library
ELEVENLABS_API_KEY = os.environ.get('ELEVENLABS_API_KEY')
ELEVENLABS_VOICE_ID = os.environ.get('ELEVENLABS_VOICE_ID', '')
ELEVENLABS_MODEL_ID = os.environ.get('ELEVENLABS_MODEL_ID', 'eleven_multilingual_v2')
# Video: frases cortas por escena. Podcast: monólogo 2–4 min (mismo default; override en EB).
ELEVENLABS_MODEL_ID_VIDEO = os.environ.get(
    'ELEVENLABS_MODEL_ID_VIDEO',
    os.environ.get('ELEVENLABS_MODEL_ID', 'eleven_multilingual_v2'),
)
ELEVENLABS_MODEL_ID_PODCAST = os.environ.get(
    'ELEVENLABS_MODEL_ID_PODCAST',
    os.environ.get('ELEVENLABS_MODEL_ID', 'eleven_multilingual_v2'),
)
COURSE_ENGINE_DRY_RUN = os.environ.get('COURSE_ENGINE_DRY_RUN', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
COURSE_ENGINE_MAX_USD_PER_RUN = float(os.environ.get('COURSE_ENGINE_MAX_USD_PER_RUN', '2') or 2)
COURSE_ENGINE_IMAGE_MODEL = os.environ.get('COURSE_ENGINE_IMAGE_MODEL', 'gpt-image-1')
COURSE_ENGINE_IMAGE_QUALITY = os.environ.get('COURSE_ENGINE_IMAGE_QUALITY', '')
# Runway Dev — video IA (tier estandar/premium)
RUNWAY_API_KEY = os.environ.get('RUNWAY_API_KEY', '')
RUNWAY_IMAGE_TO_VIDEO_MODEL = os.environ.get('RUNWAY_IMAGE_TO_VIDEO_MODEL', 'gen4_turbo')
RUNWAY_TEXT_TO_VIDEO_MODEL = os.environ.get('RUNWAY_TEXT_TO_VIDEO_MODEL', 'gen4.5')
RUNWAY_DURATION_SEC = int(os.environ.get('RUNWAY_DURATION_SEC', '4') or 4)
RUNWAY_RATIO = os.environ.get('RUNWAY_RATIO', '1280:720')
# Catalogo voces eki (JSON en EB) — default 2F+2M en voice_config.DEFAULT_VOICES
try:
    import json as _json

    _voices_json = os.environ.get('COURSE_ENGINE_VOICES_JSON', '').strip()
    COURSE_ENGINE_VOICES = _json.loads(_voices_json) if _voices_json else []
except (TypeError, ValueError):
    COURSE_ENGINE_VOICES = []

# ==========================================
# 🌾 BOT COMERCIAL IA (Nodo Comercial)
# ==========================================
BOT_COMERCIAL_CLIENTE_ID = os.environ.get('BOT_COMERCIAL_CLIENTE_ID', '0')
BOT_COMERCIAL_CURSO_ID = os.environ.get('BOT_COMERCIAL_CURSO_ID', '0')
BOT_COMERCIAL_WHATSAPP_NUMBER = os.environ.get('BOT_COMERCIAL_WHATSAPP_NUMBER', '')
BOT_COMERCIAL_RAG_CANAL = os.environ.get('BOT_COMERCIAL_RAG_CANAL', 'bot_comercial')
BOT_COMERCIAL_OPENAI_MODEL = os.environ.get('BOT_COMERCIAL_OPENAI_MODEL', 'gpt-6.1-terra')
BOT_COMERCIAL_MODEL_TECNICO = os.environ.get('BOT_COMERCIAL_MODEL_TECNICO', 'gpt-6.2-sol')
BOT_COMERCIAL_MODEL_ROUTER = os.environ.get('BOT_COMERCIAL_MODEL_ROUTER', 'gpt-6-luna')
BOT_COMERCIAL_ROUTER_USE_NANO = os.environ.get('BOT_COMERCIAL_ROUTER_USE_NANO', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
try:
    BOT_COMERCIAL_RAG_MIN_SIMILARITY = float(os.environ.get('BOT_COMERCIAL_RAG_MIN_SIMILARITY', '0.52'))
except (TypeError, ValueError):
    BOT_COMERCIAL_RAG_MIN_SIMILARITY = 0.52
# Si true, no inyecta al prompt chunks por debajo del umbral (reduce alucinación por contexto basura)
BOT_COMERCIAL_RAG_FILTER_CHUNKS = os.environ.get('BOT_COMERCIAL_RAG_FILTER_CHUNKS', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
BOT_COMERCIAL_VISION_MODEL = os.environ.get('BOT_COMERCIAL_VISION_MODEL', 'gpt-6.1-terra')
# Extracción PDF para RAG (PyMuPDF + OCR Tesseract en servidores con tesseract instalado)
RAG_PDF_OCR_ENABLED = os.environ.get('RAG_PDF_OCR_ENABLED', 'True').strip().lower() in ('1', 'true', 'yes', 'on')
RAG_PDF_OCR_LANG = os.environ.get('RAG_PDF_OCR_LANG', 'spa+eng')
try:
    RAG_PDF_OCR_MAX_PAGES = int(os.environ.get('RAG_PDF_OCR_MAX_PAGES', '8'))
except (TypeError, ValueError):
    RAG_PDF_OCR_MAX_PAGES = 8
try:
    RAG_INDEX_TASK_STAGGER_SECONDS = int(os.environ.get('RAG_INDEX_TASK_STAGGER_SECONDS', '12'))
except (TypeError, ValueError):
    RAG_INDEX_TASK_STAGGER_SECONDS = 12
# Límite de tokens de salida del chat (menor = respuesta WhatsApp más corta y barata).
try:
    BOT_COMERCIAL_OPENAI_MAX_TOKENS = int(os.environ.get('BOT_COMERCIAL_OPENAI_MAX_TOKENS', '420'))
except (TypeError, ValueError):
    BOT_COMERCIAL_OPENAI_MAX_TOKENS = 420
# Tope de consultas Nat por teléfono / 24h (INCOMING BOT_COMERCIAL). 0 = sin límite.
try:
    BOT_COMERCIAL_MAX_PREGUNTAS_DIA = int(
        os.environ.get('BOT_COMERCIAL_MAX_PREGUNTAS_DIA', '40')
    )
except (TypeError, ValueError):
    BOT_COMERCIAL_MAX_PREGUNTAS_DIA = 40
BOT_COMERCIAL_CUOTA_MSG = os.environ.get('BOT_COMERCIAL_CUOTA_MSG', '').strip()
# Agrosavia live (repo público) — P0: enriquecer cuando RAG es corto o consulta agro.
BOT_COMERCIAL_AGROSAVIA_ENABLED = os.environ.get(
    'BOT_COMERCIAL_AGROSAVIA_ENABLED', 'true'
).strip().lower() in ('1', 'true', 'yes', 'on')
try:
    BOT_COMERCIAL_AGROSAVIA_MIN_RAG_CHARS = int(
        os.environ.get('BOT_COMERCIAL_AGROSAVIA_MIN_RAG_CHARS', '1400')
    )
except (TypeError, ValueError):
    BOT_COMERCIAL_AGROSAVIA_MIN_RAG_CHARS = 1400
try:
    BOT_COMERCIAL_AGROSAVIA_SIZE = int(os.environ.get('BOT_COMERCIAL_AGROSAVIA_SIZE', '3'))
except (TypeError, ValueError):
    BOT_COMERCIAL_AGROSAVIA_SIZE = 3
try:
    BOT_COMERCIAL_AGROSAVIA_MAX_CHARS = int(
        os.environ.get('BOT_COMERCIAL_AGROSAVIA_MAX_CHARS', '2200')
    )
except (TypeError, ValueError):
    BOT_COMERCIAL_AGROSAVIA_MAX_CHARS = 2200
# FAO live solo para Ventas eki. Apagar con BOT_VENTAS_FAO_ENABLED=false.
# Umbral de la API verificado el 8 de octubre de 2026: el WAF exige User-Agent de navegador.
BOT_VENTAS_FAO_ENABLED = os.environ.get(
    'BOT_VENTAS_FAO_ENABLED', 'true'
).strip().lower() in ('1', 'true', 'yes', 'on')
try:
    BOT_VENTAS_FAO_SIZE = int(os.environ.get('BOT_VENTAS_FAO_SIZE', '3'))
except (TypeError, ValueError):
    BOT_VENTAS_FAO_SIZE = 3
try:
    BOT_VENTAS_FAO_MAX_CHARS = int(os.environ.get('BOT_VENTAS_FAO_MAX_CHARS', '1800'))
except (TypeError, ValueError):
    BOT_VENTAS_FAO_MAX_CHARS = 1800
# Nat + Open-Meteo: probabilidad climática por municipio (WhatsApp)
NAT_OPEN_METEO_ENABLED = os.environ.get('NAT_OPEN_METEO_ENABLED', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Cierres de impacto en agrónomo, finanzas, ventas y campo. Pausados el 14 de octubre de 2026.
# Reactivar con PREGUNTA_IMPACTO_AGENTES=true.
PREGUNTA_IMPACTO_AGENTES = os.environ.get('PREGUNTA_IMPACTO_AGENTES', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
try:
    NAT_OPEN_METEO_TIMEOUT = float(os.environ.get('NAT_OPEN_METEO_TIMEOUT', '4'))
except (TypeError, ValueError):
    NAT_OPEN_METEO_TIMEOUT = 4.0
try:
    NAT_OPEN_METEO_CACHE_SECONDS = int(os.environ.get('NAT_OPEN_METEO_CACHE_SECONDS', '3600'))
except (TypeError, ValueError):
    NAT_OPEN_METEO_CACHE_SECONDS = 3600
# Cuánto texto RAG inyectar al prompt del bot comercial (menor = menos latencia).
try:
    BOT_COMERCIAL_RAG_TOP_K = int(os.environ.get('BOT_COMERCIAL_RAG_TOP_K', '4'))
except (TypeError, ValueError):
    BOT_COMERCIAL_RAG_TOP_K = 4
BOT_COMERCIAL_RAG_TOP_K = max(2, min(BOT_COMERCIAL_RAG_TOP_K, 12))
try:
    BOT_COMERCIAL_RAG_MAX_CHARS = int(os.environ.get('BOT_COMERCIAL_RAG_MAX_CHARS', '1200'))
except (TypeError, ValueError):
    BOT_COMERCIAL_RAG_MAX_CHARS = 1200
BOT_COMERCIAL_RAG_MAX_CHARS = max(400, min(BOT_COMERCIAL_RAG_MAX_CHARS, 2500))
try:
    BOT_COMERCIAL_RAG_QUERY_TIMEOUT = int(os.environ.get('BOT_COMERCIAL_RAG_QUERY_TIMEOUT', '55'))
except (TypeError, ValueError):
    BOT_COMERCIAL_RAG_QUERY_TIMEOUT = 55
BOT_COMERCIAL_RAG_QUERY_TIMEOUT = max(20, min(BOT_COMERCIAL_RAG_QUERY_TIMEOUT, 120))
# Chroma vectorial en webhook Nat: off en prod hasta estabilizar (fallback documental + LLM).
BOT_COMERCIAL_RAG_VECTORIAL = os.environ.get('BOT_COMERCIAL_RAG_VECTORIAL', 'True') == 'True'
# Fallback leyendo Excel/PDF en webhook; con t3.medium defaults más altos (bajar vía env si hace falta).
BOT_COMERCIAL_RAG_FILE_FALLBACK = os.environ.get('BOT_COMERCIAL_RAG_FILE_FALLBACK', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
try:
    BOT_COMERCIAL_RAG_FALLBACK_MAX_DOCS = int(os.environ.get('BOT_COMERCIAL_RAG_FALLBACK_MAX_DOCS', '4'))
except (TypeError, ValueError):
    BOT_COMERCIAL_RAG_FALLBACK_MAX_DOCS = 4
BOT_COMERCIAL_RAG_FALLBACK_MAX_DOCS = max(1, min(BOT_COMERCIAL_RAG_FALLBACK_MAX_DOCS, 12))
try:
    BOT_COMERCIAL_RAG_FALLBACK_XLSX_ROWS = int(os.environ.get('BOT_COMERCIAL_RAG_FALLBACK_XLSX_ROWS', '2000'))
except (TypeError, ValueError):
    BOT_COMERCIAL_RAG_FALLBACK_XLSX_ROWS = 2000
BOT_COMERCIAL_RAG_FALLBACK_XLSX_ROWS = max(120, min(BOT_COMERCIAL_RAG_FALLBACK_XLSX_ROWS, 8000))
# Modelo para búsqueda web (Responses API).
BOT_COMERCIAL_WEB_SEARCH_MODEL = os.environ.get('BOT_COMERCIAL_WEB_SEARCH_MODEL', 'gpt-6.1-terra').strip()
BOT_COMERCIAL_FORCE_ROUTING = os.environ.get('BOT_COMERCIAL_FORCE_ROUTING', 'false').strip().lower() in ['1', 'true', 'yes', 'on']
# Sandbox agentes + cursos del menú: transporte Meta Cloud API (no Twilio).
# Cursos de producción siguen en Twilio. Número E164 de la línea Meta:
BOT_COMERCIAL_SANDBOX_NUMBER = os.environ.get('BOT_COMERCIAL_SANDBOX_NUMBER', '14155238886')
SANDBOX_PROVEEDOR = (os.environ.get('SANDBOX_PROVEEDOR', 'meta') or 'meta').strip().lower()
SANDBOX_WHATSAPP_PHONE_ID = (os.environ.get('SANDBOX_WHATSAPP_PHONE_ID', '') or '').strip()
SANDBOX_MENU_ENABLED = os.environ.get('SANDBOX_MENU_ENABLED', 'true').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Tope de IA en la línea Meta 301 (agentes + Nat de ese menú).
try:
    SANDBOX_IA_MAX_TOKENS = int(os.environ.get('SANDBOX_IA_MAX_TOKENS', '280') or 280)
except (TypeError, ValueError):
    SANDBOX_IA_MAX_TOKENS = 280
SANDBOX_IA_MAX_TOKENS = max(120, min(SANDBOX_IA_MAX_TOKENS, 400))
try:
    SANDBOX_AGENTE_MAX_TURNOS = int(os.environ.get('SANDBOX_AGENTE_MAX_TURNOS', '8') or 8)
except (TypeError, ValueError):
    SANDBOX_AGENTE_MAX_TURNOS = 8
try:
    SANDBOX_IA_MAX_RESPUESTAS_DIA = int(os.environ.get('SANDBOX_IA_MAX_RESPUESTAS_DIA', '30') or 30)
except (TypeError, ValueError):
    SANDBOX_IA_MAX_RESPUESTAS_DIA = 30
try:
    SANDBOX_IA_MAX_RESPUESTAS_MES = int(os.environ.get('SANDBOX_IA_MAX_RESPUESTAS_MES', '30') or 30)
except (TypeError, ValueError):
    SANDBOX_IA_MAX_RESPUESTAS_MES = 30
SANDBOX_IA_MAX_RESPUESTAS_MES = max(5, min(SANDBOX_IA_MAX_RESPUESTAS_MES, 60))
# Plan para números sin plan propio ni de su organización: '' (nada), curso_asesor, dos_cursos, asesor_60.
LINEA_META_PLAN_DEFAULT = os.environ.get('LINEA_META_PLAN_DEFAULT', '').strip()
# Reacción sobre la pregunta mientras el asesor responde (vacío = desactivada).
SANDBOX_REACCION_ESPERA = os.environ.get('SANDBOX_REACCION_ESPERA', '⏳').strip()
# Reacción cuando llega la respuesta (vacío = quitar la reacción).
SANDBOX_REACCION_FIN = os.environ.get('SANDBOX_REACCION_FIN', '✅').strip()
# Con SANDBOX_PROVEEDOR=twilio la línea es solo de demos: plan para quien no tenga uno propio.
LINEA_DEMO_TWILIO_PLAN = os.environ.get('LINEA_DEMO_TWILIO_PLAN', 'curso_asesor').strip()
# % de preguntas a Coach/Profe/Ventas que quedan como sugerencia para revisar en el admin.
try:
    AGENTES_CAPTURA_PORCENTAJE = int(os.environ.get('AGENTES_CAPTURA_PORCENTAJE', '15') or 15)
except (TypeError, ValueError):
    AGENTES_CAPTURA_PORCENTAJE = 15
# Event Engine / Data Lake v0 (outbox → S3 lake/raw/…). Off por defecto en prod.
DATA_LAKE_ENABLED = os.environ.get('DATA_LAKE_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
DATA_LAKE_PSEUDO_SALT = os.environ.get('DATA_LAKE_PSEUDO_SALT', 'eki-lake-v0')
DATA_LAKE_S3_PREFIX = os.environ.get('DATA_LAKE_S3_PREFIX', '').strip()
EVENT_ENGINE_EMIT_TELEMETRIA = os.environ.get(
    'EVENT_ENGINE_EMIT_TELEMETRIA', 'true'
).strip().lower() in ('1', 'true', 'yes', 'on')
try:
    ALERTA_TERRITORIAL_VENTANA_HORAS = int(
        os.environ.get('ALERTA_TERRITORIAL_VENTANA_HORAS', '72')
    )
except (TypeError, ValueError):
    ALERTA_TERRITORIAL_VENTANA_HORAS = 72
try:
    ALERTA_TERRITORIAL_MIN_K = int(os.environ.get('ALERTA_TERRITORIAL_MIN_K', '3'))
except (TypeError, ValueError):
    ALERTA_TERRITORIAL_MIN_K = 3
# IQ Rural v0: agregados k-anonimizados (calibración admin; sin índice publicado).
try:
    EKI_IQ_RURAL_K = int(os.environ.get('EKI_IQ_RURAL_K', '10'))
except (TypeError, ValueError):
    EKI_IQ_RURAL_K = 10
EKI_IQ_RURAL_AGREGADOS_ENABLED = os.environ.get(
    'EKI_IQ_RURAL_AGREGADOS_ENABLED', 'false'
).strip().lower() in ('1', 'true', 'yes', 'on')
# Fase B: clasificador territorial sombra (plagas + empleo). No cambia copy WA.
SENAL_CLASIFICADOR_ENABLED = os.environ.get(
    'SENAL_CLASIFICADOR_ENABLED', 'true'
).strip().lower() in ('1', 'true', 'yes', 'on')
SENAL_PERSISTIR_SENALES = os.environ.get(
    'SENAL_PERSISTIR_SENALES', 'true'
).strip().lower() in ('1', 'true', 'yes', 'on')
# Kill switch eki.ia (Nat): no llama LLM; responde con reglas + catálogo/RAG.
# Alias EKI_NAT_LLM_DISABLED por compat. Por org: Cliente.desactivar_llm_comercial.
_EKI_IA_LLM_DISABLED_RAW = (
    os.environ.get('EKI_IA_LLM_DISABLED')
    or os.environ.get('EKI_NAT_LLM_DISABLED')
    or 'false'
)
EKI_IA_LLM_DISABLED = str(_EKI_IA_LLM_DISABLED_RAW).strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Carrusel demo programas (solo prospectos). Vacío = fallback texto hasta HX aprobado.
EKI_DEMO_CAROUSEL_ENABLED = os.environ.get(
    'EKI_DEMO_CAROUSEL_ENABLED', 'true'
).strip().lower() in ('1', 'true', 'yes', 'on')
EKI_DEMO_CAROUSEL_CONTENT_SID = os.environ.get(
    'EKI_DEMO_CAROUSEL_CONTENT_SID', ''
).strip()
# Curso copia de «Tome las riendas» (cliente eki Demo). Vacío = Quiero demo solo manda CTA.
EKI_DEMO_RIENDAS_CURSO_ID = os.environ.get('EKI_DEMO_RIENDAS_CURSO_ID', '').strip()
BOT_COMERCIAL_WEB_FALLBACK_ENABLED = os.environ.get('BOT_COMERCIAL_WEB_FALLBACK_ENABLED', 'true').strip().lower() in ['1', 'true', 'yes', 'on']
try:
    BOT_COMERCIAL_WEB_FALLBACK_TIMEOUT = float(os.environ.get('BOT_COMERCIAL_WEB_FALLBACK_TIMEOUT', '6'))
except (TypeError, ValueError):
    BOT_COMERCIAL_WEB_FALLBACK_TIMEOUT = 6.0
try:
    BOT_COMERCIAL_WEB_FALLBACK_MAX_FUENTES = int(os.environ.get('BOT_COMERCIAL_WEB_FALLBACK_MAX_FUENTES', '4'))
except (TypeError, ValueError):
    BOT_COMERCIAL_WEB_FALLBACK_MAX_FUENTES = 4

# Memoria conversacional (WhatsappLog BOT_COMERCIAL): más turnos/chars = menos “amnesia”.
try:
    BOT_COMERCIAL_MEMORY_TURNOS = int(os.environ.get('BOT_COMERCIAL_MEMORY_TURNOS', '12'))
except (TypeError, ValueError):
    BOT_COMERCIAL_MEMORY_TURNOS = 12
try:
    BOT_COMERCIAL_MEMORY_MAX_CHARS = int(os.environ.get('BOT_COMERCIAL_MEMORY_MAX_CHARS', '3600'))
except (TypeError, ValueError):
    BOT_COMERCIAL_MEMORY_MAX_CHARS = 3600
# Texto extra para el system prompt (sin romper RAG-first); multilínea vía env.
BOT_COMERCIAL_SYSTEM_PROMPT_EXTRA = os.environ.get('BOT_COMERCIAL_SYSTEM_PROMPT_EXTRA', '').strip()
# gpt-6*: none|low|medium|high. minimal no lo aceptan terra, sol ni luna.
# low evita gastar todo el cupo en reasoning vacío. sol rechaza none.
BOT_COMERCIAL_REASONING_EFFORT = os.environ.get('BOT_COMERCIAL_REASONING_EFFORT', 'low').strip().lower() or 'low'

# ==========================================
# Videos por enlace corto (aperturas). OFF: WhatsApp sigue adjuntando el archivo.
# ON (EKI_VIDEO_SHORTLINKS=1): el video sale como https://videos.eki.technology/v/<token>
# ==========================================
_EKI_VSL = os.environ.get('EKI_VIDEO_SHORTLINKS', '').strip().lower()
EKI_VIDEO_SHORTLINKS = _EKI_VSL in ('1', 'true', 'yes', 'on')
VIDEO_PUBLIC_BASE_URL = os.environ.get(
    'VIDEO_PUBLIC_BASE_URL',
    'https://videos.eki.technology',
).strip().rstrip('/')

# ==========================================
# Certificados — URL pública del QR (página eki)
# ==========================================
# Público (QR). No usar admin.* — subdominio dedicado + CNAME en Cloudflare.
CERTIFICADO_VERIFICACION_BASE_URL = os.environ.get(
    'CERTIFICADO_VERIFICACION_BASE_URL',
    'https://certificados.eki.technology',
).strip().rstrip('/')
# CORS: origen permitido para llamadas al API de verificación.
CERT_VERIFICATION_ALLOWED_ORIGIN = os.environ.get(
    'CERT_VERIFICATION_ALLOWED_ORIGIN',
    '*',
).strip().rstrip('/')
# Copia WhatsApp del diploma. Cloud API: imagen ≤5 MB (WHATSAPP_IMAGE_MAX_BYTES,
# verificado 2026-10-04). Lado 1600: nítido en el teléfono; Meta comprime igual.
# Maestro 4096: tope para no guardar PNG de 20k px. Verificado 2026-11-11.
try:
    CERT_WA_LADO_MAX = int(os.environ.get('CERT_WA_LADO_MAX', '1600') or '1600')
except (TypeError, ValueError):
    CERT_WA_LADO_MAX = 1600
try:
    CERT_MAESTRO_LADO_MAX = int(os.environ.get('CERT_MAESTRO_LADO_MAX', '4096') or '4096')
except (TypeError, ValueError):
    CERT_MAESTRO_LADO_MAX = 4096
# Diseño eki sin fondo subido: A4 apaisado ~300 DPI (297×210 mm).
# Verificado 2026-11-12. El fondo de Canva, si existe, manda el tamaño.
try:
    CERT_DISENO_EKI_ANCHO = int(os.environ.get('CERT_DISENO_EKI_ANCHO', '3508') or '3508')
except (TypeError, ValueError):
    CERT_DISENO_EKI_ANCHO = 3508
try:
    CERT_DISENO_EKI_ALTO = int(os.environ.get('CERT_DISENO_EKI_ALTO', '2480') or '2480')
except (TypeError, ValueError):
    CERT_DISENO_EKI_ALTO = 2480
# Corte 1b. Off: el diploma se pinta en el turno del chat (comportamiento actual).
# On: crear_certificado_automatico encola generar_certificado_async y el cierre
# dice «se está generando»; el worker pinta y envía. Default off hasta smoke.
EKI_CERTIFICADO_ASYNC = os.environ.get('EKI_CERTIFICADO_ASYNC', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Corte 3 expediente: el diploma sale por reglas, no solo por post_save.
# Off = comportamiento actual (completado + fecha_completado → emite).
# On = módulos publicados recorridos + evaluación respondida si existía;
# llegar a la pregunta abierta final no crea Certificado.
# Verificado plan docs/PLAN_EXPEDIENTE_APRENDIZAJE_EKI.md 2026-11-18.
EKI_DIPLOMA_LEE_REGLAS = os.environ.get('EKI_DIPLOMA_LEE_REGLAS', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Corte 5 expediente: sin preguntas, la nota del certificado *nuevo* queda vacía.
# Off = calcular_calificacion_curso sigue devolviendo 100.0 (comportamiento actual).
# On = sin preguntas → None en el certificado nuevo; PDF ya emitidos no se tocan.
# Verificado plan docs/PLAN_EXPEDIENTE_APRENDIZAJE_EKI.md 2026-11-18.
EKI_DIPLOMA_NOTA_VACIA_SIN_PREGUNTAS = os.environ.get(
    'EKI_DIPLOMA_NOTA_VACIA_SIN_PREGUNTAS', 'false'
).strip().lower() in ('1', 'true', 'yes', 'on')

# ==========================================
# 🌱 AGRONEXO — alias legacy de BOT_COMERCIAL (canal unificado bot_comercial)
# ==========================================
AGRONEXO_CLIENTE_ID = os.environ.get('AGRONEXO_CLIENTE_ID', BOT_COMERCIAL_CLIENTE_ID)
AGRONEXO_CURSO_ID = os.environ.get('AGRONEXO_CURSO_ID', BOT_COMERCIAL_CURSO_ID)
AGRONEXO_WHATSAPP_NUMBER = os.environ.get('AGRONEXO_WHATSAPP_NUMBER', BOT_COMERCIAL_WHATSAPP_NUMBER)
AGRONEXO_RAG_CANAL = os.environ.get('AGRONEXO_RAG_CANAL', 'agro_nexo')
AGRONEXO_OPENAI_MODEL = os.environ.get('AGRONEXO_OPENAI_MODEL', BOT_COMERCIAL_OPENAI_MODEL)
AGRONEXO_VISION_MODEL = os.environ.get('AGRONEXO_VISION_MODEL', BOT_COMERCIAL_VISION_MODEL)

# ==========================================
# 🔐 API INTEGRACION (ANGULAR / LXP)
# ==========================================
INTEGRACION_API_KEY = os.environ.get('INTEGRACION_API_KEY', '')
INTEGRACION_API_ALLOWED_ORIGINS = os.environ.get('INTEGRACION_API_ALLOWED_ORIGINS', '*')
try:
    INTEGRACION_API_MAX_DIAS = int(os.environ.get('INTEGRACION_API_MAX_DIAS', '31'))
except (TypeError, ValueError):
    INTEGRACION_API_MAX_DIAS = 31
# API key obligatoria en prod: si la key está vacía no abrir la puerta.
_integracion_require = os.environ.get('INTEGRACION_API_REQUIRE_KEY', '').strip().lower()
if _integracion_require in ('1', 'true', 'yes', 'on'):
    INTEGRACION_API_REQUIRE_KEY = True
elif _integracion_require in ('0', 'false', 'no', 'off'):
    INTEGRACION_API_REQUIRE_KEY = False
else:
    INTEGRACION_API_REQUIRE_KEY = (not DEBUG) and (not _is_testing_runtime)
try:
    INTEGRACION_API_RATE_LIMIT = int(os.environ.get('INTEGRACION_API_RATE_LIMIT', '120') or 120)
except (TypeError, ValueError):
    INTEGRACION_API_RATE_LIMIT = 120
try:
    INTEGRACION_API_RATE_PERIOD = int(os.environ.get('INTEGRACION_API_RATE_PERIOD', '60') or 60)
except (TypeError, ValueError):
    INTEGRACION_API_RATE_PERIOD = 60

# ==========================================
# 🤖 GOOGLE GEMINI API
# ==========================================
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')

# ==========================================
# 🤖 COHERE AI API (100 llamadas/min gratis)
# ==========================================
COHERE_API_KEY = os.environ.get('COHERE_API_KEY')

# ==========================================
# 🎤 VOSK - TRANSCRIPCIÓN DE AUDIO (GRATIS)
# ==========================================
# Modelo de reconocimiento de voz offline completamente gratuito
# Descargar modelo: python setup_vosk.py
VOSK_MODEL_PATH = os.path.join(BASE_DIR, 'models', 'vosk-model-small-es-0.42')

# ==========================================
# 📁 ARCHIVOS MULTIMEDIA (Audios de WhatsApp)
# ==========================================
# En desarrollo local: usa carpeta media/
# En producción: usa AWS S3 para persistencia

# AUTO-DETECCION DE PRODUCCION / S3
import logging
logger = logging.getLogger(__name__)

_settings_mod = os.environ.get('DJANGO_SETTINGS_MODULE', '')
_force_s3_local = os.environ.get('EKI_USE_S3_LOCAL', '').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
if _settings_mod.endswith('settings_production') or _ON_EB:
    sys.stderr.write("[PRODUCCION DETECTADA - FORZANDO S3]\n")
    USE_S3 = True
elif _force_s3_local:
    # Opt-in: probar S3 desde laptop sin settings_production
    USE_S3 = True
else:
    # Ignora USE_S3=True del .env de prod en desarrollo local (menos fricción).
    USE_S3 = False

sys.stderr.write(f"[USE_S3 = {USE_S3}]\n")

if USE_S3:
    # ☁️ AWS S3 Configuration
    # Usar IAM Instance Profile en lugar de credenciales hardcodeadas (más seguro)
    # Si hay credenciales en variables de entorno, las usa; sino usa el rol de EC2
    AWS_ACCESS_KEY_ID = os.environ.get('AWS_ACCESS_KEY_ID', None)
    AWS_SECRET_ACCESS_KEY = os.environ.get('AWS_SECRET_ACCESS_KEY', None)
    
    AWS_STORAGE_BUCKET_NAME = os.environ.get('AWS_STORAGE_BUCKET_NAME')
    AWS_S3_REGION_NAME = os.environ.get('AWS_S3_REGION_NAME', 'us-east-2')
    AWS_S3_CUSTOM_DOMAIN = f'{AWS_STORAGE_BUCKET_NAME}.s3.{AWS_S3_REGION_NAME}.amazonaws.com'
    
    # Configuración de archivos multimedia en S3
    DEFAULT_FILE_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
    STORAGES = {
        **globals().get('STORAGES', {}),
        'default': {
            'BACKEND': 'storages.backends.s3boto3.S3Boto3Storage',
        },
        'staticfiles': {
            'BACKEND': 'mvp_project.staticfiles_storage.EkiManifestStaticFilesStorage',
        },
    }
    MEDIA_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/media/'
    
    # Configuración de seguridad S3
    # 🎬 MULTIMEDIA PÚBLICO: Videos/imágenes deben ser accesibles por WhatsApp
    AWS_DEFAULT_ACL = 'public-read'  # Hacer archivos públicos automáticamente
    AWS_S3_OBJECT_PARAMETERS = {
        'CacheControl': 'max-age=86400',
    }
    AWS_QUERYSTRING_AUTH = False  # URLs públicas sin firma (necesario para WhatsApp)
    AWS_S3_FILE_OVERWRITE = False  # No sobreescribir archivos
    
    # Debug logging MEJORADO
    sys.stderr.write("\n" + "="*70 + "\n")
    sys.stderr.write("[S3 CONFIGURACION APLICADA]\n")
    sys.stderr.write(f"[BUCKET] {AWS_STORAGE_BUCKET_NAME}\n")
    sys.stderr.write(f"[REGION] {AWS_S3_REGION_NAME}\n")
    sys.stderr.write(f"[ACCESS_KEY] {AWS_ACCESS_KEY_ID[:10] if AWS_ACCESS_KEY_ID else 'NOT SET'}...\n")
    sys.stderr.write(f"[DEFAULT_FILE_STORAGE] {DEFAULT_FILE_STORAGE}\n")
    sys.stderr.write(f"[MEDIA_URL] {MEDIA_URL}\n")
    
    # Verificar si storages está disponible
    try:
        import storages
        sys.stderr.write(f"[DJANGO-STORAGES] Instalado correctamente v{storages.__version__}\n")
    except ImportError as e:
        sys.stderr.write(f"[ERROR] django-storages NO INSTALADO: {e}\n")
    
    # Verificar si boto3 está disponible
    try:
        import boto3
        sys.stderr.write(f"[BOTO3] Instalado correctamente v{boto3.__version__}\n")
    except ImportError as e:
        sys.stderr.write(f"[ERROR] boto3 NO INSTALADO: {e}\n")
    
    sys.stderr.write("="*70 + "\n\n")

else:
    # 📂 Desarrollo local: almacenamiento en carpeta media/
    MEDIA_ROOT = BASE_DIR / 'media'
    MEDIA_URL = '/media/'

# Tests: sin manifest hashed ni S3 (evita Missing staticfiles manifest entry).
_running_tests = (
    'test' in sys.argv
    or os.environ.get('DJANGO_TEST') == '1'
)
if _running_tests:
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    }
    STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.StaticFilesStorage'

# ========================================
# 🔒 CONFIGURACIÓN DE RATE LIMITING
# ========================================
RATE_LIMIT_ENABLED = not _running_tests
RATE_LIMIT_REQUESTS = 100  # Máximo de requests por IP
RATE_LIMIT_PERIOD = 60  # Período en segundos

# WhatsApp rate limiting
# Soporte eki desde el portal B2B (botón flotante WhatsApp)
PORTAL_WHATSAPP_SOPORTE = os.environ.get('PORTAL_WHATSAPP_SOPORTE', '573103844274')

WHATSAPP_RATE_LIMIT = 5  # Máximo de mensajes por teléfono
WHATSAPP_RATE_PERIOD = 60  # Período en segundos

# Paths excluidos de rate limiting
RATE_LIMIT_EXCLUDE_PATHS = [
    '/admin/',
    '/static/',
    '/media/',
    '/health/',
    '/healthz/',
]

# Aprende OTP / código *aula* (login web)
APRENDE_ACCESO_WA_TTL = int(os.environ.get('APRENDE_ACCESO_WA_TTL', '1800') or 1800)
APRENDE_OTP_MAX_ATTEMPTS = int(os.environ.get('APRENDE_OTP_MAX_ATTEMPTS', '5') or 5)
APRENDE_OTP_LOCKOUT_SECONDS = int(os.environ.get('APRENDE_OTP_LOCKOUT_SECONDS', '900') or 900)
APRENDE_OTP_IP_MAX_ATTEMPTS = int(os.environ.get('APRENDE_OTP_IP_MAX_ATTEMPTS', '20') or 20)
APRENDE_OTP_IP_WINDOW = int(os.environ.get('APRENDE_OTP_IP_WINDOW', '600') or 600)
APRENDE_OTP_EMIT_MAX = int(os.environ.get('APRENDE_OTP_EMIT_MAX', '8') or 8)
APRENDE_OTP_EMIT_WINDOW = int(os.environ.get('APRENDE_OTP_EMIT_WINDOW', '3600') or 3600)
# Login del aula. El código sigue siendo el factor; el documento es opt-in.
AULA_LOGIN_MAX_POR_IP = int(os.environ.get('AULA_LOGIN_MAX_POR_IP', '10') or 10)
AULA_LOGIN_MAX_POR_ESTUDIANTE = int(os.environ.get('AULA_LOGIN_MAX_POR_ESTUDIANTE', '5') or 5)
AULA_LOGIN_MAX_GLOBAL = int(os.environ.get('AULA_LOGIN_MAX_GLOBAL', '200') or 200)
AULA_LOGIN_VENTANA_SEG = int(os.environ.get('AULA_LOGIN_VENTANA_SEG', '600') or 600)
AULA_LOGIN_ESTRICTO_SEG = int(os.environ.get('AULA_LOGIN_ESTRICTO_SEG', '900') or 900)
AULA_LOGIN_REQUIERE_DOCUMENTO = os.environ.get(
    'AULA_LOGIN_REQUIERE_DOCUMENTO', 'false'
).strip().lower() in ('1', 'true', 'yes', 'on')
EKI_BEHIND_CLOUDFLARE = os.environ.get('EKI_BEHIND_CLOUDFLARE', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Saltos de proxy de confianza delante del origen, sin Cloudflare.
# 0: se ignora X-Forwarded-For. N>0: el N-ésimo valor desde la derecha.
EKI_TRUSTED_PROXY_COUNT = int(os.environ.get('EKI_TRUSTED_PROXY_COUNT', '0') or 0)

# ==========================================
# 📧 CONFIGURACIÓN DE EMAIL - GMAIL
# ==========================================
"""
CONFIGURACIÓN GMAIL:

1. Ve a tu cuenta de Google: https://myaccount.google.com/
2. Seguridad > Verificación en 2 pasos (actívala si no está)
3. Seguridad > Contraseñas de aplicaciones
4. Genera una contraseña para "Correo" y "Otro (Django)"
5. Usa esa contraseña de 16 caracteres (sin espacios)

Variables de entorno necesarias:
- EMAIL_HOST_USER=tu_email@gmail.com
- EMAIL_HOST_PASSWORD=xxxx xxxx xxxx xxxx (contraseña de aplicación)
- DEFAULT_FROM_EMAIL=tu_email@gmail.com (o el nombre que quieras mostrar)
"""

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {
            'format': '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'standard',
            'stream': 'ext://sys.stdout',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', EMAIL_HOST_USER or 'noreply@eki.com')

# Configuración adicional de Gmail
EMAIL_USE_SSL = False  # Gmail usa TLS en puerto 587
EMAIL_TIMEOUT = 30  # Timeout de 30 segundos

# En desarrollo sin configurar, usar consola
if DEBUG and not EMAIL_HOST_USER:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# ==========================================
# CELERY - Procesamiento asíncrono
# ==========================================
# REDIS_URL: alias opcional (ElastiCache). Si existe y no hay CELERY_BROKER_URL, se usa.
_redis_url = (os.environ.get('REDIS_URL') or '').strip()
_celery_broker = (os.environ.get('CELERY_BROKER_URL') or '').strip() or _redis_url or 'redis://localhost:6379/0'
_celery_backend = (os.environ.get('CELERY_RESULT_BACKEND') or '').strip() or _celery_broker

CELERY_BROKER_URL = _celery_broker
CELERY_RESULT_BACKEND = _celery_backend
EKI_ROLE = (os.environ.get('EKI_ROLE') or 'all').strip().lower() or 'all'
if not _is_testing_runtime:
    _cache_src = (
        os.environ.get('REDIS_CACHE_URL') or _redis_url or _celery_broker or 'redis://127.0.0.1:6379/0'
    ).strip()
    if _cache_src.endswith('/0'):
        _cache_src = _cache_src[:-1] + '1'
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': _cache_src,
            'OPTIONS': {
                'socket_connect_timeout': 0.25,
                'socket_timeout': 0.25,
            },
        }
    }
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE  # Usa la misma zona horaria de Django
# autodiscover_tasks solo importa core.tasks; otro módulo con tareas de beat va aquí.
CELERY_IMPORTS = [
    'core.tasks_infra',
    'core.avisos.tareas',
    'core.tareas.webhooks',
    'core.tareas.campanas',
    'core.tareas.certificados',
    'core.tareas.ops',
    'core.tareas.rag',
    'core.tareas.media',
    'core.tareas.analitica',
    'core.tareas.canal',
]
CELERY_TASK_TRACK_STARTED = True
# Indexación RAG / XLSX puede superar 5 min; override por env en EB si hace falta.
CELERY_TASK_TIME_LIMIT = int(os.environ.get('CELERY_TASK_TIME_LIMIT', '3600'))
CELERY_TASK_SOFT_TIME_LIMIT = int(os.environ.get('CELERY_TASK_SOFT_TIME_LIMIT', '3300'))
# 1, no el default 4: con acks_late y tareas de 20-40 s un worker no debe reservar
# mensajes que otro worker libre podría tomar.
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# Global en False hasta P4. Campañas y el resto no son idempotentes: un reinicio
# del worker reentregaría la tarea y duplicaría envíos. acks_late vive solo
# en las tres tareas del webhook.
CELERY_TASK_ACKS_LATE = False
CELERY_TASK_REJECT_ON_WORKER_LOST = False
CELERY_BROKER_TRANSPORT_OPTIONS = {'visibility_timeout': 600}

# ElastiCache con TLS (rediss://…)
if CELERY_BROKER_URL.startswith('rediss://'):
    import ssl as _ssl

    _ssl_opts = {'ssl_cert_reqs': _ssl.CERT_REQUIRED}
    if os.environ.get('CELERY_BROKER_SSL_CERT_REQS', '').strip().lower() in ('none', 'optional'):
        _ssl_opts = {'ssl_cert_reqs': _ssl.CERT_NONE}
    CELERY_BROKER_USE_SSL = _ssl_opts
    CELERY_REDIS_BACKEND_USE_SSL = dict(_ssl_opts)

# Chroma local (dev). En prod: settings_production.CHROMA_DB_DIR / env.
CHROMA_DB_DIR = os.environ.get('CHROMA_DB_DIR') or str(BASE_DIR / 'chroma_db')

# Cola dedicada para indexación PDF/RAG (worker_rag en Procfile EB).
# Las tareas pesadas no bloquean campañas, emails ni webhooks.
CELERY_TASK_QUEUES = {
    'celery': {'exchange': 'celery', 'routing_key': 'celery'},
    'conversacion': {'exchange': 'conversacion', 'routing_key': 'conversacion'},
    'masivo': {'exchange': 'masivo', 'routing_key': 'masivo'},
    'audio': {'exchange': 'audio', 'routing_key': 'audio'},
    'rag_index': {'exchange': 'rag_index', 'routing_key': 'rag_index'},
    'media_encode': {'exchange': 'media_encode', 'routing_key': 'media_encode'},
    'course_engine': {'exchange': 'course_engine', 'routing_key': 'course_engine'},
    'llm': {'exchange': 'llm', 'routing_key': 'llm'},
    'certificados': {'exchange': 'certificados', 'routing_key': 'certificados'},
}
CELERY_TASK_ROUTES = {
    'core.tasks.procesar_sandbox_meta_async': {'queue': 'conversacion'},
    'core.tasks.procesar_statuses_meta_async': {'queue': 'conversacion'},
    'core.tasks.procesar_twilio_webhook_async': {'queue': 'conversacion'},
    'core.tasks.procesar_bot_comercial_webhook_async': {'queue': 'conversacion'},
    'core.tasks.continuar_entrega_marcada_async': {'queue': 'conversacion'},
    'core.tasks.enviar_campanas_programadas': {'queue': 'masivo'},
    'core.tasks.ejecutar_campana_async': {'queue': 'masivo'},
    'core.tasks.ejecutar_campana_meta_async': {'queue': 'masivo'},
    'core.tasks.reenganche_drip_content_diario': {'queue': 'masivo'},
    'core.avisos.tareas.aviso_modulo_disponible': {'queue': 'masivo'},
    'core.avisos.tareas.recordatorio_curso': {'queue': 'masivo'},
    'core.tasks.generar_reporte_actividad': {'queue': 'masivo'},
    'core.tasks.enviar_reporte_clientes_semanal': {'queue': 'masivo'},
    'core.tasks.resumen_diario_padre': {'queue': 'masivo'},
    'core.tasks.resumen_diario_cliente': {'queue': 'masivo'},
    'core.tasks.sincronizar_numero_wa_estado': {'queue': 'masivo'},
    'core.tasks.indexar_biblioteca_nat_por_id': {'queue': 'rag_index'},
    'core.tasks.indexar_documento_rag_por_id': {'queue': 'rag_index'},
    'core.tasks.procesar_zip_rag_comercial': {'queue': 'rag_index'},
    'core.tasks.encode_paso_modulo_media': {'queue': 'media_encode'},
}
# Fase I1. Off: certificados y curso IA siguen en la cola celery.
# Antes de prender, el worker debe leer llm,certificados (si CELERY_QUEUES está fijo en EB, agregarlas).
EKI_COLAS_POR_TIPO = os.environ.get('EKI_COLAS_POR_TIPO', 'false').strip().lower() in ('1', 'true', 'yes', 'on')
CELERY_RUTAS_POR_TIPO = {
    'core.tasks.generar_certificado_async': {'queue': 'certificados'},
    'core.tasks.generar_curso_ia_async': {'queue': 'llm'},
    'core.tasks.ejecutar_llm_turno_whatsapp_async': {'queue': 'llm'},
}
if EKI_COLAS_POR_TIPO:
    CELERY_TASK_ROUTES.update(CELERY_RUTAS_POR_TIPO)
try:
    RAG_WORKER_CONCURRENCY = int(os.environ.get('RAG_WORKER_CONCURRENCY', '1'))
except (TypeError, ValueError):
    RAG_WORKER_CONCURRENCY = 1

# En desarrollo sin Redis, deshabilitar Celery (las tareas se ejecutan síncronamente)
CELERY_TASK_ALWAYS_EAGER = os.environ.get('CELERY_TASK_ALWAYS_EAGER', 'False') == 'True'
CELERY_TASK_EAGER_PROPAGATES = True

# Webhook WhatsApp educativo en Celery (libera Gunicorn). Desactivado por defecto.
WEBHOOK_CELERY_ASYNC = os.environ.get('WEBHOOK_CELERY_ASYNC', 'False') == 'True'
# Nat / bot comercial: RAG+LLM fuera del request. Off en tests/dev; on en settings_production.
NAT_WEBHOOK_CELERY_ASYNC = os.environ.get('NAT_WEBHOOK_CELERY_ASYNC', 'False') == 'True'
# Línea Meta (menú + Coach/Profe/Ventas con LLM) fuera del request. Off hasta validar workers.
SANDBOX_CELERY_ASYNC = os.environ.get('SANDBOX_CELERY_ASYNC', 'False').lower() in ('1', 'true', 'yes', 'on')
# G4: LLM del turno (asesores sandbox) en cola llm con respuesta diferida. Off = sync.
EKI_LLM_RESPUESTA_DIFERIDA = os.environ.get('EKI_LLM_RESPUESTA_DIFERIDA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)

# USD por millón de tokens (entrada, salida). Lista OpenAI, 24 de diciembre de 2026.
LLM_PRECIOS_USD_POR_MTOK = {
    'gpt-5': (Decimal('1.25'), Decimal('10')),
    'gpt-5-mini': (Decimal('0.25'), Decimal('2')),
    'gpt-6-luna': (Decimal('0.10'), Decimal('0.50')),
    'gpt-6.1-terra': (Decimal('1.00'), Decimal('5.00')),
    'gpt-6.2-sol': (Decimal('2.00'), Decimal('10.00')),
}
LLM_PRESUPUESTO_DIARIO_USD = Decimal(os.environ.get('LLM_PRESUPUESTO_DIARIO_USD', '10'))
LLM_PRESUPUESTO_DIARIO_ORG_USD = Decimal(os.environ.get('LLM_PRESUPUESTO_DIARIO_ORG_USD', '10'))
LLM_UMBRAL_ECONOMICO = 0.7
LLM_UMBRAL_ALERTA = 0.8
LINEA_MAX_MSG_MIN = int(os.environ.get('LINEA_MAX_MSG_MIN', '12'))
LINEA_MAX_NUEVOS_DIA = int(os.environ.get('LINEA_MAX_NUEVOS_DIA', '300'))
LINEA_META_SOLO_REGISTRADOS = os.environ.get('LINEA_META_SOLO_REGISTRADOS', 'false').strip().lower() not in (
    '0', 'false', 'no', 'off',
)
HABEAS_TEXTO_VERSION = '2026-10-04'
META_CAMPANAS_V2_ENABLED = os.environ.get('META_CAMPANAS_V2_ENABLED', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Tope de destinatarios por campaña en v2 (orden estable por id). Verificado 2026-12-01.
META_CAMPANAS_V2_MAX_DESTINOS = int(os.environ.get('META_CAMPANAS_V2_MAX_DESTINOS', '50') or '50')
# Códigos de Cloud API según el plan, 2026-10-04. La página de errores no se reabrió ese día.
META_CODIGOS_REINTENTABLES = ['130429', '131056', '4', '80008', '613']
META_CODIGOS_ERROR = ['131026', '131048', '131049', '131052', '131053']
META_CODIGO_VENTANA = '131047'
META_CODIGO_TOKEN = '190'
# Días mínimos entre dos envíos de la misma plantilla a la misma persona. 2026-10-11.
EKI_CAMPANA_META_DIAS_REPETICION = int(os.environ.get('EKI_CAMPANA_META_DIAS_REPETICION', '14') or '14')
# La prueba de campaña solo sale a estos números. Separados por coma. 2026-10-11.
EKI_CAMPANA_META_PRUEBA_NUMEROS = [
    parte.strip()
    for parte in os.environ.get('EKI_CAMPANA_META_PRUEBA_NUMEROS', '573026480629').split(',')
    if parte.strip()
]
# Teléfonos que la analítica del portal nunca cuenta (hooks / pruebas internas).
# Se suman a EKI_CAMPANA_META_PRUEBA_NUMEROS. Separados por coma.
EKI_ANALITICA_EXCLUIR_TELEFONOS = [
    parte.strip()
    for parte in os.environ.get('EKI_ANALITICA_EXCLUIR_TELEFONOS', '').split(',')
    if parte.strip()
]
# Campo del POST de messages. Límite 512 en la doc de Cloud API; no reabierta el 2026-10-04.
META_OPAQUE_MAX = 512
# Cuerpo de un mensaje interactivo con botones: máximo 1024 caracteres. Verificado el 2026-10-27 en la página
# "Interactive reply buttons messages" de Cloud API (actualizada el 2026-05-21).
WA_META_INTERACTIVO_CUERPO_MAX = int(os.environ.get('WA_META_INTERACTIVO_CUERPO_MAX', '1024'))
WHATSAPP_GRAPH_BASE_URL = os.environ.get('WHATSAPP_GRAPH_BASE_URL', 'https://graph.facebook.com').rstrip('/')
# Throughput de Cloud API por número registrado, verificado el 2026-10-25 (página Throughput, actualizada
# el 2026-06-17): 80 mps por defecto, 1000 con la mejora automática, 20 fijos si el número convive con la
# app de WhatsApp Business. Cuenta entrantes y salientes. Pasarse da 130429. 20 es el arranque conservador.
WA_META_MPS = int(os.environ.get('WA_META_MPS', '20'))
WA_META_BURST = int(os.environ.get('WA_META_BURST', '20'))
# Con el flag apagado todas las líneas comparten un bucket y WA_META_MPS, como antes.
WA_META_BUCKET_POR_LINEA = os.environ.get('WA_META_BUCKET_POR_LINEA', 'false').strip().lower() in (
    '1', 'true', 'yes', 'on',
)
# Tope por línea: "phone_id:mps,phone_id:mps". La línea que no está usa WA_META_MPS.
WA_META_MPS_POR_LINEA = {
    phone.strip(): int(mps)
    for phone, _, mps in (
        par.partition(':') for par in os.environ.get('WA_META_MPS_POR_LINEA', '').split(',')
    )
    if phone.strip() and mps.strip().isdigit() and int(mps) > 0
}
WA_DESTINO_GAP_SEG = int(os.environ.get('WA_DESTINO_GAP_SEG', '6'))
# ENVIANDO sin status ni respuesta: pasa a INCIERTO. Plan bloque 2, default 10.
WA_ENVIANDO_DUDOSO_MIN = int(os.environ.get('WA_ENVIANDO_DUDOSO_MIN', '10') or '10')
META_LIMITE_CONTACTOS_24H = int(os.environ.get('META_LIMITE_CONTACTOS_24H', '1000'))
CAMPANA_PAUSA_TASA_FALLO = float(os.environ.get('CAMPANA_PAUSA_TASA_FALLO', '0.15'))
EKI_INFRA_HEALTH_TOKEN = os.environ.get('EKI_INFRA_HEALTH_TOKEN', '')
SENTRY_DSN = os.environ.get('SENTRY_DSN', '')
try:
    from core.analitica.sentry_eki import iniciar_sentry

    iniciar_sentry()
except Exception:
    import logging
    logging.getLogger(__name__).exception('sentry_iniciar')
# Publicar módulo: HEAD a URLs de media + exigir media_wa_apto en videos.
PUBLICAR_MODULO_HEAD_QA = os.environ.get('PUBLICAR_MODULO_HEAD_QA', 'False') == 'True'
PUBLICAR_MODULO_REQUIRE_MEDIA_QA = os.environ.get('PUBLICAR_MODULO_REQUIRE_MEDIA_QA', 'False') == 'True'

# Formulario GEI — envío automático del balance por WhatsApp al completar un módulo del curso
GEI_MODULO_NUMERO_WHATSAPP_RESULTADO = int(os.environ.get('GEI_MODULO_NUMERO_WHATSAPP_RESULTADO', '5') or '5')
GEI_RESULTADO_WHATSAPP_ENABLED = os.environ.get('GEI_RESULTADO_WHATSAPP_ENABLED', 'true').lower() in (
    '1', 'true', 'yes', 'on',
)
