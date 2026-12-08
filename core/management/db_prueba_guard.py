"""Rechaza management commands destructivos o de volumen fuera de Postgres local de prueba."""

from django.conf import settings
from django.core.management.base import CommandError
from django.db import connection


def asegurar_base_prueba_para_volumen() -> None:
    """Solo bases locales cuyo nombre contiene «test» (EXPLAIN / semilla de volumen)."""
    cfg = settings.DATABASES.get('default') or {}
    name = (cfg.get('NAME') or '').lower()
    host = (cfg.get('HOST') or '').strip().lower()
    if 'test' not in name:
        raise CommandError(
            f'Rechazado: DATABASE NAME debe contener "test" (actual: {cfg.get("NAME")!r}).'
        )
    if host not in ('', 'localhost', '127.0.0.1'):
        raise CommandError(
            f'Rechazado: HOST debe ser localhost (actual: {cfg.get("HOST")!r}).'
        )
    if connection.vendor != 'postgresql':
        raise CommandError('Rechazado: se requiere PostgreSQL.')