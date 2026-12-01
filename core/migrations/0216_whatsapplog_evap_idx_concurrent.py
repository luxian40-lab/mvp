"""Índices compuestos P7 (bloque 7b): CONCURRENTLY en Postgres; atomic=False obligatorio."""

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
        ('core', '0215_plantilla_meta_unica_por_waba'),
    ]

    operations = [
        AddIndexConcurrentlySiPostgres(
            model_name='whatsapplog',
            index=models.Index(
                fields=['estudiante', 'agente_usado', 'fecha'],
                name='core_wlog_est_ag_fec_idx',
            ),
        ),
        AddIndexConcurrentlySiPostgres(
            model_name='estudianteeventoaprendizaje',
            index=models.Index(
                fields=['estudiante', 'tipo', 'created_at'],
                name='core_evap_est_tip_crt_idx',
            ),
        ),
    ]