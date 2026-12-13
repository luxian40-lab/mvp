"""Fallback por longitud cuando dividir_contenido_seguro falla en Twilio."""

from unittest.mock import patch

import pytest

from core.views.twilio_transporte import _LOG_DIVIDIR_SEGURO_FALLO, _segmentar_texto_twilio

TEXTO_ALUMNO_MARCADOR = 'eki-contenido-alumno-no-debe-aparecer-en-log-segmentar'


def test_segmentar_usa_corte_longitud_y_log_motivo_si_dividir_falla(caplog):
    limite = 12
    texto = (TEXTO_ALUMNO_MARCADOR * 2)[: 2 * len(TEXTO_ALUMNO_MARCADOR)]
    esperado = [texto[i : i + limite] for i in range(0, len(texto), limite)]

    with patch(
        'core.conversacion.response_templates.dividir_contenido_seguro',
        side_effect=RuntimeError('fallo simulado de partir seguro'),
    ):
        with caplog.at_level('ERROR', logger='core.views.twilio_transporte'):
            chunks = _segmentar_texto_twilio(texto, max_chars=limite)

    assert chunks == esperado
    assert _LOG_DIVIDIR_SEGURO_FALLO in caplog.text
    assert TEXTO_ALUMNO_MARCADOR not in caplog.text