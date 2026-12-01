"""Tareas Celery por dominio (R4). Nombres estables core.tasks.*."""
from __future__ import annotations

import logging

from celery import Task, shared_task
from redis.exceptions import LockError
from django.utils import timezone
from django.conf import settings

logger = logging.getLogger(__name__)

@shared_task(name='core.tasks.indexar_biblioteca_nat_por_id', bind=True, max_retries=2, default_retry_delay=120, time_limit=3600, soft_time_limit=3300)
def indexar_biblioteca_nat_por_id(self, item_id: int):
    """Indexa BibliotecaConocimiento (Nat Knowledge Hub) fuera del request HTTP."""
    from core.agentes.biblioteca_nat_service import indexar_item
    from core.models import BibliotecaConocimiento

    try:
        item = BibliotecaConocimiento.objects.get(pk=item_id)
    except BibliotecaConocimiento.DoesNotExist:
        logger.warning('[Celery][BibliotecaNat] ítem id=%s no existe', item_id)
        return {'error': 'not_found'}

    try:
        n = indexar_item(item)
        logger.info('[Celery][BibliotecaNat] Indexado id=%s -> %s chunks', item_id, n)
        return {'chunks': n, 'id': item_id}
    except Exception as exc:
        logger.exception('[Celery][BibliotecaNat] Error indexando id=%s', item_id)
        try:
            item.refresh_from_db()
            if item.estado_rag == 'pendiente':
                item.estado_rag = 'error'
                item.rag_error_detalle = str(exc)[:500]
                item.save(update_fields=['estado_rag', 'rag_error_detalle'])
        except Exception:
            logger.exception('[Celery][BibliotecaNat] no se pudo marcar error id=%s', item_id)
        raise self.retry(exc=exc)


@shared_task(name='core.tasks.indexar_documento_rag_por_id', bind=True, max_retries=2, default_retry_delay=120, time_limit=3600, soft_time_limit=3300)
def indexar_documento_rag_por_id(self, app_label: str, model_name: str, object_id: int):
    """
    Indexa un DocumentoRAG o DocumentoRAGComercial fuera del ciclo HTTP del admin.
    Evita 504 cuando el embedding / Chroma tarda más que nginx/ALB/gunicorn.
    """
    from django.apps import apps

    Model = apps.get_model(app_label, model_name)
    try:
        doc = Model.objects.get(pk=object_id)
    except Model.DoesNotExist:
        logger.warning("[Celery][RAG] Documento %s.%s id=%s no existe", app_label, model_name, object_id)
        return {"error": "not_found"}

    if not doc.archivo:
        logger.warning("[Celery][RAG] Documento id=%s sin archivo", object_id)
        return {"skipped": True}

    try:
        n = doc.indexar()
        logger.info("[Celery][RAG] Indexado %s.%s id=%s -> %s chunks", app_label, model_name, object_id, n)
        return {"chunks": n, "id": object_id}
    except Exception as exc:
        logger.exception("[Celery][RAG] Error indexando %s.%s id=%s", app_label, model_name, object_id)
        raise self.retry(exc=exc)


@shared_task(name='core.tasks.procesar_zip_rag_comercial', bind=True, max_retries=1, default_retry_delay=300, time_limit=3600, soft_time_limit=3300)
def procesar_zip_rag_comercial(
    self,
    storage_path: str,
    cliente_id,
    canal: str,
    tipo: str,
    descripcion: str,
    user_id,
):
    """
    Extrae un ZIP en el worker Celery y crea DocumentoRAGComercial por archivo válido.
    La indexación de cada doc se encola aparte (no en el request HTTP).
    """
    import os
    import shutil
    import tempfile
    import zipfile

    from django.contrib.auth import get_user_model
    from django.core.files.storage import default_storage

    from core.agentes.rag_comercial_archivos import (
        _extension_archivo_comercial_ok,
        _nombre_documento_desde_nombre_archivo,
        _nombre_rag_comercial_unico,
    )
    from core.models import Cliente, DocumentoRAGComercial

    User = get_user_model()
    user = User.objects.filter(pk=user_id).first() if user_id else None
    cliente = None
    if cliente_id:
        cliente = Cliente.objects.filter(pk=cliente_id).first()

    tmp_dir = tempfile.mkdtemp(prefix="eki_rag_zip_")
    creados = 0
    omitidos = 0
    try:
        with default_storage.open(storage_path, "rb") as src:
            zip_path = os.path.join(tmp_dir, "upload.zip")
            with open(zip_path, "wb") as out:
                shutil.copyfileobj(src, out)

        with zipfile.ZipFile(zip_path, "r") as zf:
            members = [
                m
                for m in zf.namelist()
                if m and not m.endswith("/") and not m.startswith("__MACOSX")
            ]
            if len(members) > 100:
                logger.warning("[Celery][RAG ZIP] ZIP con %s archivos; se procesan solo 100", len(members))
                members = members[:100]

            for member in members:
                base_name = os.path.basename(member)
                if not _extension_archivo_comercial_ok(base_name):
                    omitidos += 1
                    continue
                try:
                    zf.extract(member, tmp_dir)
                except Exception as exc:
                    logger.warning("[Celery][RAG ZIP] No se extrajo %s: %s", member, exc)
                    omitidos += 1
                    continue
                local_path = os.path.join(tmp_dir, member)
                if not os.path.isfile(local_path):
                    omitidos += 1
                    continue
                nombre = _nombre_rag_comercial_unico(
                    cliente,
                    canal,
                    _nombre_documento_desde_nombre_archivo(base_name),
                )
                with open(local_path, "rb") as fh:
                    from django.core.files import File

                    doc = DocumentoRAGComercial(
                        cliente=cliente,
                        canal=canal,
                        nombre=nombre,
                        tipo=tipo,
                        descripcion=descripcion,
                        subido_por=user,
                        estado="pendiente",
                    )
                    doc.archivo.save(base_name, File(fh), save=True)
                indexar_documento_rag_por_id.apply_async(
                    ("core", "DocumentoRAGComercial", doc.pk),
                    countdown=min(creados * 12, 540),
                )
                creados += 1
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        try:
            default_storage.delete(storage_path)
        except Exception:
            logger.exception('[Celery][RAG ZIP] no se pudo borrar storage=%s', storage_path)

    logger.info(
        "[Celery][RAG ZIP] Listo: %s documentos, %s omitidos (storage=%s)",
        creados,
        omitidos,
        storage_path,
    )
    return {"creados": creados, "omitidos": omitidos}

