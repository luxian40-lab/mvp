"""Checklist observable antes de publicar desde el constructor (bloque 5 Fase 3)."""
from __future__ import annotations

from django.db.models import Prefetch

from core.cursos.constructor.servicio import preview_ensamblado, resumen_certificado
from core.models import Modulo, PasoModulo, SeccionModulo


def _curso_exige_certificado(curso) -> bool:
    if curso is None:
        return False
    if getattr(curso, 'es_modo_clases', None) and curso.es_modo_clases():
        return False
    return curso.modulos.filter(examen_obligatorio=True).exists() or bool(
        getattr(curso, 'habilitar_pregunta_abierta_final', False),
    )


def checklist_preparacion(curso) -> dict:
    """Estado de preparación del curso para publicar versión o salir a producción."""
    items: list[dict] = []
    bloqueantes: list[str] = []

    modulos = list(
        Modulo.objects.filter(curso=curso)
        .order_by('numero', 'id')
        .prefetch_related(
            Prefetch(
                'secciones',
                queryset=SeccionModulo.objects.order_by('orden', 'id').prefetch_related(
                    Prefetch(
                        'pasos',
                        queryset=PasoModulo.objects.order_by('orden', 'id'),
                    ),
                ),
            ),
        )
    )

    tiene_modulos = len(modulos) > 0
    items.append({
        'id': 'tiene_modulos',
        'ok': tiene_modulos,
        'detalle': 'Hay al menos un módulo.' if tiene_modulos else 'El curso no tiene módulos.',
    })
    if not tiene_modulos:
        bloqueantes.append('tiene_modulos')

    modulos_sin_bloque: list[str] = []
    mensajes_activos = False
    modulos_sin_activo: list[str] = []
    evals_rotas: list[str] = []
    media_invalida: list[str] = []
    fechas_modulos: list[tuple[int, object]] = []

    for mod in modulos:
        secciones = list(mod.secciones.all())
        if not secciones:
            modulos_sin_bloque.append(f'M{mod.numero}')
        activos_en_mod = 0
        for sec in secciones:
            for paso in sec.pasos.all():
                if paso.activo:
                    mensajes_activos = True
                    activos_en_mod += 1
                url = (paso.media_url or '').strip()
                if url and not (
                    url.lower().startswith('https://') or url.lower().startswith('http://')
                ):
                    media_invalida.append(f'paso #{paso.pk}')
                if paso.tipo == PasoModulo.TIPO_EVAL_OPC:
                    letra = (paso.respuesta_correcta or '').strip().upper()[:1]
                    opciones = {
                        'A': (paso.eval_opcion_a or '').strip(),
                        'B': (paso.eval_opcion_b or '').strip(),
                        'C': (paso.eval_opcion_c or '').strip(),
                        'D': (paso.eval_opcion_d or '').strip(),
                    }
                    if letra not in opciones or not opciones.get(letra):
                        evals_rotas.append(f'eval paso #{paso.pk}')
        if secciones and activos_en_mod == 0:
            modulos_sin_activo.append(f'M{mod.numero}')
        if mod.habilitado_desde is not None:
            fechas_modulos.append((mod.numero, mod.habilitado_desde))

    bloques_ok = not modulos_sin_bloque
    detalle_bloques = (
        'Cada módulo tiene al menos un bloque.'
        if bloques_ok
        else f'Sin bloques: {", ".join(modulos_sin_bloque)}.'
    )
    items.append({'id': 'bloques_por_modulo', 'ok': bloques_ok, 'detalle': detalle_bloques})
    if not bloques_ok:
        bloqueantes.append('bloques_por_modulo')

    items.append({
        'id': 'mensajes_activos',
        'ok': mensajes_activos,
        'detalle': (
            'Hay mensajes activos en el curso.'
            if mensajes_activos
            else (
                'Ningún mensaje activo'
                + (f' (módulos: {", ".join(modulos_sin_activo)}).' if modulos_sin_activo else '.')
            )
        ),
    })

    evals_ok = not evals_rotas
    items.append({
        'id': 'evals_opciones',
        'ok': evals_ok,
        'detalle': (
            'Evaluaciones A–D con opción correcta válida.'
            if evals_ok
            else f'Revisar: {", ".join(evals_rotas[:5])}.'
        ),
    })
    if not evals_ok:
        bloqueantes.append('evals_opciones')

    media_ok = not media_invalida
    items.append({
        'id': 'media_url',
        'ok': media_ok,
        'detalle': (
            'URLs de media con http(s) o sin media.'
            if media_ok
            else f'URL inválida en {", ".join(media_invalida[:5])}.'
        ),
    })
    if not media_ok:
        bloqueantes.append('media_url')

    cert = resumen_certificado(curso)
    exige_cert = _curso_exige_certificado(curso)
    cert_ok = cert['listo'] or not exige_cert
    items.append({
        'id': 'certificado_plantilla',
        'ok': cert_ok,
        'detalle': (
            f'{cert["plantillas"]} plantilla(s) de certificado en el curso.'
            if cert['listo']
            else (
                'Falta plantilla de certificado (el curso la exige).'
                if exige_cert
                else 'Sin plantilla de certificado (aviso; no obligatorio).'
            )
        ),
    })
    if exige_cert and not cert['listo']:
        bloqueantes.append('certificado_plantilla')

    drip = int(getattr(curso, 'dias_espera_entre_modulos', 0) or 0)
    calendario_msg = ''
    calendario_ok = True
    if len(fechas_modulos) >= 2:
        ordenadas = sorted(fechas_modulos, key=lambda t: t[0])
        for i in range(len(ordenadas) - 1):
            n_a, f_a = ordenadas[i]
            n_b, f_b = ordenadas[i + 1]
            if f_b < f_a:
                calendario_ok = False
                calendario_msg = (
                    f'Fechas desordenadas: M{n_b} antes que M{n_a}.'
                )
                break
        if calendario_ok:
            calendario_msg = (
                f'Calendario global en {len(fechas_modulos)} módulo(s); fechas coherentes.'
            )
    elif drip > 0:
        calendario_msg = f'Drip entre módulos: {drip} día(s).'
    elif fechas_modulos:
        calendario_msg = 'Calendario en un solo módulo (sin conflicto).'
    else:
        calendario_msg = 'Sin drip ni fechas globales (avance libre).'
    if drip > 0 and fechas_modulos:
        calendario_msg += ' Mezcla drip y calendario: revisar que sea intencional.'
    items.append({
        'id': 'drip_calendario',
        'ok': calendario_ok,
        'detalle': calendario_msg,
    })
    if not calendario_ok:
        bloqueantes.append('drip_calendario')

    try:
        preview_ensamblado(curso)
        ensamblado_ok = True
        ensamblado_det = 'El ensamblador lee el curso sin error.'
    except Exception as exc:  # noqa: BLE001 — diagnóstico admin
        ensamblado_ok = False
        ensamblado_det = f'Error al ensamblar: {exc}'
        bloqueantes.append('ensamblado')
    items.append({
        'id': 'ensamblado',
        'ok': ensamblado_ok,
        'detalle': ensamblado_det,
    })

    ok = not bloqueantes
    return {'ok': ok, 'items': items, 'bloqueantes': bloqueantes}