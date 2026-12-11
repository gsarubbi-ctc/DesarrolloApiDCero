"""Arranque: archivo de log por proceso y retención de procesos anteriores."""

import os
import time

from loguru import logger

from desarrollo_api_dcero.config import Settings
from desarrollo_api_dcero.logging_setup import configurar_logging


def test_log_se_crea_con_run_id(settings: Settings) -> None:
    configurar_logging(settings.log, run_id="abc12345")
    logger.info("hola")
    logger.remove()  # con enqueue=True, vacía la cola y cierra el archivo
    archivos = list(settings.log.carpeta.glob("*_abc12345.log"))
    assert len(archivos) == 1
    texto = archivos[0].read_text(encoding="utf-8")
    assert " | req=- | " in texto and "pid=" not in texto and "run=" not in texto


def test_log_retencion_borra_procesos_viejos(settings: Settings) -> None:
    carpeta = settings.log.carpeta
    carpeta.mkdir(parents=True)
    nombre = settings.log.nombre_archivo
    vieja = carpeta / f"{nombre}_2020-01-01_00-00-00_viejo123.log"
    reciente = carpeta / f"{nombre}_2026-01-01_00-00-00_nuevo123.log"
    ajeno = carpeta / "otro_sistema.log"
    for archivo in (vieja, reciente, ajeno):
        archivo.write_text("x", encoding="utf-8")
    hace_un_anio = time.time() - 365 * 24 * 3600
    os.utime(vieja, (hace_un_anio, hace_un_anio))
    os.utime(ajeno, (hace_un_anio, hace_un_anio))

    configurar_logging(settings.log, run_id="abc12345")  # retencion: "30 days"
    logger.remove()

    assert not vieja.exists()
    assert reciente.exists()
    assert ajeno.exists()  # solo toca los `<nombre_archivo>_*.log`
