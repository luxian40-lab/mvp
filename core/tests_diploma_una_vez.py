"""El diploma de una línea con nota sale una vez, y solo después del número.

Celery no tiene el phone del turno: la línea sale del estado de esa persona
en ese curso. Sin línea conocida no se inventa la principal (los envíos de
prueba y el reenvío manual siguen).
"""
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from core.certificados.models_certificados import Certificado
from core.conversacion.estado_linea import EstadoLinea
from core.lineas.perfil import PERFIL_COMPLETA, PERFIL_SOLO_CURSOS
from core.models import Cliente, Curso, Estudiante, NotaCierreCurso


PHONE = '495439026995771'


class DiplomaUnaVezTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(
            nombre='Org Diploma',
            contacto_principal='A',
            email='dip@test.com',
            telefono='573001110001',
            activo=True,
        )
        self.curso = Curso.objects.create(
            nombre='Gestión de tiempo', cliente=self.cliente, activo=True,
        )
        self.est = Estudiante.objects.create(
            cedula='dip1', nombre='Julian', telefono='573026480629',
            cliente=self.cliente, activo=True, estado_chat='ACTIVO',
        )
        EstadoLinea.objects.create(
            estudiante=self.est,
            phone_id=PHONE,
            estado_chat='ACTIVO',
            estado_onboarding='esperando_nota_cierre',
            contexto_temporal={'curso_activo_id': self.curso.id},
        )

    def _cert(self):
        hoy = timezone.now().date()
        return Certificado.objects.create(
            estudiante=self.est,
            curso=self.curso,
            calificacion_final=90,
            fecha_inicio=hoy,
            fecha_completado=hoy,
            emitido=True,
            archivo_imagen='certificados/generados/una.png',
        )

    @patch('core.canal.sandbox_canal.phone_id_salida_explicito', return_value='')
    @patch('core.lineas.variante.perfil_de', return_value=PERFIL_COMPLETA)
    @patch(
        'core.certificados.certificado_service._media_url_certificado',
        return_value='https://eki-produccion.s3.amazonaws.com/cert.png',
    )
    @patch(
        'core.views.diploma_meta.enviar_diploma_plantilla_meta',
        return_value={'success': True, 'mensaje_id': 'wamid.T'},
    )
    def test_sin_nota_no_sale_la_plantilla(self, plantilla, _url, _perfil, _phone):
        from core.certificados.certificado_service import enviar_certificado_whatsapp

        self.assertFalse(enviar_certificado_whatsapp(self._cert()))
        plantilla.assert_not_called()

    @patch('core.canal.sandbox_canal.phone_id_salida_explicito', return_value='')
    @patch('core.lineas.variante.perfil_de', return_value=PERFIL_COMPLETA)
    @patch(
        'core.certificados.certificado_service._media_url_certificado',
        return_value='https://eki-produccion.s3.amazonaws.com/cert.png',
    )
    @patch(
        'core.views.diploma_meta.enviar_diploma_plantilla_meta',
        return_value={'success': True, 'mensaje_id': 'wamid.T'},
    )
    def test_con_nota_sale_una_vez(self, plantilla, _url, _perfil, _phone):
        from core.certificados.certificado_service import enviar_certificado_whatsapp

        NotaCierreCurso.objects.create(estudiante=self.est, curso=self.curso, nota=9)
        cert = self._cert()
        self.assertTrue(enviar_certificado_whatsapp(cert))
        self.assertFalse(enviar_certificado_whatsapp(cert))
        plantilla.assert_called_once()

    @patch('core.canal.sandbox_canal.phone_id_salida_explicito', return_value='')
    @patch('core.lineas.variante.perfil_de', return_value=PERFIL_SOLO_CURSOS)
    @patch(
        'core.certificados.certificado_service._media_url_certificado',
        return_value='https://eki-produccion.s3.amazonaws.com/cert.png',
    )
    @patch(
        'core.views.diploma_meta.enviar_diploma_plantilla_meta',
        return_value={'success': True, 'mensaje_id': 'wamid.T'},
    )
    def test_linea_sin_nota_sigue_enviando(self, plantilla, _url, _perfil, _phone):
        from core.certificados.certificado_service import enviar_certificado_whatsapp

        self.assertTrue(enviar_certificado_whatsapp(self._cert()))
        plantilla.assert_called_once()
