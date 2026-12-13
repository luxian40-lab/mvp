"""Tests for Twilio media helpers (sin links S3 en WhatsApp)."""
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, TestCase

from core.models import WhatsappLog
from core.canal.twilio_media import (
    _es_url_audio_o_imagen,
    cuerpo_con_enlace_archivo,
    codigo_error_twilio_desde_detalle,
    es_error_media_twilio,
    es_url_s3_o_firmada,
    extraer_media_url_de_mensaje,
    media_requiere_enlace_previo,
    mensaje_log_con_media,
    normalizar_media_url_s3,
    optimizar_mp4_bytes_whatsapp,
    persistir_media_paso_whatsapp,
    preparar_url_media_whatsapp,
    url_no_es_media_directo,
)


class TwilioMediaHelpersTests(SimpleTestCase):
    def test_es_error_media_codes(self):
        self.assertTrue(es_error_media_twilio(63021))
        self.assertTrue(es_error_media_twilio('HTTP 400: 63019 Media download failed'))
        self.assertTrue(es_error_media_twilio('63005 Channel rejected'))
        self.assertFalse(es_error_media_twilio(21211))
        self.assertFalse(es_error_media_twilio('ok'))

    def test_codigo_error_twilio_desde_detalle(self):
        self.assertEqual(codigo_error_twilio_desde_detalle(''), '')
        self.assertEqual(codigo_error_twilio_desde_detalle(None), '')
        self.assertEqual(
            codigo_error_twilio_desde_detalle('63019 Media failed to download'),
            '63019',
        )
        self.assertEqual(codigo_error_twilio_desde_detalle('opt-out 21610'), '21610')
        self.assertEqual(codigo_error_twilio_desde_detalle('algo raro sin codigo'), 'otro')

    def test_normalizar_s3_regional(self):
        u = 'https://eki-produccion.s3.amazonaws.com/media/a.mp4'
        out = normalizar_media_url_s3(u)
        self.assertIn('s3.us-east-2.amazonaws.com', out)

    def test_normalizar_no_rompe_firma_convertir_a_publica(self):
        """URL firmada → pública regional (sin query X-Amz). Evita 63019."""
        firmada = (
            'https://eki-produccion.s3.amazonaws.com/c1/VIDEOS_FINANZAS/Modulo_0.mp4'
            '?response-content-type=video%2Fmp4&X-Amz-Algorithm=AWS4-HMAC-SHA256'
            '&X-Amz-Signature=abc123'
        )
        out = normalizar_media_url_s3(firmada)
        self.assertEqual(
            out,
            'https://eki-produccion.s3.us-east-2.amazonaws.com/c1/VIDEOS_FINANZAS/Modulo_0.mp4',
        )
        self.assertNotIn('X-Amz-', out)

    def test_normalizar_encode_espacios(self):
        u = 'https://eki-produccion.s3.amazonaws.com/c1/VIDEOS_FINANZAS/2.2. Presupuesto.jpg.jpeg'
        out = normalizar_media_url_s3(u)
        self.assertIn('%20', out)
        self.assertIn('s3.us-east-2.amazonaws.com', out)

    def test_normalizar_plus_como_espacio(self):
        """Catálogo con '+' / %2B donde el objeto S3 tiene espacio → %20."""
        u = 'https://eki-produccion.s3.amazonaws.com/c1/VIDEOS_FINANZAS/2.2.+Presupuesto.jpg.jpeg'
        out = normalizar_media_url_s3(u)
        self.assertIn('2.2.%20Presupuesto', out)
        self.assertNotIn('%2B', out)

        u2 = 'https://eki-produccion.s3.us-east-2.amazonaws.com/c1/VIDEOS_FINANZAS/2.2.%2BPresupuesto.jpg.jpeg'
        out2 = normalizar_media_url_s3(u2)
        self.assertIn('2.2.%20Presupuesto', out2)
        self.assertNotIn('%2B', out2)

    def test_youtube_no_directo(self):
        self.assertTrue(url_no_es_media_directo('https://www.youtube.com/watch?v=abc'))
        self.assertFalse(url_no_es_media_directo('https://eki-produccion.s3.us-east-2.amazonaws.com/x.mp4'))

    def test_mensaje_log_persiste_media(self):
        msg = mensaje_log_con_media('Aquí tiene el material', 'https://cdn.example/a.mp4')
        self.assertIn('[MEDIA:https://cdn.example/a.mp4]', msg)
        self.assertEqual(extraer_media_url_de_mensaje(msg), 'https://cdn.example/a.mp4')

    def test_cuerpo_enlace_permite_externo_bloquea_s3(self):
        body = cuerpo_con_enlace_archivo('Ver material', 'https://youtu.be/abc')
        self.assertIn('📎 Archivo:', body)
        self.assertIn('https://youtu.be/abc', body)

        s3 = 'https://eki-produccion.s3.us-east-2.amazonaws.com/media/a.mp4'
        self.assertTrue(es_url_s3_o_firmada(s3))
        body_s3 = cuerpo_con_enlace_archivo('Ver material', s3)
        self.assertEqual(body_s3, 'Ver material')
        self.assertNotIn('amazonaws.com', body_s3)

        firmada = 'https://eki-produccion.s3.us-east-2.amazonaws.com/x.mp4?X-Amz-Signature=abc'
        self.assertEqual(cuerpo_con_enlace_archivo('hola', firmada), 'hola')

    def test_media_requiere_enlace_previo_desactivado(self):
        self.assertFalse(media_requiere_enlace_previo('https://x/a.mp4'))
        self.assertFalse(media_requiere_enlace_previo('https://x/a.png'))

    def test_mp4_faststart_remux_mueve_moov(self):
        from core.canal.twilio_media import mp4_necesita_faststart, remux_mp4_faststart

        # ftyp(8+8) + mdat(8+4) + moov(8+4) — moov al final
        ftyp = (20).to_bytes(4, 'big') + b'ftyp' + b'isom' + b'\x00' * 8
        mdat = (12).to_bytes(4, 'big') + b'mdat' + b'XXXX'
        moov = (12).to_bytes(4, 'big') + b'moov' + b'YYYY'
        raw = ftyp + mdat + moov
        self.assertTrue(mp4_necesita_faststart(raw))
        fixed = remux_mp4_faststart(raw)
        self.assertFalse(mp4_necesita_faststart(fixed))
        # moov debe ir antes de mdat
        self.assertLess(fixed.find(b'moov'), fixed.find(b'mdat'))

    def test_probe_codecs_empty_without_ffprobe(self):
        from unittest.mock import patch

        from core.canal.twilio_media import probe_mp4_codecs

        with patch('shutil.which', return_value=None):
            self.assertEqual(
                probe_mp4_codecs(b'x'),
                {'video': '', 'audio': '', 'ok_wa': False, 'profile': ''},
            )

    def test_optimizar_mp4_sin_ffmpeg_hace_remux(self):
        from unittest.mock import patch

        from core.canal.twilio_media import mp4_necesita_faststart

        ftyp = (20).to_bytes(4, 'big') + b'ftyp' + b'isom' + b'\x00' * 8
        mdat = (12).to_bytes(4, 'big') + b'mdat' + b'XXXX'
        moov = (12).to_bytes(4, 'big') + b'moov' + b'YYYY'
        raw = ftyp + mdat + moov
        with patch('shutil.which', return_value=None):
            out = optimizar_mp4_bytes_whatsapp(raw)
        self.assertFalse(mp4_necesita_faststart(out))
        self.assertLess(out.find(b'moov'), out.find(b'mdat'))


