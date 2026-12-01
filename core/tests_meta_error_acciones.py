"""Corte M1: cada código nuevo de META_ERROR_ACCIONES tiene acción no vacía."""
from django.conf import settings
from django.test import SimpleTestCase, override_settings


# Códigos que M1 agrega o garantiza (plan Corte M, familia → remedio).
CODIGOS_M1 = (
    '131042',
    '131050',
    '130403',
    '132000',
    '132001',
    '132012',
    '132015',
    '132016',
)


class MetaErrorAccionesM1Tests(SimpleTestCase):
    def test_cada_codigo_m1_tiene_accion_no_vacia(self):
        acciones = settings.META_ERROR_ACCIONES
        for codigo in CODIGOS_M1:
            accion = acciones.get(codigo)
            self.assertTrue(
                accion,
                msg=f'Código {codigo} debe tener acción en META_ERROR_ACCIONES',
            )
            self.assertIsInstance(accion, str)
            self.assertNotEqual(accion.strip(), '')

    def test_acciones_m1_respetan_familia_del_plan(self):
        acciones = settings.META_ERROR_ACCIONES
        self.assertEqual(acciones['131042'], 'pausar_cuenta')
        self.assertEqual(acciones['131050'], 'no_reintentar')
        self.assertEqual(acciones['130403'], 'no_reintentar')
        for codigo in ('132000', '132001', '132012', '132015', '132016'):
            self.assertEqual(acciones[codigo], 'plantilla_fallida')

    def test_codigos_previos_no_se_borraron(self):
        acciones = settings.META_ERROR_ACCIONES
        self.assertEqual(acciones['131047'], 'ventana_cerrada')
        self.assertEqual(acciones['131049'], 'no_reintentar')
        self.assertEqual(acciones['190'], 'token_invalido')

    @override_settings(META_ERROR_ACCIONES={'131042': 'pausar_cuenta'})
    def test_recordatorio_usa_solo_no_reintentar(self):
        from core.avisos.recordatorio_curso import _codigos_no_reintentar

        self.assertEqual(_codigos_no_reintentar(), set())

    @override_settings(META_ERROR_ACCIONES={
        '131049': 'no_reintentar',
        '131050': 'no_reintentar',
        '131042': 'pausar_cuenta',
    })
    def test_recordatorio_incluye_optout_m1(self):
        from core.avisos.recordatorio_curso import _codigos_no_reintentar

        self.assertEqual(_codigos_no_reintentar(), {'131049', '131050'})
