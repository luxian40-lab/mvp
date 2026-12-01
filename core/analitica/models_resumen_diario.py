"""Resumen diario por cliente y curso (P7). Los paneles leen esto en el slice 2."""

from decimal import Decimal

from django.db import models


class ResumenDiarioCurso(models.Model):
    fecha = models.DateField(db_index=True)
    cliente = models.ForeignKey(
        'core.Cliente',
        on_delete=models.CASCADE,
        related_name='resumenes_diarios',
    )
    curso = models.ForeignKey(
        'core.Curso',
        on_delete=models.CASCADE,
        related_name='resumenes_diarios',
    )
    inscritos = models.PositiveIntegerField(default=0)
    onboarding = models.PositiveIntegerField(default=0)
    empezaron = models.PositiveIntegerField(default=0)
    activos_7d = models.PositiveIntegerField(default=0)
    activos_30d = models.PositiveIntegerField(default=0)
    listos_dia = models.PositiveIntegerField(default=0)
    mensajes_entrantes = models.PositiveIntegerField(default=0)
    mensajes_salientes = models.PositiveIntegerField(default=0)
    completados_por_modulo = models.JSONField(default=dict)
    certificados = models.PositiveIntegerField(default=0)
    fallos_wa_por_codigo = models.JSONField(default=dict)
    media_fallida = models.PositiveIntegerField(default=0)
    llm_costo_usd = models.DecimalField(max_digits=12, decimal_places=6, default=Decimal('0'))
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['fecha', 'cliente', 'curso'],
                name='resumen_diario_fecha_cliente_curso',
            ),
        ]
        indexes = [
            models.Index(fields=['cliente', 'fecha'], name='resumen_cli_fecha'),
            models.Index(fields=['curso', 'fecha'], name='resumen_curso_fecha'),
        ]
        verbose_name = 'Resumen diario de curso'
        verbose_name_plural = 'Resúmenes diarios de curso'

    def __str__(self):
        return f'{self.fecha} · {self.cliente_id} · {self.curso_id}'