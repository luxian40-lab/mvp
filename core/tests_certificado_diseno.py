from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from PIL import Image

from django.test import TestCase

from core.certificados.certificado_diseno_eki import _cargar_fuentes, render_certificado_diseno_eki
from core.certificados.certificado_service import resolver_plantilla_certificado
from core.certificados.certificado_preview import generar_preview_certificado, plantilla_desde_request
from core.models import Cliente, Curso, Estudiante
from core.certificados.models_certificados import Certificado, PlantillaCertificado


@pytest.mark.django_db
def test_modo_efectivo_diseno_sin_imagen():
    p = PlantillaCertificado(
        nombre='Diseño test',
        modo_plantilla='diseno_eki',
        color_primario='#112233',
        color_secundario='#445566',
    )
    assert p.modo_efectivo() == 'diseno_eki'


class PlantillaGeneralTests(TestCase):
    def test_plantilla_sin_cliente_es_el_certificado_general(self):
        cliente = Cliente.objects.create(
            nombre='Org General',
            contacto_principal='Director',
            email='general@test.com',
            telefono='573001100030',
            activo=True,
        )
        curso = Curso.objects.create(
            nombre='Curso sin plantilla propia',
            descripcion='d',
            cliente=cliente,
            activo=True,
        )
        est = Estudiante.objects.create(
            cedula='333333333',
            nombre='Estudiante General',
            telefono='573001100031',
            cliente=cliente,
            estado_chat='ACTIVO',
            activo=True,
        )
        general = PlantillaCertificado.objects.create(
            nombre='Certificado general',
            cliente=None,
            curso=None,
            modo_plantilla='diseno_eki',
            activa=True,
            por_defecto=False,
        )
        elegida, origen = resolver_plantilla_certificado(est, curso)
        self.assertEqual(elegida.pk, general.pk)
        self.assertEqual(origen, 'general')

        propia = PlantillaCertificado.objects.create(
            nombre='De la organización',
            cliente=cliente,
            curso=None,
            modo_plantilla='diseno_eki',
            activa=True,
        )
        elegida, origen = resolver_plantilla_certificado(est, curso)
        self.assertEqual(elegida.pk, propia.pk)
        self.assertEqual(origen, 'cliente')


@pytest.mark.django_db
def test_modo_imagen_requiere_url_o_archivo():
    p = PlantillaCertificado(nombre='Sin img', modo_plantilla='imagen')
    with pytest.raises(ValidationError):
        p.clean()


