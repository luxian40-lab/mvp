"""Listas de quién entra en cada tasa, y filtros de la retención en Analítica."""
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from core.models import Cliente, Curso, Estudiante, GrupoEstudiantes, ProgresoEstudiante
from portal.analitica_segmentos import ids_segmento_caja
from portal.metricas_curso import metricas_cursos
from portal.models import PortalUsuario
from portal.uso_plataforma import uso_plataforma


def _org(nombre, tel):
    return Cliente.objects.create(
        nombre=nombre,
        contacto_principal='A',
        email=f'{nombre.lower()}@test.com',
        telefono=tel,
        activo=True,
        portal_productos='cursos',
    )


@override_settings(SECURE_SSL_REDIRECT=False)
class AnaliticaSegmentosTests(TestCase):
    def setUp(self):
        self.org = _org('SegOrg', '573009991001')
        self.otra = _org('SegOtra', '573009991002')
        self.curso = Curso.objects.create(nombre='Curso seg', cliente=self.org, activo=True)
        self.otro_curso = Curso.objects.create(nombre='Otro seg', cliente=self.org, activo=True)
        self.grupo = GrupoEstudiantes.objects.create(nombre='Cohorte seg', cliente=self.org, activo=True)
        self.empezo = Estudiante.objects.create(
            nombre='Ya Empezo', cedula='991001', telefono='573001991001',
            cliente=self.org, activo=True,
        )
        self.quieto = Estudiante.objects.create(
            nombre='Nunca Empezo', cedula='991002', telefono='573001991002',
            cliente=self.org, activo=True,
        )
        self.ajeno = Estudiante.objects.create(
            nombre='Ajeno Seg', cedula='991099', telefono='573001991099',
            cliente=self.otra, activo=True,
        )
        ProgresoEstudiante.objects.create(
            estudiante=self.empezo,
            curso=self.curso,
            fecha_ultimo_avance=timezone.now(),
        )
        ProgresoEstudiante.objects.create(estudiante=self.quieto, curso=self.curso)
        ProgresoEstudiante.objects.create(
            estudiante=self.ajeno,
            curso=self.curso,
            fecha_ultimo_avance=timezone.now(),
        )
        self.grupo.estudiantes.add(self.empezo)
        self.user = User.objects.create_user('seg_admin', 's@t.com', 'pass')
        PortalUsuario.objects.create(user=self.user, organizacion=self.org, rol='admin')
        self.http = Client()
        self.http.post('/portal/login/', {'username': 'seg_admin', 'password': 'pass'})

    def test_las_listas_coinciden_con_la_caja(self):
        metricas = metricas_cursos(self.org)
        uso = uso_plataforma(self.org)
        self.assertEqual(
            len(ids_segmento_caja(self.org, 'inicio')),
            metricas['total']['iniciaron_reg'],
        )
        self.assertEqual(
            len(ids_segmento_caja(self.org, 'no_inicio')),
            uso['no_inicio_n'],
        )
        self.assertEqual(
            len(ids_segmento_caja(self.org, 'culminaron')),
            metricas['total']['terminaron_reg'],
        )
        self.assertIn(self.empezo.id, ids_segmento_caja(self.org, 'inicio'))
        self.assertNotIn(self.quieto.id, ids_segmento_caja(self.org, 'inicio'))
        self.assertIn(self.quieto.id, ids_segmento_caja(self.org, 'no_inicio'))
        self.assertNotIn(self.ajeno.id, ids_segmento_caja(self.org, 'inicio'))

    def test_ver_mas_muestra_quien_inicio_y_quien_no(self):
        inicio = self.http.get('/portal/analitica/personas/?segmento=inicio')
        self.assertEqual(inicio.status_code, 200)
        html = inicio.content.decode()
        self.assertIn('Ya Empezo', html)
        self.assertNotIn('Nunca Empezo', html)
        self.assertNotIn('Ajeno Seg', html)
        no = self.http.get('/portal/analitica/personas/?segmento=no_inicio')
        self.assertEqual(no.status_code, 200)
        no_html = no.content.decode()
        self.assertIn('Nunca Empezo', no_html)
        self.assertNotIn('Ya Empezo', no_html)
        self.assertNotIn('Ajeno Seg', no_html)

    def test_el_curso_ajeno_no_entra_en_el_filtro(self):
        curso_b = Curso.objects.create(nombre='Curso B seg', cliente=self.otra, activo=True)
        r = self.http.get(f'/portal/analitica/personas/?segmento=inicio&curso={curso_b.pk}')
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('Ya Empezo', html)
        self.assertNotIn('Ajeno Seg', html)

    def test_retencion_en_analitica_filtra_y_muestra_la_recomendacion(self):
        r = self.http.get('/portal/analitica/?s=retencion')
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('id="ana-ret-curso"', html)
        self.assertIn('id="ana-ret-grupo"', html)
        self.assertIn('name="desde"', html)
        self.assertIn('name="hasta"', html)
        self.assertLess(html.find('>Recomendaciones<'), html.find('>Personas en riesgo alto<'))
        self.assertIn('Cohorte seg', html)
        self.assertIn('Dónde caen', html)
        self.assertIn('Más datos', html)
