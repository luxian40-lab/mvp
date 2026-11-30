"""Reexport R2.3: la ruta canónica del menú sandbox es ``core.sandbox_menu``.

Conserva el import ``core.conversacion.sandbox_menu`` para callers/tests viejos
sin duplicar ``resolver_ruta_sandbox`` ni el resto del menú.
"""
from __future__ import annotations

import importlib as _importlib

_impl = _importlib.import_module('core.sandbox_menu')


def __getattr__(name: str):
    return getattr(_impl, name)


def __dir__():
    return sorted(set(globals()) | set(dir(_impl)))
