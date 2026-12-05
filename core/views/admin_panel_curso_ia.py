"""Flujo crear curso con IA."""
import json
import logging

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.shortcuts import redirect, render

logger = logging.getLogger(__name__)

def _contexto_crear_curso_ia(request):
    from ..models import Cliente
    from ..utils_ia import MODELO_IA_DEFAULT, modelos_ia_habilitados

    historial = request.session.get('chat_curso_ia') or []
    modelos = modelos_ia_habilitados()
    return {
        'clientes': Cliente.objects.filter(activo=True).order_by('nombre'),
        'modelos_ia': modelos,
        'modelos_ia_disponibles': bool(modelos),
        'historial_chat': historial,
        'modelo_actual': request.session.get('modelo_usado', MODELO_IA_DEFAULT),
    }

def _guardar_sesion_curso_ia(request, estructura, cliente_id, fuente_nombre, modelo_ia, texto_fuente=''):
    request.session['estructura_curso'] = estructura
    request.session['cliente_id'] = str(cliente_id)
    request.session['archivo_nombre'] = fuente_nombre or 'prompt-ia'
    request.session['modelo_usado'] = modelo_ia
    request.session['texto_fuente_curso'] = (texto_fuente or '')[:12000]
    request.session.modified = True
