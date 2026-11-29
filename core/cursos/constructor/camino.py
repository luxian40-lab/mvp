"""Constructor oficial vs Module Builder legado (contención, bloque 5)."""
from __future__ import annotations

from django.urls import reverse

from core.cursos.constructor.servicio import constructor_activo
from core.curso.module_builder import module_builder_habilitado_para_curso


def contexto_camino_autoria(curso, request=None) -> dict:
    """Flags para admin y constructor cuando conviven dos caminos."""
    ctor_on = constructor_activo()
    builder_on = module_builder_habilitado_para_curso(curso, request)
    ctor_url = None
    if ctor_on and curso and curso.pk:
        ctor_url = reverse('admin:core_curso_constructor', args=[curso.pk])
    return {
        'constructor_oficial_activo': ctor_on,
        'builder_legado_activo': builder_on,
        'camino_duplicado': bool(ctor_on and builder_on),
        'constructor_url': ctor_url,
    }