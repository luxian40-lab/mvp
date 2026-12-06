"""Nombre de archivo y HttpResponse del export Excel de métricas admin."""
import io
import re

from django.http import HttpResponse

from core.analitica.models_extras import GrupoEstudiantes
from core.models import Cliente


def respuesta_workbook_metricas_excel(wb, *, cliente_id, grupo_id, ahora):
    cliente_nombre = "todos"
    if cliente_id:
        c = Cliente.objects.filter(id=cliente_id).first()
        if c:
            cliente_nombre = re.sub(r'[^a-zA-Z0-9_-]+', '_', c.nombre.strip())[:40] or "cliente"
    grupo_tag = "todos_grupos"
    if grupo_id:
        g = GrupoEstudiantes.objects.filter(id=grupo_id).first()
        if g:
            grupo_tag = re.sub(r'[^a-zA-Z0-9_-]+', '_', g.nombre.strip())[:40] or f"grupo_{grupo_id}"
        else:
            grupo_tag = f"grupo_{grupo_id}"
    fecha_str = ahora.strftime("%Y%m%d_%H%M")
    filename = f"eki_metricas_{cliente_nombre}_{grupo_tag}_{fecha_str}.xlsx"
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response