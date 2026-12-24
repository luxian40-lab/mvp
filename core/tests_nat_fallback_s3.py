"""Fallback documental de Nat cuando el archivo vive en S3 y no tiene .path."""
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.test import TestCase

from core.bot_comercial.fallback import _contexto_fallback_desde_documentos
from core.models import DocumentoRAGComercial


class NatFallbackS3Tests(TestCase):
    def test_path_s3_usa_temporal_y_arma_contexto(self):
        doc = DocumentoRAGComercial(
            nombre='manual_suelo_s3',
            tipo='informe_tecnico',
            estado='indexado',
        )
        doc.archivo.save(
            'manual_suelo.txt',
            ContentFile('El suelo franco retiene humedad y pide drenaje suave.'.encode('utf-8')),
            save=True,
        )
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.txt')
        tmp.write('El suelo franco retiene humedad y pide drenaje suave.'.encode('utf-8'))
        tmp.close()

        with patch.object(
            DocumentoRAGComercial,
            '_descargar_temp',
            return_value=tmp.name,
        ) as mock_dl, patch.object(
            type(doc.archivo),
            'path',
            property(lambda self: (_ for _ in ()).throw(
                NotImplementedError("This backend doesn't support absolute paths.")
            )),
        ):
            ctx = _contexto_fallback_desde_documentos(
                cliente_ids=[],
                pregunta='como manejo el suelo franco',
                max_chars=1800,
                max_docs=1,
            )

        self.assertIn('suelo franco', ctx.lower())
        mock_dl.assert_called()
        self.assertFalse(Path(tmp.name).exists(), 'debe borrar el temporal')