@pytest.mark.django_db
def test_render_diseno_eki_genera_png():
    p = PlantillaCertificado(
        nombre='Preview',
        modo_plantilla='diseno_eki',
        texto_superior='Org Demo',
        texto_certificado='CERTIFICADO TEST',
        color_primario='#1d4ed8',
        color_secundario='#059669',
    )
    buf = render_certificado_diseno_eki(plantilla=p)
    assert isinstance(buf, BytesIO)
    data = buf.getvalue()
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    assert len(data) > 5000
    img = Image.open(BytesIO(data))
    from core.certificados.certificado_diseno_eki import A4_ALTO_DEFAULT, A4_ANCHO_DEFAULT, PAPEL_EKI
    assert img.size == (A4_ANCHO_DEFAULT, A4_ALTO_DEFAULT)
    assert img.getpixel((20, 20)) != (255, 255, 255)
    # Papel a un lado del bloque central (nombre/pill); no el centro.
    px = img.getpixel((img.size[0] // 4, img.size[1] // 2))
    assert all(abs(px[i] - PAPEL_EKI[i]) <= 12 for i in range(3))


@pytest.mark.django_db
def test_render_diseno_eki_fondo_grande_no_es_1200x848():
    from django.core.files.uploadedfile import SimpleUploadedFile

    fondo = BytesIO()
    Image.new('RGB', (2400, 1700), (210, 210, 220)).save(fondo, format='PNG')
    p = PlantillaCertificado(
        nombre='Fondo HD',
        modo_plantilla='diseno_eki',
    )
    p.imagen_fondo = SimpleUploadedFile(
        'fondo.png', fondo.getvalue(), content_type='image/png',
    )
    buf = render_certificado_diseno_eki(plantilla=p)
    img = Image.open(buf)
    assert img.size != (1200, 848)
    assert img.size == (2400, 1700)


@pytest.mark.django_db
def test_generar_y_guardar_usa_diseno_eki(monkeypatch):
    cliente = Cliente.objects.create(
        nombre='Org Cert',
        contacto_principal='Director Demo',
        email='cert@test.com',
        telefono='573001100020',
        activo=True,
    )
    curso = Curso.objects.create(nombre='Curso Cert', descripcion='d', cliente=cliente, activo=True)
    est = Estudiante.objects.create(
        cedula='222222222',
        nombre='Estudiante Cert',
        telefono='573001100021',
        cliente=cliente,
        estado_chat='ACTIVO',
        activo=True,
    )
    plantilla = PlantillaCertificado.objects.create(
        nombre='Plantilla diseño',
        curso=curso,
        cliente=cliente,
        modo_plantilla='diseno_eki',
        activa=True,
    )
    cert = Certificado.objects.create(
        estudiante=est,
        curso=curso,
        calificacion_final=88,
        fecha_inicio='2026-01-01',
        fecha_completado='2026-02-01',
    )

    guardados = []

    def fake_guardar(certificado, img_buffer, label=''):
        guardados.append(label)
        certificado.archivo_imagen.name = f'certificados/test_{certificado.codigo_verificacion}.png'
        certificado.emitido = True
        return True

    monkeypatch.setattr('core.certificados.certificado_service._guardar_cert_s3', fake_guardar)

    from core.certificados.certificado_service import generar_y_guardar_certificado

    ok = generar_y_guardar_certificado(cert, plantilla=plantilla, force=True)
    assert ok is True
    assert guardados and 'Diseño eki' in guardados[0]


@pytest.mark.django_db
def test_plantilla_de_imagen_no_cae_en_la_hoja_generica(monkeypatch):
    cliente = Cliente.objects.create(
        nombre='Org Alitic',
        contacto_principal='Director Demo',
        email='alitic@test.com',
        telefono='573001100030',
        activo=True,
    )
    curso = Curso.objects.create(nombre='Crea y Vende', descripcion='d', cliente=cliente, activo=True)
    est = Estudiante.objects.create(
        cedula='333333333',
        nombre='Estudiante Hoja',
        telefono='573001100031',
        cliente=cliente,
        estado_chat='ACTIVO',
        activo=True,
    )
    plantilla = PlantillaCertificado.objects.create(
        nombre='Certificadoalitic',
        curso=curso,
        cliente=cliente,
        modo_plantilla='imagen',
        url_plantilla_imagen='https://ejemplo.test/certificado-alitic.png',
        activa=True,
    )
    cert = Certificado.objects.create(
        estudiante=est,
        curso=curso,
        calificacion_final=100,
        fecha_inicio='2026-01-01',
        fecha_completado='2026-12-16',
    )
    urls = []

    def marcadores_falla(**kwargs):
        urls.append(kwargs.get('plantilla_url_o_path'))
        raise ValueError('sin marcador')

    def simple_en_la_misma_hoja(**kwargs):
        urls.append(kwargs.get('plantilla_url'))
        buf = BytesIO()
        Image.new('RGB', (40, 20), (10, 20, 30)).save(buf, format='PNG')
        buf.seek(0)
        return buf

    monkeypatch.setattr(
        'core.certificados.utils_certificados.generar_certificado_marcadores',
        marcadores_falla,
    )
    monkeypatch.setattr(
        'core.certificados.certificado_service._generar_certificado_simple',
        simple_en_la_misma_hoja,
    )
    monkeypatch.setattr(
        'core.certificados.certificado_service._guardar_cert_s3',
        lambda certificado, img_buffer, label='': True,
    )

    from core.certificados.certificado_service import generar_y_guardar_certificado

    ok = generar_y_guardar_certificado(cert, plantilla=plantilla, force=True)
    assert ok is True
    assert urls == [
        'https://ejemplo.test/certificado-alitic.png',
        'https://ejemplo.test/certificado-alitic.png',
    ]
    assert not any('certificadoeki' in (u or '') for u in urls)


def _png_bytes(color=(200, 200, 200)) -> bytes:
    buf = BytesIO()
    Image.new('RGB', (400, 280), color).save(buf, format='PNG')
    return buf.getvalue()


@pytest.mark.django_db
def test_preview_diseno_eki_sin_guardar():
    plantilla = plantilla_desde_request({
        'modo_plantilla': 'diseno_eki',
        'color_primario': '#112233',
        'color_secundario': '#445566',
        'texto_superior': 'Org Preview',
        'texto_certificado': 'CERT PREVIEW',
    })
    buf = generar_preview_certificado(plantilla, post_data={'modo_plantilla': 'diseno_eki'})
    data = buf.getvalue()
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    assert len(data) > 3000


def test_preview_diseno_eki_usa_nombre_del_curso():
    from types import SimpleNamespace

    from core.certificados.certificado_diseno_eki import CURSO_DEMO
    from core.certificados.certificado_preview import _curso_nombre_para_preview

    plantilla = SimpleNamespace(
        curso=SimpleNamespace(nombre='Comercialización y ventas'),
        curso_id=56,
    )
    assert _curso_nombre_para_preview(plantilla, {}) == 'Comercialización y ventas'
    assert 'demostración' not in CURSO_DEMO.lower()

    buf = generar_preview_certificado(
        SimpleNamespace(
            modo_plantilla='diseno_eki',
            color_primario='#5F3A6E',
            color_secundario='#9A6CAC',
            texto_superior='eki',
            texto_certificado='CERTIFICADO DE FINALIZACIÓN',
            imagen_fondo=None,
            logo_institucion=None,
            curso=SimpleNamespace(nombre='Gestión de costos agropecuarios'),
            curso_id=57,
            modo_efectivo=lambda: 'diseno_eki',
        ),
        post_data={'modo_plantilla': 'diseno_eki'},
    )
    assert buf is not None
    assert len(buf.getvalue()) > 1000


@pytest.mark.django_db
def test_preview_imagen_desde_bytes_sin_marcadores():
    plantilla = PlantillaCertificado(
        nombre='Img preview',
        modo_plantilla='imagen',
    )
    post = {'modo_plantilla': 'imagen'}
    files = {'archivo_plantilla_imagen': BytesIO(_png_bytes())}
    files['archivo_plantilla_imagen'].name = 'plantilla.png'
    buf = generar_preview_certificado(plantilla, post_data=post, files=files)
    data = buf.getvalue()
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    assert len(data) > 500


@pytest.mark.django_db
def test_admin_preview_endpoint_diseno_eki():
    user_model = get_user_model()
    staff = user_model.objects.create_user(
        username='staff-cert-preview',
        password='test12345',
        is_staff=True,
        is_superuser=True,
    )
    plantilla = PlantillaCertificado.objects.create(
        nombre='Plantilla admin preview',
        modo_plantilla='diseno_eki',
        color_primario='#1d4ed8',
        color_secundario='#059669',
    )
    client = Client()
    client.force_login(staff)
    url = reverse('admin:learning_plantillacertificado_preview')
    response = client.post(
        url,
        {
            'modo_plantilla': 'diseno_eki',
            'color_primario': '#1d4ed8',
            'color_secundario': '#059669',
            'texto_superior': 'eki demo',
            'texto_certificado': 'CERTIFICADO',
            'plantilla_id': str(plantilla.pk),
        },
        secure=True,
    )
    assert response.status_code == 200
    assert response['Content-Type'] == 'image/png'
    assert response.content[:8] == b'\x89PNG\r\n\x1a\n'


@pytest.mark.django_db
def test_admin_preview_con_estudiante_real():
    from core.models import Cliente, Estudiante

    user_model = get_user_model()
    staff = user_model.objects.create_user(
        username='staff-cert-est',
        password='test12345',
        is_staff=True,
        is_superuser=True,
    )
    cliente = Cliente.objects.create(
        nombre='Org Preview',
        contacto_principal='A',
        email='pv@test.com',
        telefono='573009999991',
        activo=True,
    )
    est = Estudiante.objects.create(
        cedula='pv1', nombre='Pedro Vista', telefono='573009999992', cliente=cliente, activo=True,
    )
    plantilla = PlantillaCertificado.objects.create(
        nombre='Plantilla con estudiante',
        modo_plantilla='diseno_eki',
        cliente=cliente,
        activa=True,
    )
    client = Client()
    client.force_login(staff)
    url = reverse('admin:learning_plantillacertificado_preview')
    response = client.post(
        url,
        {
            'modo_plantilla': 'diseno_eki',
            'plantilla_id': str(plantilla.pk),
            'estudiante_preview': str(est.pk),
        },
        secure=True,
    )
    assert response.status_code == 200
    assert response['Content-Type'] == 'image/png'


@pytest.mark.django_db
def test_admin_estudiantes_preview_json():
    from core.models import Cliente, Estudiante

    user_model = get_user_model()
    staff = user_model.objects.create_user(
        username='staff-cert-json',
        password='test12345',
        is_staff=True,
        is_superuser=True,
    )
    cliente = Cliente.objects.create(
        nombre='Org JSON',
        contacto_principal='A',
        email='js@test.com',
        telefono='573009999993',
        activo=True,
    )
    Estudiante.objects.create(
        cedula='js1', nombre='Ana JSON', telefono='573009999994', cliente=cliente, activo=True,
    )
    client = Client()
    client.force_login(staff)
    url = reverse('admin:learning_plantillacertificado_estudiantes_preview')
    response = client.get(url + f'?cliente={cliente.pk}', secure=True)
    assert response.status_code == 200
    data = response.json()
    assert len(data['estudiantes']) == 1
    assert data['estudiantes'][0]['nombre'] == 'Ana Json'


@pytest.mark.django_db
def test_obtener_url_plantilla_prioriza_archivo_sobre_url_vieja():
    """Al subir archivo nuevo, no debe ganar la URL antigua pegada en el campo."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    png = _png_bytes()
    plantilla = PlantillaCertificado(
        nombre='Sync URL',
        modo_plantilla='imagen',
        url_plantilla_imagen='https://eki-produccion.s3.us-east-2.amazonaws.com/vieja/plantilla_antigua.png',
    )
    plantilla.archivo_plantilla_imagen = SimpleUploadedFile(
        'plantilla_nueva.png', png, content_type='image/png',
    )
    plantilla.save()
    plantilla.refresh_from_db()

    efectiva = plantilla.obtener_url_plantilla_imagen()
    assert efectiva
    assert 'vieja/plantilla_antigua' not in efectiva
    assert plantilla.url_plantilla_imagen == efectiva
    assert 'plantilla_nueva' in (plantilla.archivo_plantilla_imagen.name or '')


@pytest.mark.django_db
def test_reemplazo_archivo_actualiza_url_segunda_vez():
    """QA: segunda subida debe dejar de apuntar a la key de la primera."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    from core.certificados.certificado_preview import _resolver_fuente_imagen

    p = PlantillaCertificado(
        nombre='Replace twice',
        modo_plantilla='imagen',
        url_plantilla_imagen='https://eki-produccion.s3.us-east-2.amazonaws.com/vieja/old.png',
    )
    p.archivo_plantilla_imagen = SimpleUploadedFile(
        'v1.png', _png_bytes(), content_type='image/png',
    )
    p.save()
    p.refresh_from_db()
    url1 = p.url_plantilla_imagen
    name1 = p.archivo_plantilla_imagen.name

    p.archivo_plantilla_imagen = SimpleUploadedFile(
        'v2.png', _png_bytes(), content_type='image/png',
    )
    # Simula formulario admin que reenvía URL vieja
    p.url_plantilla_imagen = url1
    p.save()
    p.refresh_from_db()

    assert p.archivo_plantilla_imagen.name != name1
    assert 'v2' in (plantilla_name := (p.archivo_plantilla_imagen.name or ''))
    assert p.obtener_url_plantilla_imagen() == p.url_plantilla_imagen
    assert url1 != p.url_plantilla_imagen
    assert 'vieja/old' not in (p.url_plantilla_imagen or '')

    kind, src = _resolver_fuente_imagen(p)
    assert kind in ('url', 'bytes')
    if kind == 'url':
        assert 'vieja/old' not in str(src)
        assert src == p.archivo_plantilla_imagen.url
    else:
        assert isinstance(src, (bytes, bytearray)) and len(src) > 50


def test_fuentes_diseno_eki_son_de_marca():
    titulo, nombre, _medio, _peq, eki, _pill = _cargar_fuentes(1.0)
    assert titulo.getname()[0] == 'Literata'
    assert nombre.getname()[0] == 'Literata'
    assert eki.getname()[0] == 'Covered By Your Grace'


def test_render_legado_soluciones_es_solo_eki():
    from types import SimpleNamespace

    from PIL import ImageChops

    a = Image.open(render_certificado_diseno_eki()).convert('RGB')
    legado = SimpleNamespace(
        color_primario=None,
        color_secundario=None,
        texto_superior='eki - Soluciones Educativas',
        texto_certificado=None,
        imagen_fondo=None,
        logo_institucion=None,
    )
    b = Image.open(render_certificado_diseno_eki(plantilla=legado)).convert('RGB')
    assert ImageChops.difference(a, b).getbbox() is None


def test_render_diseno_eki_con_marca_eki_no_rompe():
    plantilla = PlantillaCertificado(
        nombre='Marca',
        modo_plantilla='diseno_eki',
        texto_superior='eki - Alitic',
        texto_certificado='CERTIFICADO DE FINALIZACIÓN',
        color_primario='#5F3A6E',
        color_secundario='#9A6CAC',
    )
    buf = render_certificado_diseno_eki(plantilla=plantilla)
    img = Image.open(buf)
    img.load()
    assert img.size[0] >= 1200
