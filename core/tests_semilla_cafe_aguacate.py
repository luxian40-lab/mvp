from django.test import SimpleTestCase

from core.management.commands.sembrar_catalogo_nat_demo import DEMO_ORGS


class SemillaCafeAguacateTests(SimpleTestCase):
    def test_agronexo_sale_del_json_de_cafe_y_aguacate(self):
        agro = next(org for org in DEMO_ORGS if org['nombre'] == 'Agronexo Demo')
        cultivos = ' '.join(p['cultivos_objetivo'] for p in agro['productos'])
        self.assertEqual(len(agro['productos']), 2)
        self.assertIn('café', cultivos)
        self.assertIn('aguacate', cultivos)
        self.assertEqual(agro['productos'][0]['nombre'], 'Fungicida Café Plus')
