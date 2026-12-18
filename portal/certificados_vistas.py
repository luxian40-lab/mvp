"""Vistas portal de certificados emitidos (/portal/certificados/)."""
from __future__ import annotations

from django.shortcuts import redirect, render

from core.certificados.models_certificados import Certificado
from core.models import Curso

from .capabilities import requiere_modulo
from .vistas_base import _portal_org, portal_login_required


@portal_login_required
@requiere_modulo('cursos')
def portal_certificados(request):
    """Listado de certificados emitidos por la organización (+ export CSV)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    curso_id_raw = request.GET.get('curso') or ''
    curso_id = int(curso_id_raw) if str(curso_id_raw).isdigit() else None
    cursos = Curso.objects.filter(cliente=org, activo=True).order_by('orden', 'nombre')
    if curso_id and not cursos.filter(pk=curso_id).exists():
        curso_id = None

    qs = (
        Certificado.objects.filter(estudiante__cliente=org)
        .select_related('estudiante', 'curso')
        .order_by('-fecha_emision', '-id')
    )
    if curso_id:
        qs = qs.filter(curso_id=curso_id)

    if (request.GET.get('export') or '').lower() == 'csv':
        import csv
        from django.http import HttpResponse

        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="certificados_portal.csv"'
        response.write('\ufeff')  # BOM Excel
        writer = csv.writer(response)
        writer.writerow([
            'estudiante', 'cedula', 'curso', 'codigo', 'emitido', 'anulado',
            'fecha_emision', 'calificacion', 'mencion', 'organizacion',
            'hash_sha256', 'url_verificacion', 'url_descarga',
        ])
        for cert in qs.filter(emitido=True)[:5000]:
            writer.writerow([
                cert.estudiante.nombre,
                cert.estudiante.cedula or '',
                cert.curso.nombre if cert.curso else '',
                cert.codigo_verificacion,
                'si' if cert.emitido else 'no',
                'si' if getattr(cert, 'anulado', False) else 'no',
                cert.fecha_emision.strftime('%Y-%m-%d %H:%M') if cert.fecha_emision else '',
                float(cert.calificacion_final) if cert.calificacion_final is not None else '',
                cert.obtener_mencion() or '',
                (cert.organizacion_emisora or org.nombre or ''),
                getattr(cert, 'hash_sha256', '') or '',
                cert.obtener_url_verificacion(),
                request.build_absolute_uri(
                    f'/descargar-certificado/{cert.codigo_verificacion}/'
                ),
            ])
        return response

    total_emitidos = qs.filter(emitido=True).count()
    return render(request, 'portal/certificados.html', {
        'org': org,
        'cursos': cursos,
        'certificados': qs[:500],
        'total_emitidos': total_emitidos,
        'filtro_curso': curso_id,
    })