class PrepararUrlMediaWhatsappCacheTests(SimpleTestCase):
    def test_head_object_falla_registra_y_sigue_con_descarga(self):
        url_in = 'https://eki-produccion.s3.amazonaws.com/c1/modulo.mp4'
        expected = normalizar_media_url_s3(url_in)
        fake_raw = b'\x00\x00\x00\x18ftypisom' + (b'\x00' * 80)
        mock_client = MagicMock()
        mock_client.head_object.side_effect = Exception('fallo s3')

        with patch('boto3.client', return_value=mock_client):
            with patch('core.canal.twilio_media._descargar_bytes', return_value=fake_raw) as dl:
                with patch('core.canal.twilio_media.mp4_bitstream_ilegible', return_value=False):
                    with patch(
                        'core.canal.twilio_media.mp4_necesita_reencode_whatsapp',
                        return_value=False,
                    ):
                        with patch(
                            'core.canal.twilio_media.mp4_necesita_faststart',
                            return_value=False,
                        ):
                            with patch('core.canal.twilio_media.logger.exception') as log_exc:
                                out = preparar_url_media_whatsapp(url_in)

        mock_client.head_object.assert_called_once()
        log_exc.assert_called_once_with(
            'No se pudo mirar la caché del video; se descarga el archivo.',
        )
        dl.assert_called_once_with(expected)
        self.assertEqual(out, expected)


