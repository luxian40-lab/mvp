"""Conocimiento del curso en el portal (extracto R6)."""
from __future__ import annotations

from django.shortcuts import redirect, render

from core.models import Curso

from .capabilities import modulos_portal
from .rag_curso_service import crear_documento_curso, listar_documentos_curso_org
from .vistas_base import _modulo_facilitador_ia, _portal_org, portal_login_required


@portal_login_required
def portal_conocimiento(request):
    """RAG y preguntas ejemplo IA del curso (facilitadora — no Nat)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    if not _modulo_facilitador_ia(org):
        return redirect('/portal/dashboard/')

    mods = modulos_portal(org)
    cursos = Curso.objects.filter(cliente=org, activo=True).order_by('nombre')
    es_admin = request.portal_usuario.rol == 'admin'
    error = None
    ok = False

    curso_sel = None
    curso_raw = request.POST.get('curso_preguntas') or request.GET.get('curso') or ''
    if str(curso_raw).isdigit():
        curso_sel = cursos.filter(pk=int(curso_raw)).first()
    if not curso_sel and cursos.exists():
        curso_sel = cursos.first()

    if request.method == 'POST':
        accion = request.POST.get('accion') or ''
        if accion == 'rag' and mods['cursos']:
            curso_id = request.POST.get('curso') or ''
            curso = None
            if str(curso_id).isdigit():
                curso = cursos.filter(pk=int(curso_id)).first()
            nombre = (request.POST.get('nombre') or '').strip()
            archivo = request.FILES.get('archivo')
            if curso and nombre and archivo:
                try:
                    crear_documento_curso(
                        curso,
                        nombre=nombre,
                        tipo=request.POST.get('tipo') or 'contenido',
                        archivo=archivo,
                        descripcion=(request.POST.get('descripcion') or '').strip(),
                        subido_por=request.portal_usuario.user,
                    )
                    ok = True
                except ValueError as exc:
                    error = str(exc)
            else:
                error = 'Seleccione curso, nombre y archivo.'
        elif accion == 'preguntas_ia' and mods['cursos']:
            if not es_admin:
                error = 'Solo administradores del portal pueden editar las preguntas ejemplo.'
            else:
                curso_id = request.POST.get('curso_preguntas') or ''
                curso = None
                if str(curso_id).isdigit():
                    curso = cursos.filter(pk=int(curso_id)).first()
                if curso:
                    curso.preguntas_ejemplo_ia = (request.POST.get('preguntas_ejemplo_ia') or '').strip()
                    curso.save(update_fields=['preguntas_ejemplo_ia'])
                    curso_sel = curso
                    ok = True
                else:
                    error = 'Seleccione un curso válido.'

    documentos = listar_documentos_curso_org(org) if mods['cursos'] else []

    return render(request, 'portal/conocimiento.html', {
        'org': org,
        'mods': mods,
        'cursos': cursos,
        'curso_sel': curso_sel,
        'es_admin': es_admin,
        'documentos': documentos,
        'tipos_documento': [
            ('contenido', 'Contenido del curso'),
            ('manual', 'Manual'),
            ('faq', 'Preguntas frecuentes'),
            ('guia', 'Guía práctica'),
            ('normativa', 'Normativa'),
        ],
        'error': error,
        'ok': ok,
    })
