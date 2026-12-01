"""Auditoría de consultas a agregados territoriales (IQ Rural calibración).

Separado de ``models_audit.AuditLog`` (certificados).
"""

from django.contrib.auth.models import User
from django.db import models


class ConsultaAgregadoTerritorial(models.Model):
    """Registro mínimo: quién consultó un agregado y con qué territorio."""

    usuario = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    admin_ident = models.CharField(
        max_length=64,
        blank=True,
        default='',
        help_text='Identificador admin si no hay User (ej. staff id textual).',
    )
    territory_id_solicitado = models.CharField(max_length=32, db_index=True)
    territory_id_agregado = models.CharField(max_length=32, blank=True, default='')
    nivel = models.CharField(max_length=20, blank=True, default='')
    ventana_horas = models.PositiveIntegerField(default=0)
    estado_resultado = models.CharField(max_length=40, db_index=True)
    consultado_en = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = 'Consulta agregado territorial'
        verbose_name_plural = 'Consultas agregados territoriales'
        ordering = ['-consultado_en']
        indexes = [
            models.Index(fields=['territory_id_solicitado', '-consultado_en']),
        ]

    def __str__(self):
        who = self.usuario_id or self.admin_ident or 'sistema'
        return f'consulta {self.territory_id_solicitado} por {who}'