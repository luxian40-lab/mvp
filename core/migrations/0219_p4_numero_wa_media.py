# Generated manually for P4-full (NumeroWAEstado + MediaWA).

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0218_consulta_agregado_territorial_iq_rural'),
    ]

    operations = [
        migrations.CreateModel(
            name='NumeroWAEstado',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('phone_id', models.CharField(db_index=True, max_length=64, unique=True)),
                ('calidad', models.CharField(blank=True, default='', max_length=16)),
                ('tier', models.CharField(blank=True, default='', max_length=64)),
                ('leido_en', models.DateTimeField(db_index=True)),
            ],
            options={
                'verbose_name': 'Estado de número WA',
                'verbose_name_plural': 'Estados de números WA',
            },
        ),
        migrations.CreateModel(
            name='MediaWA',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('url_origen', models.URLField(max_length=2000)),
                ('sha256', models.CharField(db_index=True, max_length=64)),
                ('media_id', models.CharField(max_length=128)),
                ('phone_id', models.CharField(db_index=True, max_length=64)),
                ('subido_en', models.DateTimeField(auto_now_add=True, db_index=True)),
            ],
            options={
                'verbose_name': 'Media WA (Graph)',
                'verbose_name_plural': 'Media WA (Graph)',
            },
        ),
        migrations.AddConstraint(
            model_name='mediawa',
            constraint=models.UniqueConstraint(fields=('sha256', 'phone_id'), name='media_wa_sha_phone_unique'),
        ),
    ]