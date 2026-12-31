"""Cobertura territorial por organización. Solo lectura y sin datos personales."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = 'Personas activas con municipio reconocido por organización y municipios que llegan al mínimo k.'

    def add_arguments(self, parser):
        parser.add_argument('--dias', type=int, default=30)
        parser.add_argument('--cliente-id', type=int, default=None)

    def handle(self, *args, **options):
        from core.analitica.agregado_territorial import iq_rural_k
        from core.models import Estudiante, EstudianteEventoAprendizaje
        from core.territorio.divipola import resolver_territory_id

        k = iq_rural_k()
        dias = max(1, options['dias'])
        desde = timezone.now() - timedelta(days=dias)
        activos = (
            EstudianteEventoAprendizaje.objects.filter(created_at__gte=desde)
            .values('estudiante_id')
        )
        qs = Estudiante.objects.filter(pk__in=activos)
        if options['cliente_id']:
            qs = qs.filter(cliente_id=options['cliente_id'])

        orgs: dict = defaultdict(Counter)
        municipios: Counter = Counter()
        for org, mun, dep, tid in qs.values_list('cliente_id', 'municipio', 'departamento', 'territory_id'):
            fila = orgs[org]
            fila['activas'] += 1
            mun = (mun or '').strip()
            codigo = (tid or '').strip() or resolver_territory_id(mun, dep or '')
            if codigo:
                fila['con_codigo'] += 1
                municipios[codigo] += 1
            elif mun:
                fila['sin_reconocer'] += 1
            else:
                fila['sin_municipio'] += 1

        self.stdout.write(f'Cobertura territorial, últimos {dias} días (k={k})')
        self.stdout.write('org | activas | con_codigo | sin_reconocer | sin_municipio')
        for org, f in sorted(orgs.items(), key=lambda kv: -kv[1]['activas']):
            self.stdout.write(
                f"{org or '-'} | {f['activas']} | {f['con_codigo']} | {f['sin_reconocer']} | {f['sin_municipio']}"
            )
        deptos: Counter = Counter()
        for codigo, n in municipios.items():
            deptos[codigo[:2]] += n
        self.stdout.write(
            f'Municipios: {len(municipios)} | con k o más: {sum(n >= k for n in municipios.values())} | '
            f'departamentos con k o más: {sum(n >= k for n in deptos.values())}'
        )
        from django.conf import settings

        if getattr(settings, 'DATA_LAKE_PSEUDO_SALT', 'eki-lake-v0') in ('', 'eki-lake-v0'):
            self.stdout.write('Aviso: DATA_LAKE_PSEUDO_SALT usa el valor por defecto del repositorio.')
