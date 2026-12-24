"""eki Entrevistas: práctica de entrevista laboral.

El motor no toca el curso. WhatsApp entra por la lista de agentes
cuando el flag está prendido o el teléfono está en la lista de prueba.
"""
from core.entrevistas.sesion import abrir, sesion_nueva
from core.entrevistas.turno import turno

__all__ = ['abrir', 'sesion_nueva', 'turno']
