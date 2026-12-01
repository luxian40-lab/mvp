"""Compara ResumenDiarioCurso guardado vs cálculo en vivo."""
from datetime import datetime

from django.core.management.base import BaseCommand, CommandError

from core.analitica.resumen_diario_service import comparar_resumen_con_vivo


class Command(BaseCommand):
    help = 'Diff resumen vs vivo (--cliente ID --fecha YYYY-MM-DD).'

    def add_arguments(self, parser):
        parser.add_argument('--cliente', type=int, required=True)
        parser.add_argument('--fecha', type=str, required=True)

    def handle(self, *args, **options):
        try:
            fecha = datetime.strptime(options['fecha'].strip()[:10], '%Y-%m-%d').date()
        except ValueError as exc:
            raise CommandError('fecha inválida (use YYYY-MM-DD)') from exc

        diffs = comparar_resumen_con_vivo(options['cliente'], fecha)
        if not diffs:
            self.stdout.write(self.style.SUCCESS('OK: sin diferencias'))
            return
        for d in diffs:
            self.stdout.write(
                f"curso={d['curso_id']} campo={d['campo']} resumen={d['resumen']!r} vivo={d['vivo']!r}"
            )
        raise CommandError(f'{len(diffs)} diferencia(s)')