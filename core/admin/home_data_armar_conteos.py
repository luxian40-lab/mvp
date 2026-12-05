"""Conteos operacionales del inicio (bloque de _armar)."""
from __future__ import annotations


def conteos_operacionales_inicio(
    *,
    puede_cert: bool,
    puede_plantilla: bool,
    puede_modulo: bool,
) -> tuple[int, int, int]:
    """certs_pendientes, plantillas_pending, modulos_borrador."""
    certs = 0
    if puede_cert:
        from core.certificados.models_certificados import Certificado

        certs = Certificado.objects.filter(
            emitido=True,
            enviado_whatsapp=False,
        ).count()

    plantillas = 0
    if puede_plantilla:
        from core.campanas.models_campana_meta import PlantillaMeta

        plantillas = PlantillaMeta.objects.filter(estado='PENDING').count()

    borradores = 0
    if puede_modulo:
        from core.models import Curso, Modulo

        borradores = (
            Modulo.objects.filter(publicado_wa=False, curso__activo=True)
            .exclude(curso__modo_aula=Curso.MODO_AULA_CLASES)
            .count()
        )

    return certs, plantillas, borradores