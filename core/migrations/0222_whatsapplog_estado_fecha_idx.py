"""Índice concurrente para el listado de Historial WhatsApp que filtra por estado.

Consulta (core/admin/whatsapplog_admin.py), camino de admin:

  WhatsappLogAdmin.list_filter incluye 'estado'.
  ordering = ('-fecha',) y get_queryset hace order_by('-fecha').
  CodigoTwilioWhatsappFilter con valor 'fallos':
      queryset.filter(estado__in=('UNDELIVERED', 'FAILED', 'ERROR'))

  WhatsappLog.objects.filter(
      estado__in=('UNDELIVERED', 'FAILED', 'ERROR'),
  ).order_by('-fecha')

  El filtro de la columna estado del mismo listado:
      WhatsappLog.objects.filter(estado=<valor>).order_by('-fecha')

La columna estado no tiene índice. core_wlog_estado_fec_idx (estado, fecha DESC)
es para ese filtro. No purga datos.
"""

from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class AddIndexConcurrentlySiPostgres(AddIndexConcurrently):
    """En SQLite (tests locales) no existe CONCURRENTLY: índice normal."""

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        if schema_editor.connection.vendor == 'postgresql':
            return super().database_forwards(app_label, schema_editor, from_state, to_state)
        return migrations.AddIndex.database_forwards(self, app_label, schema_editor, from_state, to_state)

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        if schema_editor.connection.vendor == 'postgresql':
            return super().database_backwards(app_label, schema_editor, from_state, to_state)
        return migrations.AddIndex.database_backwards(self, app_label, schema_editor, from_state, to_state)


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ('core', '0221_merge_p4_p7'),
    ]

    operations = [
        AddIndexConcurrentlySiPostgres(
            model_name='whatsapplog',
            index=models.Index(
                fields=['estado', '-fecha'],
                name='core_wlog_estado_fec_idx',
            ),
        ),
    ]