class EncodeWhatsappPlanTests(SimpleTestCase):
    """Escalera eki_wa_v2: nitidez primero, 480 px solo si el presupuesto no da para 720."""

    def test_archivo_que_cabe_prioriza_crf_bajo_sin_480(self):
        from core.canal.twilio_media import plan_mp4_encodes_whatsapp

        plan = plan_mp4_encodes_whatsapp(4 * 1024 * 1024, 40.0, 1280)
        self.assertEqual(len(plan), 1)
        self.assertEqual(plan[0]['max_width'], 720)
        self.assertEqual(plan[0]['crf'], 20)
        self.assertIsNotNone(plan[0]['maxrate_bps'])
        self.assertGreaterEqual(plan[0]['maxrate_bps'], 400_000)
        self.assertNotIn(480, [step['max_width'] for step in plan])

    def test_archivo_que_cabe_no_amplia_ancho_chico(self):
        from core.canal.twilio_media import plan_mp4_encodes_whatsapp

        plan = plan_mp4_encodes_whatsapp(2 * 1024 * 1024, 15.0, 540)
        self.assertEqual(plan[0]['max_width'], 540)
        self.assertEqual(plan[0]['crf'], 20)

    def test_clip_90s_sobre_16mb_se_queda_en_720(self):
        from core.canal.twilio_media import plan_mp4_encodes_whatsapp

        plan = plan_mp4_encodes_whatsapp(20 * 1024 * 1024, 90.0, 1920)
        first = plan[0]
        self.assertGreaterEqual(first['max_width'], 720)
        self.assertLessEqual(first['crf'], 21)
        self.assertGreaterEqual(first['maxrate_bps'], 400_000)

    def test_video_largo_baja_resolucion(self):
        from core.canal.twilio_media import plan_mp4_encodes_whatsapp

        plan = plan_mp4_encodes_whatsapp(40 * 1024 * 1024, 600.0, 1920)
        self.assertEqual(plan[0]['max_width'], 480)
        self.assertLessEqual(plan[0]['crf'], 28)
        self.assertIsNotNone(plan[0]['maxrate_bps'])

    def test_sin_duracion_no_empieza_en_480(self):
        from core.canal.twilio_media import plan_mp4_encodes_whatsapp

        plan = plan_mp4_encodes_whatsapp(20 * 1024 * 1024, 0, 1920)
        self.assertEqual(plan[0]['max_width'], 720)
        self.assertEqual(plan[0]['crf'], 21)
        self.assertEqual(plan[-1]['max_width'], 480)

    def test_argv_lleva_lanczos_preset_medium_y_main(self):
        from core.canal.twilio_media import ffmpeg_wa_argv

        argv = ffmpeg_wa_argv(
            'in.mp4',
            'out.mp4',
            max_width=720,
            crf=20,
            audio_bitrate='96k',
            maxrate_bps=1_200_000,
        )
        joined = ' '.join(argv)
        self.assertIn('flags=lanczos', joined)
        self.assertIn('veryfast', argv)
        self.assertIn('20', argv)
        self.assertIn('main', argv)
        self.assertIn('yuv420p', argv)
        self.assertIn('+faststart', joined)
        self.assertIn('1200k', argv)
        self.assertIn('2400k', argv)
        self.assertEqual(argv[argv.index('-preset') + 1], 'veryfast')

    def test_mp4_ya_apto_no_reencodea_en_upload(self):
        from core.admin._common import _procesar_mp4_bytes_whatsapp

        raw = b'\x00\x00\x00\x18ftypisom' + (b'\x00' * 80)
        with patch(
            'core.canal.twilio_media.evaluar_mp4_listo_whatsapp',
            return_value={
                'apto': True,
                'bytes': len(raw),
                'razon': 'ok',
                'necesita_faststart': False,
            },
        ):
            with patch('core.canal.twilio_media.optimizar_mp4_bytes_whatsapp') as opt:
                out, _name, carpeta, gate = _procesar_mp4_bytes_whatsapp(
                    raw, 'clip.mp4', carpeta='modulos/pasos',
                )
        opt.assert_not_called()
        self.assertEqual(out, raw)
        self.assertEqual(carpeta, 'modulos/pasos')
        self.assertTrue(gate['apto'])

    def test_mp4_ya_apto_no_reencodea_en_course_engine(self):
        from core.course_engine.compose import preparar_mp4_eki_wa_v1

        raw = b'\x00\x00\x00\x18ftypisom' + (b'\x00' * 80)
        with patch(
            'core.canal.twilio_media.evaluar_mp4_listo_whatsapp',
            return_value={
                'apto': True,
                'bytes': len(raw),
                'razon': 'ok',
                'necesita_faststart': False,
            },
        ):
            with patch('core.canal.twilio_media.optimizar_mp4_bytes_whatsapp') as opt:
                out, gate = preparar_mp4_eki_wa_v1(raw)
        opt.assert_not_called()
        self.assertEqual(out, raw)
        self.assertTrue(gate['apto'])

    def test_optimizar_para_en_crf20_si_el_primer_pase_cabe(self):
        calls = []

        def _fake(data, **kwargs):
            calls.append(kwargs)
            return b'x' * 2000

        with patch('shutil.which', return_value='ffmpeg'):
            with patch(
                'core.canal.twilio_media.probe_mp4_fuente',
                return_value={'width': 1280, 'height': 720, 'duration': 40.0},
            ):
                with patch('core.canal.twilio_media._ffmpeg_encode_wa', side_effect=_fake):
                    out = optimizar_mp4_bytes_whatsapp(b'abcd' * 100)
        self.assertEqual(out, b'x' * 2000)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]['crf'], 20)
        self.assertEqual(calls[0]['max_width'], 720)
        self.assertIsNotNone(calls[0]['maxrate_bps'])
        self.assertGreaterEqual(calls[0]['maxrate_bps'], 400_000)

    def test_el_limite_de_celery_no_se_traga(self):
        from celery.exceptions import SoftTimeLimitExceeded

        from core.canal.twilio_media import _ffmpeg_encode_wa

        with patch('shutil.which', return_value='ffmpeg'):
            with patch(
                'subprocess.run',
                side_effect=SoftTimeLimitExceeded(),
            ):
                with self.assertRaises(SoftTimeLimitExceeded):
                    _ffmpeg_encode_wa(b'\x00' * 80)

    def test_perfil_high_real_queda_main_720_y_apto(self):
        import os
        import shutil
        import subprocess
        import tempfile

        if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
            self.skipTest('ffmpeg/ffprobe no instalados')
        from core.canal.twilio_media import (
            evaluar_mp4_listo_whatsapp,
            mp4_necesita_faststart,
            probe_mp4_codecs,
            probe_mp4_fuente,
        )

        fd, src = tempfile.mkstemp(suffix='.mp4')
        os.close(fd)
        try:
            gen = subprocess.run(
                [
                    'ffmpeg', '-y',
                    '-f', 'lavfi', '-i', 'testsrc=size=1280x720:rate=15:duration=8',
                    '-f', 'lavfi', '-i', 'sine=frequency=440:duration=8',
                    '-c:v', 'libx264', '-profile:v', 'high', '-pix_fmt', 'yuv420p',
                    '-b:v', '1500k',
                    '-c:a', 'aac', '-shortest',
                    src,
                ],
                capture_output=True,
                text=True,
                timeout=90,
            )
            self.assertEqual(gen.returncode, 0, (gen.stderr or '')[-400:])
            with open(src, 'rb') as fh:
                raw = fh.read()
            self.assertGreater(len(raw), 64 * 1024)
            self.assertLess(len(raw), 16 * 1024 * 1024)
            antes = probe_mp4_codecs(raw)
            self.assertIn('high', (antes.get('profile') or ''))
            out = optimizar_mp4_bytes_whatsapp(raw)
            gate = evaluar_mp4_listo_whatsapp(out)
            self.assertTrue(gate.get('apto'), gate)
            codecs = probe_mp4_codecs(out)
            self.assertIn('main', (codecs.get('profile') or ''))
            self.assertTrue(codecs.get('ok_wa'), codecs)
            meta = probe_mp4_fuente(out)
            self.assertEqual(meta['width'], 720)
            self.assertFalse(mp4_necesita_faststart(out))
            self.assertLessEqual(len(out), 16 * 1024 * 1024)
        finally:
            try:
                os.unlink(src)
            except OSError:
                pass


