# -*- coding: utf-8 -*-
"""El componente de subida no conoce el Module Builder."""
from pathlib import Path

from django.test import SimpleTestCase, override_settings

from core.curso.media_upload_servicio import validar_archivo


class MediaUploadServicioTests(SimpleTestCase):
    def test_rechaza_tipo_y_tamano(self):
        malo = validar_archivo('notas.exe', 100, 'application/octet-stream')
        self.assertFalse(malo['ok'])
        self.assertIn('no está permitido', malo['error'])
        grande = validar_archivo('foto.png', 6 * 1024 * 1024, 'image/png')
        self.assertFalse(grande['ok'])
        self.assertIn('demasiado grande', grande['error'])
        bien = validar_archivo('foto.png', 1024, 'image/png')
        self.assertTrue(bien['ok'])
        self.assertEqual(bien['tipo'], 'imagen')

    @override_settings(WHATSAPP_VIDEO_MAX_BYTES=10)
    def test_el_tope_sale_de_settings(self):
        r = validar_archivo('clip.mp4', 11, 'video/mp4')
        self.assertFalse(r['ok'])

    def test_el_javascript_no_importa_el_builder(self):
        js = Path('static/js/media-uploader/uploader.js').read_text(encoding='utf-8')
        py = Path('core/curso/media_upload_servicio.py').read_text(encoding='utf-8')
        self.assertNotIn('module_builder', js)
        self.assertNotIn('unfold', js.lower())
        self.assertNotIn('module_builder', py)
        for evento in ('upload:progress', 'upload:done', 'upload:error', 'upload:cancel'):
            self.assertIn(evento, js)
        self.assertIn('role="progressbar"', js)
        self.assertIn('Cancelar', js)
        self.assertIn('Reintentar', js)

    def test_pendiente_no_pinta_cien_por_ciento(self):
        js = Path('static/js/media-uploader/uploader.js').read_text(encoding='utf-8')
        idx = js.find('var hecho = function (info)')
        self.assertGreater(idx, 0)
        hecho = js[idx : idx + 900]
        self.assertIn('info.pendiente', hecho)
        self.assertLess(
            hecho.find('info.pendiente'),
            hecho.find("terminar(trabajo, 'upload:done'"),
        )
        self.assertIn("etapa: 'preparando'", hecho)

    def test_imagen_no_entra_a_preparando_antes_de_saber_si_comprime(self):
        js = Path('static/js/media-uploader/uploader.js').read_text(encoding='utf-8')
        idx = js.find('xhr.onload = function ()')
        self.assertGreater(idx, 0)
        bloque = js[idx : idx + 1400]
        self.assertNotIn("etapa: 'preparando'", bloque.split('var despues')[0])
        self.assertIn('despues(trabajo, xhr)', bloque)

    def test_chip_mixto_no_se_parte_y_la_carga_no_queda_pegada(self):
        css_v2 = Path('static/admin/css/module_builder_v2.css').read_text(encoding='utf-8')
        mixto = css_v2.split('.eki-mb-shell--v2 .eki-mb-mixto {', 1)[1].split('}', 1)[0]
        self.assertIn('white-space: nowrap', mixto)
        pantalla = css_v2.split('.eki-mb-shell--v2 .eki-mu__pantalla {', 1)[1].split('}', 1)[0]
        self.assertNotIn('position: sticky', pantalla)
        js = Path('static/admin/js/module_builder.js').read_text(encoding='utf-8')
        self.assertIn("campos.ajax = '1'", js)
        self.assertIn('async_encode', js)
