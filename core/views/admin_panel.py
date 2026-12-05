from django.shortcuts import redirect, render
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse, JsonResponse
from django.conf import settings
from datetime import datetime, timedelta
import json
import logging
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from django.utils import timezone

logger = logging.getLogger(__name__)

from ..models import Campana, Estudiante, WhatsappLog, EnvioLog, Cliente, Curso, ProgresoEstudiante, ModuloCompletado
from core.analitica.models_extras import ArchivoModulo, GrupoEstudiantes

from .admin_panel_analitica_helpers import (
    _NPS_VACIO,
    _adjuntar_learning_extra,
    _charts_y_nps_pulso,
    _cursos_selector_analitica,
)

from .admin_panel_bot_comercial import bot_comercial_admin_view
from .admin_panel_redirects import dashboard_view, importar_estudiantes, instrucciones_view
from .admin_panel_importar_prospectos import importar_prospectos
from .admin_panel_descargar_reportes import descargar_reportes
from .admin_panel_probar_twilio import probar_twilio_view
from .admin_panel_calendario import calendario_campanas_view
from .admin_panel_conversaciones import conversaciones_view
from .admin_panel_chat_prueba import chat_prueba_api, chat_prueba_view
from .admin_panel_test_email import test_email_gmail_view
from .admin_panel_curso_ia import (
    api_estado_curso_ia,
    generando_curso_ia,
    subir_documento_curso,
    vista_previa_curso_ia,
)
from .admin_panel_dashboard import dashboard_unificado, dashboard_unificado_resumen_data


@staff_member_required


@staff_member_required


# ---------- Vista de instrucciones ----------
@staff_member_required


# ---------- Vista de importación de prospectos B2B ----------
@staff_member_required


# ---------- Vista de importación de estudiantes ----------
@staff_member_required



# ---------- Vista de descarga de reportes ----------
@staff_member_required


@staff_member_required


@staff_member_required


@staff_member_required


@staff_member_required


@staff_member_required


@staff_member_required


# ========================================
# VISTAS PARA GENERACIÓN DE CURSOS CON IA
# ========================================





@staff_member_required


@staff_member_required


@staff_member_required


@staff_member_required