class TwilioMediaCallbackFallbackTests(TestCase):
    def test_callback_63021_reintenta_media_sin_link_s3_en_texto(self):
        from unittest.mock import patch

        from core.views import _registrar_estado_twilio_callback

        url = 'https://eki-produccion.s3.us-east-2.amazonaws.com/media/demo.mp4'
        log = WhatsappLog.objects.create(
            telefono='573026480629',
            mensaje=mensaje_log_con_media('Aquí tiene el material del módulo. Revíselo con calma.', url),
            mensaje_id='MMf414dea0218286e02a3c412db3e35866',
            tipo='SENT',
            estado='SENT',
        )
        with patch('core.canal.envios.enviar_whatsapp_twilio') as send_mock:
            send_mock.return_value = {'success': True, 'mensaje_id': 'MMnew'}
            with patch('core.canal.twilio_media.preparar_url_media_whatsapp', side_effect=lambda u: u):
                _registrar_estado_twilio_callback({
                    'MessageSid': log.mensaje_id,
                    'MessageStatus': 'undelivered',
                    'ErrorCode': '63021',
                    'ErrorMessage': 'Channel invalid content error',
                })
            send_mock.assert_called_once()
            body = send_mock.call_args.kwargs.get('texto') or send_mock.call_args[0][1]
            self.assertNotIn('amazonaws.com', body)

        log.refresh_from_db()
        self.assertEqual(log.estado, 'UNDELIVERED')
        self.assertIn('63021', log.error_detalle or '')
        self.assertIn('RETRY:1', log.error_detalle or '')


