"""Inventario de alumnos trabados por causa y línea Meta (corte T0). Solo lectura.

Uso:
    python manage.py inventario_trabados
    python manage.py inventario_trabados --json
    python manage.py inventario_trabados --cliente-id 3

No imprime teléfonos ni ids de alumno: solo conteos.
"""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand

from core.trabados.inventario import CAUSAS, SIN_LINEA, inventario_trabados


class Command(BaseCommand):
    help = 'Cuenta alumnos trabados por causa y línea Meta. Solo lectura, sin teléfonos.'

    def add_arguments(self, parser):
        parser.add_argument('--json', action='store_true', help='Imprimir JSON.')
        parser.add_argument(
            '--cliente-id', type=int, default=None, help='Limitar a un Cliente.',
        )

    def handle(self, *args, **options):
        resultado = inventario_trabados(cliente_id=options['cliente_id'])
        if options['json']:
            self.stdout.write(json.dumps(resultado, ensure_ascii=False, indent=2))
            return
        self._imprimir_tabla(resultado)

    def _imprimir_tabla(self, r):
        lineas = sorted(
            set(r['total_por_linea']) | {SIN_LINEA}
            | {ln for c in r['por_causa'].values() for ln in c},
        )
        self.stdout.write(f"Candidatos (progreso abierto o habeas): {r['candidatos']}")
        self.stdout.write(f"Con causa: {r['alumnos_con_causa']}  Sin causa: {r['alumnos_sin_causa']}")
        self.stdout.write('')
        cab = f"{'causa':<24}" + ''.join(f'{ln:>18}' for ln in lineas)
        self.stdout.write(cab)
        self.stdout.write('-' * len(cab))
        for causa in CAUSAS:
            fila = r['por_causa'][causa]
            self.stdout.write(
                f'{causa:<24}' + ''.join(f"{fila.get(ln, 0):>18}" for ln in lineas),
            )
        self.stdout.write('-' * len(cab))
        self.stdout.write(
            f"{'total por línea':<24}"
            + ''.join(f"{r['total_por_linea'].get(ln, 0):>18}" for ln in lineas),
        )
        self.stdout.write(
            f"{'sin causa':<24}"
            + ''.join(f"{r['sin_causa_por_linea'].get(ln, 0):>18}" for ln in lineas),
        )
