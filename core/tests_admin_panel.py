"""Tests del Panel ejecutivo en Inicio (/admin/)."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase, override_settings

from core.admin_vistas.views_admin_panel import _build_ecosistema, _pct_delta, build_panel_snapshot
from core.analitica.models_resumen_diario import ResumenDiarioCurso
from core.analitica.resumen_diario_service import fecha_resumen_ultimo_dia_cerrado
from core.models import Cliente, Curso, Modulo


class PanelSnapshotHelpersTests(SimpleTestCase):
    def test_pct_delta_basico(self):
        self.assertEqual(_pct_delta(120, 100), 20)
        self.assertEqual(_pct_delta(0, 0), None)
        self.assertIsNone(_pct_delta(5, 0))
        self.assertEqual(_pct_delta(80, 100), -20)

    def test_ecosistema_studio_no_conecta_aprende(self):
        eco = _build_ecosistema(
            cursos_activos=2,
            est_activos=10,
            activos_7d=4,
            empresas=3,
            campanas_enviadas=1,
            campanas_7d=1,
            certs=2,
            avance=40.0,
            eventos_ia=2,
            eventos_ia_total=9,
            sin_progreso=0,
        )
        ids = {n['id'] for n in eco['nodos']}
        self.assertIn('campo', ids)
        self.assertIn('studio', ids)
        self.assertIn('aprende', ids)
        pairs = {(e['from'], e['to']) for e in eco['aristas']}
        self.assertNotIn(('studio', 'aprende'), pairs)
        self.assertNotIn(('aprende', 'studio'), pairs)
        for a, b in pairs:
            self.assertNotIn(a, ('studio', 'infra'))
            self.assertNotIn(b, ('studio', 'infra'))
        studio = next(n for n in eco['nodos'] if n['id'] == 'studio')
        self.assertTrue(studio.get('island'))
        self.assertIn('proxy', studio['value'].lower())
        campo = next(n for n in eco['nodos'] if n['id'] == 'campo')
        self.assertTrue(campo.get('anchor'))
        self.assertIn('portal', ids)
        self.assertIn('nat', ids)
        self.assertIn('certs', ids)
        self.assertIn('infra', ids)
        self.assertEqual(len(eco['nodos']), 13)
        self.assertIn('cobertura', ids)
        self.assertIn('twilio', ids)


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1", "admin.eki.technology"],
)
class PanelViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_superuser(
            username="panel_smoke",
            email="panel@eki.test",
            password="PanelSmoke2026!",
        )

    def setUp(self):
        self.client = Client(HTTP_HOST="admin.eki.technology")
        assert self.client.login(username="panel_smoke", password="PanelSmoke2026!")

    def test_build_panel_snapshot_keys(self):
        snap = build_panel_snapshot(force=True)
        self.assertIn("kpis", snap)
        self.assertEqual(len(snap["kpis"]), 5)
        self.assertIn("espacios", snap)
        self.assertEqual(len(snap["espacios"]), 2)
        self.assertEqual(snap.get("atajos"), [])
        self.assertTrue(snap.get("acciones"))
        self.assertTrue(all("delta_dir" in k for k in snap["kpis"]))
        self.assertIn("mapa", snap)
        self.assertIn("alertas", snap)
        self.assertTrue(snap["alertas"])
        self.assertIn("activos_7d", snap)
        self.assertIn("atajos", snap)
        self.assertIn("ecosistema", snap)
        self.assertIn("actualizado", snap)
        self.assertEqual(len(snap["inicio_cifras"]), 3)
        self.assertEqual(
            [c["label"] for c in snap["inicio_cifras"]],
            ["Activos", "Sin progreso", "Fallos 24 h"],
        )
        self.assertIsInstance(snap["cola"], list)
        self.assertLessEqual(len(snap["cola"]), 5)
        eco = snap["ecosistema"]
        self.assertEqual(len(eco["nodos"]), 13)
        self.assertTrue(eco["aristas"])
        ids = {n["id"] for n in eco["nodos"]}
        self.assertEqual(
            ids,
            {
                "studio",
                "aprende",
                "portal",
                "campo",
                "empresas",
                "campanas",
                "nat",
                "ia",
                "certs",
                "impacto",
                "infra",
                "cobertura",
                "twilio",
            },
        )
        pairs = {(e["from"], e["to"]) for e in eco["aristas"]}
        self.assertNotIn(("studio", "aprende"), pairs)

    def test_panel_redirige_a_inicio(self):
        r = self.client.get("/admin/panel/", follow=False)
        self.assertIn(r.status_code, (301, 302))
        self.assertTrue(r["Location"].endswith("/admin/") or "/admin/" in r["Location"])

    def test_inicio_es_panel_ejecutivo(self):
        r = self.client.get("/admin/", follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Personas activas")
        self.assertContains(r, "Requiere acción hoy")
        self.assertNotContains(r, "Todos los módulos del sistema")
        self.assertNotContains(r, "Ecosistema eki")
        self.assertNotContains(r, "Más espacios")
        self.assertNotContains(r, "Operar · Medir · Configurar")
        mapa = self.client.get("/admin/dashboard/?tab=territorio", follow=True)
        self.assertEqual(mapa.status_code, 200)
        self.assertContains(mapa, "Territorio y señales")
        self.assertContains(mapa, "mapa-panel-inicio")

    def test_unfold_dashboard_callback_inyecta_snap(self):
        from core.admin_vistas.views_admin_panel import unfold_dashboard_callback

        ctx = unfold_dashboard_callback(None, {})
        self.assertIn("inicio", ctx)
        self.assertIn("cifras", ctx["inicio"])
        self.assertIn("conversaciones_url", ctx)
        self.assertIn("dashboard_url", ctx)

    def test_cobertura_api_global(self):
        r = self.client.get("/admin/cobertura/datos.json?global=1&force=1", follow=True)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIn("por_municipio_clave", data)
        self.assertEqual(data.get("filtro"), "global_todos_estudiantes")
        self.assertIn("generated_at", data)

    def test_espacios_no_duplican_empresas_ni_inventan_insights(self):
        snap = build_panel_snapshot(force=True)
        portal = next(e for e in snap["espacios"] if e["key"] == "portal")
        labels = [m["label"] for m in portal["metrics"]]
        self.assertEqual(labels, ["Orgs", "Estudiantes", "Activos 7d"])
        exito = next(e for e in snap["espacios"] if e["key"] == "exito")
        self.assertEqual(exito["metrics"][0]["label"], "Sin progreso")

    def test_campanas_7d_cuenta_enviolog_no_fecha_creacion(self):
        from datetime import timedelta

        from django.utils import timezone

        from core.models import Campana, Cliente, EnvioLog, Estudiante

        cli = Cliente.objects.create(nombre="Org panel camp", activo=True)
        est = Estudiante.objects.create(
            nombre="E camp",
            cedula="9100191001",
            telefono="573009100191",
            cliente=cli,
            activo=True,
        )
        camp = Campana.objects.create(nombre="Vieja ejecutada", cliente=cli, ejecutada=True)
        Campana.objects.filter(pk=camp.pk).update(
            fecha_creacion=timezone.now() - timedelta(days=40)
        )
        EnvioLog.objects.create(campana=camp, estudiante=est, estado="ENVIADO")
        snap = build_panel_snapshot(force=True)
        camp_kpi = next(k for k in snap["kpis"] if k["label"] == "Campañas")
        self.assertEqual(camp_kpi["note"], "1 en 7d")


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1", "admin.eki.technology"],
)
class PanelResumenDiarioTests(TestCase):
    def setUp(self):
        self.cli = Cliente.objects.create(
            nombre='Panel Resumen Org',
            contacto_principal='A',
            email='panelres@test.com',
            telefono='573009910001',
            activo=True,
        )
        self.curso = Curso.objects.create(nombre='Curso Panel', cliente=self.cli, activo=True)
        Modulo.objects.create(curso=self.curso, numero=1, titulo='M1', descripcion='', contenido='c')
        self.fecha = fecha_resumen_ultimo_dia_cerrado()

    @override_settings(EKI_RESUMEN_DIARIO_ENABLED=False)
    def test_inicio_flag_off_no_consulta_resumen(self):
        with patch.object(ResumenDiarioCurso.objects, 'filter', wraps=ResumenDiarioCurso.objects.filter) as m:
            snap = build_panel_snapshot(force=True)
            m.assert_not_called()
        est = next(k for k in snap['kpis'] if k['label'] == 'Estudiantes activos')
        self.assertIn('activos 7d', est['note'])

    @override_settings(EKI_RESUMEN_DIARIO_ENABLED=True)
    def test_inicio_flag_on_nota_kpi_desde_resumen(self):
        ResumenDiarioCurso.objects.create(
            fecha=self.fecha,
            cliente=self.cli,
            curso=self.curso,
            inscritos=55,
            mensajes_entrantes=4,
            mensajes_salientes=6,
            certificados=2,
        )
        snap = build_panel_snapshot(force=True)
        est = next(k for k in snap['kpis'] if k['label'] == 'Estudiantes activos')
        self.assertIn('55 inscritos', est['note'])
        self.assertIn('10 mensajes día', est['note'])
        certs = next(k for k in snap['kpis'] if k['label'] == 'Certificados')
        self.assertEqual(certs['note'], '2 cert. día cerrado')


class AdminTonesCssTests(SimpleTestCase):
    def test_cielo_no_recolorea_todos_los_anchors(self):
        from pathlib import Path

        css = Path("static/admin/css/eki_admin_tones.css").read_text(encoding="utf-8")
        self.assertNotIn("a:not(.button)", css)
        self.assertIn("text-white", css)
        self.assertIn('data-eki-tone="manana"', css)
        self.assertIn('data-eki-tone="campo"', css)
        self.assertIn("--eki-ink", css)
        dropdown = Path(
            "templates/unfold/helpers/eki_tone_switch_dropdown.html"
        ).read_text(encoding="utf-8")
        self.assertIn('data-tone="campo"', dropdown)
        self.assertIn('data-tone="noche"', dropdown)
        self.assertNotIn('data-tone="manana"', dropdown)
        self.assertNotIn('data-tone="tarde"', dropdown)

    def test_ecosistema_grados_suaves(self):
        from pathlib import Path

        css = Path("static/admin/css/eki_admin_unfold.css").read_text(encoding="utf-8")
        self.assertIn("rotateX(5deg)", css)
        self.assertNotIn("rotateX(14deg)", css)
        self.assertNotIn("rotateX(-14deg)", css)
