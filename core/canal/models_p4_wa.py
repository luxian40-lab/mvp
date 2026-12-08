"""Modelos P4-full: calidad de línea Meta y caché de media_id."""
from __future__ import annotations

from django.db import models


class NumeroWAEstado(models.Model):
    """Última lectura de calidad y tier de un phone id (Graph Cloud API)."""

    phone_id = models.CharField(max_length=64, unique=True, db_index=True)
    calidad = models.CharField(max_length=16, blank=True, default='')
    tier = models.CharField(max_length=64, blank=True, default='')
    leido_en = models.DateTimeField(db_index=True)

    class Meta:
        verbose_name = 'Estado de número WA'
        verbose_name_plural = 'Estados de números WA'

    def __str__(self):
        return f'{self.phone_id} {self.calidad or "?"}/{self.tier or "?"}'


class MediaWA(models.Model):
    """Media subida a Graph; se reutiliza por sha256 y phone id."""

    url_origen = models.URLField(max_length=2000)
    sha256 = models.CharField(max_length=64, db_index=True)
    media_id = models.CharField(max_length=128)
    phone_id = models.CharField(max_length=64, db_index=True)
    subido_en = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = 'Media WA (Graph)'
        verbose_name_plural = 'Media WA (Graph)'
        constraints = [
            models.UniqueConstraint(
                fields=('sha256', 'phone_id'),
                name='media_wa_sha_phone_unique',
            ),
        ]

    def __str__(self):
        return f'{self.sha256[:12]}… → {self.media_id}'