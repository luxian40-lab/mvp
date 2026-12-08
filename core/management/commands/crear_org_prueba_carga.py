"""Crea organización y estudiantes ficticios para ensayo de carga."""
from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction

from core.carga.sintetica import MARCADOR_NOTAS, NIT_ORG_CARGA, SLUG_ORG_CARGA
from core.models import Cliente, Estudiante


class Command(BaseCommand):
    help = 'Crea org carga-sintetica con N estudiantes y teléfonos ficticios.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--estudiantes',
            type=int,
            default=200,
            help='Cantidad de estudiantes sintéticos a crear',
        )
        parser.add_argument(
            '--prefijo',
            type=str,
            default='57399',
            help='Prefijo E.164 para teléfonos ficticios (solo dígitos)',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        n = max(int(options['estudiantes'] or 200), 1)
        prefijo = ''.join(ch for ch in str(options['prefijo'] or '57399') if ch.isdigit())
        cliente, _ = Cliente.objects.get_or_create(
            nit=NIT_ORG_CARGA,
            defaults={
                'nombre': f'Carga sintética ({SLUG_ORG_CARGA})',
                'contacto_principal': 'Ops eki',
                'email': 'carga@eki.local',
                'telefono': f'{prefijo}0000000',
                'activo': True,
                'notas_internas': MARCADOR_NOTAS,
            },
        )
        if MARCADOR_NOTAS not in (cliente.notas_internas or ''):
            cliente.notas_internas = ((cliente.notas_internas or '').strip() + '\n' + MARCADOR_NOTAS).strip()
            cliente.save(update_fields=['notas_internas'])

        creados = 0
        for i in range(1, n + 1):
            tel = f'{prefijo}{i:07d}'[-15:]
            cedula = f'888{i:08d}'[-15:]
            _, hecho = Estudiante.objects.get_or_create(
                cedula=cedula,
                defaults={
                    'nombre': f'Sintético {i}',
                    'telefono': tel,
                    'cliente': cliente,
                    'activo': True,
                },
            )
            if hecho:
                creados += 1
        self.stdout.write(
            self.style.SUCCESS(
                f'Org {SLUG_ORG_CARGA} (id={cliente.pk}): {creados} estudiantes nuevos de {n} solicitados.'
            )
        )