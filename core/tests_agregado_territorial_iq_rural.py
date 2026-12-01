"""Tests Bloque 8 — agregado territorial k-anonimato (IQ Rural calibración)."""

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone

from core.analitica.agregado_territorial import (
    agregar_hechos_territorio,
    consultar_agregado_territorial,
)
from core.analitica.models_iq_rural_audit import ConsultaAgregadoTerritorial
from core.models import SenalTerritorial


def _crear_senales(territory_id: str, n: int, *, org_id: int | None = None, tipo: str = 'agro.plaga.roya'):
    ahora = timezone.now()
    SenalTerritorial.objects.bulk_create(
        [
            SenalTerritorial(
                tipo=tipo,
                territory_id=territory_id,
                org_id=org_id,
                occurred_at=ahora,
                metadata={'tel': '57300', 'nombre': 'No debe salir'},
            )
            for _ in range(n)
        ]
    )


@override_settings(EKI_IQ_RURAL_K=10, DATA_LAKE_ENABLED=False)
class AgregadoTerritorialKAnonTests(TestCase):
    def test_municipio_insuficiente_sin_depto_valido(self):
        _crear_senales('99001', 4)
        out = agregar_hechos_territorio('99001', ventana_horas=72)
        self.assertEqual(out['estado'], 'cobertura_insuficiente')

    def test_roll_up_departamento(self):
        _crear_senales('05001', 3)
        _crear_senales('05002', 8)
        out = agregar_hechos_territorio('05001', ventana_horas=72)
        self.assertEqual(out['estado'], 'ok')
        self.assertEqual(out['nivel'], 'departamento')
        self.assertEqual(out['territory_id_agregado'], '05')
        self.assertGreaterEqual(out['n'], 10)

    def test_municipio_suficiente_sin_pii(self):
        _crear_senales('05001', 12)
        out = agregar_hechos_territorio('05001', ventana_horas=72)
        self.assertEqual(out['estado'], 'ok')
        self.assertEqual(out['nivel'], 'municipio')
        cuerpo = str(out)
        self.assertNotIn('57300', cuerpo)
        self.assertNotIn('nombre', cuerpo.lower())
        self.assertNotIn('telefono', cuerpo.lower())

    def test_sin_territory_id_rechazado(self):
        with self.assertRaises(ValueError):
            agregar_hechos_territorio('', ventana_horas=24)


@override_settings(
    EKI_IQ_RURAL_K=10,
    EKI_IQ_RURAL_AGREGADOS_ENABLED=True,
    DATA_LAKE_ENABLED=False,
)
class AgregadoTerritorialSupresionTests(TestCase):
    def test_suprime_diferencia_ventanas_pequena(self):
        _crear_senales('05001', 15)
        base = consultar_agregado_territorial(
            '05001',
            ventana_horas=72,
            ventana_horas_comparacion=1,
        )
        self.assertEqual(base['estado'], 'ok')
        comps = base.get('comparaciones') or {}
        self.assertNotIn('diferencia_ventanas', comps)

    def test_suprime_diferencia_orgs(self):
        _crear_senales('05001', 12, org_id=1)
        _crear_senales('05001', 3, org_id=2, tipo='empleo.barrera.general')
        out = consultar_agregado_territorial(
            '05001',
            ventana_horas=72,
            org_id=1,
            org_id_comparacion=2,
        )
        self.assertEqual(out['estado'], 'ok')
        comps = out.get('comparaciones') or {}
        self.assertNotIn('diferencia_orgs', comps)


@override_settings(EKI_IQ_RURAL_AGREGADOS_ENABLED=False)
class AgregadoTerritorialFlagTests(TestCase):
    def test_flag_apagado(self):
        out = consultar_agregado_territorial('05001', ventana_horas=72)
        self.assertEqual(out['estado'], 'deshabilitado')


@override_settings(
    EKI_IQ_RURAL_K=10,
    EKI_IQ_RURAL_AGREGADOS_ENABLED=True,
    DATA_LAKE_ENABLED=False,
)
class AgregadoTerritorialAuditoriaTests(TestCase):
    def test_auditoria_escribe_fila(self):
        _crear_senales('05001', 12)
        usuario = User.objects.create_user('calib', password='x')
        antes = ConsultaAgregadoTerritorial.objects.count()
        consultar_agregado_territorial('05001', ventana_horas=72, usuario=usuario)
        self.assertEqual(ConsultaAgregadoTerritorial.objects.count(), antes + 1)
        fila = ConsultaAgregadoTerritorial.objects.latest('consultado_en')
        self.assertEqual(fila.usuario_id, usuario.pk)
        self.assertEqual(fila.territory_id_solicitado, '05001')
        self.assertEqual(fila.estado_resultado, 'ok')