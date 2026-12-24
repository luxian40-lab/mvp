"""Prueba local de eki Entrevistas. No envía WhatsApp ni toca producción."""

from django.core.management.base import BaseCommand

from core.entrevistas.banco import DEMO
from core.entrevistas.sesion import abrir
from core.entrevistas.turno import turno


class Command(BaseCommand):
    help = 'Chat local con eki Entrevistas. --demo recorre un guion. --llm usa OpenAI si hay clave.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--demo',
            action='store_true',
            help='Recorre un guion de ejemplo y muestra toda la entrevista.',
        )
        parser.add_argument(
            '--llm',
            action='store_true',
            help='Usa el modelo para decidir si una respuesta es muy general.',
        )

    def handle(self, *args, **options):
        juzgar = _juzgar(options.get('llm')) if options.get('llm') else None
        if options.get('demo'):
            self._demo(juzgar)
            return
        self._interactivo(juzgar)

    def _demo(self, juzgar):
        sesion, msg = abrir()
        self.stdout.write(self.style.SUCCESS('\n--- eki ---\n'))
        self.stdout.write(msg + '\n')
        for linea in DEMO:
            self.stdout.write(self.style.WARNING('\n--- usted ---\n'))
            self.stdout.write(linea + '\n')
            sesion, msg = turno(sesion, linea, juzgar=juzgar)
            self.stdout.write(self.style.SUCCESS('\n--- eki ---\n'))
            self.stdout.write(msg + '\n')
            if sesion.get('momento') == 'fin':
                break

    def _interactivo(self, juzgar):
        sesion, msg = abrir()
        self.stdout.write('eki Entrevistas (solo local). Escriba salir para terminar.\n')
        self.stdout.write(msg + '\n')
        while sesion.get('momento') != 'fin':
            try:
                linea = input('usted> ').strip()
            except EOFError:
                break
            sesion, msg = turno(sesion, linea, juzgar=juzgar)
            self.stdout.write('\n' + msg + '\n')


def _juzgar(usar):
    if not usar:
        return None
    from core.entrevistas.llm import cliente_openai, juzgar_con_modelo

    client = cliente_openai()
    if client is None:
        return None

    def _fn(pregunta, respuesta, ficha):
        return juzgar_con_modelo(pregunta, respuesta, ficha, client)

    return _fn
