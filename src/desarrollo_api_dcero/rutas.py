"""Resolución de la raíz del proyecto, sin depender del directorio de arranque."""

import sys
from pathlib import Path


def raiz_proyecto() -> Path:
    """Devuelve la raíz: la carpeta del ejecutable si está empaquetado, o la del repo.

    En un checkout (instalado con `pip install -e`), este archivo vive en
    `<raíz>/src/<paquete>/rutas.py`.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def resolver(ruta: Path) -> Path:
    """Devuelve `ruta` absoluta: si es relativa, la toma desde la raíz del proyecto."""
    return ruta if ruta.is_absolute() else raiz_proyecto() / ruta