class PersistirMediaPasoWhatsappTests(TestCase):
    def setUp(self):
        from core.models import Cliente, Curso, Modulo, PasoModulo, SeccionModulo

        cli = Cliente.objects.create(nombre='QA Media Impulso', activo=True)
        curso = Curso.objects.create(nombre='Impulso QA media', cliente=cli, activo=True)
        mod = Modulo.objects.create(curso=curso, numero=10, titulo='HV', contenido='x')
        sec = SeccionModulo.objects.create(modulo=mod, orden=1, titulo='S')
        self.paso = PasoModulo.objects.create(
            modulo=mod,
            seccion=sec,
            orden=1,
            titulo='cv',
            contenido='',
            media_url='https://eki-produccion.s3.us-east-2.amazonaws.com/media/cv.pdf',
            media_wa_apto=None,
            activo=True,
        )

    def test_pdf_y_mp3_entran_en_correccion_mime(self):
        self.assertTrue(_es_url_audio_o_imagen('https://x/file.mp3'))
        self.assertTrue(_es_url_audio_o_imagen('https://x/cv.pdf'))

    @patch('core.canal.twilio_media.preparar_url_media_whatsapp')
    def test_persistir_marca_apto_y_actualiza_url(self, mock_prep):
        ready = 'https://eki-produccion.s3.us-east-2.amazonaws.com/media/whatsapp_ready/cv.pdf'
        mock_prep.return_value = ready
        ok, msg = persistir_media_paso_whatsapp(self.paso)
        self.paso.refresh_from_db()
        self.assertTrue(ok, msg)
        self.assertTrue(self.paso.media_wa_apto)
        self.assertEqual(self.paso.media_url, ready)

    @patch('core.canal.twilio_media.preparar_url_media_whatsapp')
    def test_persistir_no_marca_apto_si_no_preparable(self, mock_prep):
        mock_prep.return_value = None
        ok, msg = persistir_media_paso_whatsapp(self.paso)
        self.paso.refresh_from_db()
        self.assertFalse(ok)
        self.assertIsNone(self.paso.media_wa_apto)
        self.assertIn('no preparable', msg)
