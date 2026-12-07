"""Índices P7 restantes: WhatsappLog (canal, tipo, fecha) y EnvioCampanaMeta (campana, estado)."""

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
        ('core', '0218_consulta_agregado_territorial_iq_rural'),
    ]

    operations = [
        AddIndexConcurrentlySiPostgres(
            model_name='whatsapplog',
            index=models.Index(
                fields=['canal', 'tipo', 'fecha'],
                name='core_wlog_canal_tipo_fec',
            ),
        ),
        AddIndexConcurrentlySiPostgres(
            model_name='enviocampanameta',
            index=models.Index(
                fields=['campana', 'estado'],
                name='core_envmeta_camp_est',
            ),
        ),
    ]