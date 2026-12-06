"""Utilidades compartidas del export Excel de métricas admin."""
from django.utils import timezone as dj_tz


def _excel_safe(value):
    """openpyxl no soporta datetime con timezone."""
    if hasattr(value, "tzinfo") and getattr(value, "tzinfo", None) is not None:
        try:
            return dj_tz.localtime(value).replace(tzinfo=None)
        except Exception:
            return value.replace(tzinfo=None)
    return value