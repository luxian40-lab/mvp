"""Resolución de URL de verificación en generar_y_subir_certificado."""

from io import BytesIO
from unittest.mock import patch

import pytest
from django.test import override_settings
from django.utils import timezone

from core.certificados.models_certificados import Certificado
from core.certificados.utils_certificados import generar_y_subir_certificado
from core.models import Cliente, Curso, Estudiante

LOG_MOTIVO = (
    'No se pudo resolver la URL de verificación del certificado; '
    'se usa la URL de respaldo genérica.'
)
BASE_URL = 'https://certificados-test.eki.technology'


@pytest.mark.django_db
@override_settings(CERTIFICADO_VERIFICACION_BASE_URL=BASE_URL)
def test_generar_y_subir_usa_fallback_y_registra_excepcion_si_url_falla(caplog):
    cliente = Cliente.objects.create(
        nombre='Org Fallback',
        nit='900000000-9',
        contacto_principal='A',
        email='fallback@b.co',
        telefono='573009990099',
        activo=True,
    )
    curso = Curso.objects.create(
        nombre='Curso Fallback',
        descripcion='Desc',
        cliente=cliente,
        activo=True,
    )
    estudiante = Estudiante.objects.create(
        cedula='999999999',
        nombre='Est Fallback',
        telefono='573009990098',
        cliente=cliente,
        estado_chat='ACTIVO',
        acepto_terminos=True,
        activo=True,
    )
    Certificado.objects.create(
        estudiante=estudiante,
        curso=curso,
        calificacion_final=90,
        fecha_inicio='2026-01-01',
        fecha_completado='2026-02-01',
        emitido=True,
        fecha_emision=timezone.now(),
        codigo_verificacion='eki-TEST-FALL-BACK01',
    )

    url_capturada = {}

    def _marcadores(**kwargs):
        url_capturada['url_verificacion'] = kwargs['url_verificacion']
        return BytesIO(b'png')

    with patch(
        'core.certificados.utils_certificados.generar_certificado_marcadores',
        side_effect=_marcadores,
    ), patch(
        'core.certificados.utils_certificados.subir_certificado_s3',
        return_value='https://example.test/cert.png',
    ), patch.object(
        Certificado,
        'obtener_url_verificacion',
        side_effect=RuntimeError('fallo simulado de URL'),
    ):
        with caplog.at_level('ERROR', logger='core.certificados.utils_certificados'):
            generar_y_subir_certificado(estudiante, curso, plantilla_url='https://x.test/t.png')

    assert url_capturada['url_verificacion'] == f'{BASE_URL}/verificar/'
    assert LOG_MOTIVO in caplog.text
    assert 'eki-TEST-FALL-BACK01' not in caplog.text
    assert '999999999' not in caplog.text