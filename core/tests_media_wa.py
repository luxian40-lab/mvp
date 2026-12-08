"""Tests helper media_id (P4-full)."""
from unittest.mock import patch

from django.test import TestCase, override_settings

from core.canal.media_wa import resolver_media_id, sha256_bytes
from core.canal.models_p4_wa import MediaWA


@override_settings(
    WHATSAPP_TOKEN='tok',
    WHATSAPP_PHONE_ID='2002',
    WHATSAPP_API_VERSION='v19.0',
)
class MediaWATests(TestCase):
    @override_settings(EKI_MEDIA_ID_ENABLED=False)
    def test_flag_off_no_persiste(self):
        self.assertIsNone(resolver_media_id('https://example.com/a.jpg'))
        self.assertEqual(MediaWA.objects.count(), 0)

    @override_settings(EKI_MEDIA_ID_ENABLED=True)
    @patch('core.canal.media_wa.subir_a_graph')
    @patch('core.canal.media_wa.requests.get')
    def test_reutiliza_por_sha256(self, mock_get, mock_subir):
        contenido = b'bytes-fijos'
        mock_get.return_value.content = contenido
        mock_get.return_value.headers = {'Content-Type': 'image/jpeg'}
        mock_get.return_value.raise_for_status = lambda: None
        mock_subir.return_value = 'mid-123'
        url = 'https://example.com/foto.jpg'
        mid1 = resolver_media_id(url)
        mid2 = resolver_media_id(url)
        self.assertEqual(mid1, 'mid-123')
        self.assertEqual(mid2, 'mid-123')
        mock_subir.assert_called_once()
        self.assertEqual(MediaWA.objects.count(), 1)
        self.assertEqual(MediaWA.objects.get().sha256, sha256_bytes(contenido))