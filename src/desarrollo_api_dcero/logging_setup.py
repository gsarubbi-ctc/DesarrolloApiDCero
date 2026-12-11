"""Configuración de Loguru: único punto donde se agregan o quitan sinks."""

import sys
import uuid

from loguru import logger

from desarrollo_api_dcero.config import LogSettings

FORMATO = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | req={extra[request_id]} | "
    "{name}:{function} - {message}"
)


def nuevo_run_id() -> str:
    """Devuelve un identificador corto para el proceso."""
    return uuid.uuid4().hex[:8]


def configurar_logging(log: LogSettings, run_id: str) -> None:
    """Configura Loguru para el proceso: archivo propio, extras por defecto, consola.

    Args:
        log: sección `log` de los settings.
        run_id: identificador del proceso (ver `nuevo_run_id`); va en el nombre
            del archivo.
    """
    logger.remove()
    # Valores por defecto: un log emitido fuera de contexto no rompe el formato.
    logger.configure(extra={"request_id": "-"})
    log.carpeta.mkdir(parents=True, exist_ok=True)
    _aplicar_retencion(log)
    logger.add(
        log.carpeta / f"{log.nombre_archivo}_{{time:YYYY-MM-DD_HH-mm-ss}}_{run_id}.log",
        level=log.nivel,
        format=FORMATO,
        rotation=log.rotacion,
        retention=log.retencion,
        enqueue=True,
        encoding="utf-8",
    )
    logger.add(sys.stderr, level=log.nivel, format=FORMATO)


def _aplicar_retencion(log: LogSettings) -> None:
    """Borra archivos de procesos anteriores según `log.retencion`.

    La retención del sink del proceso solo ve los archivos con su run_id; este
    sink vacío (no crea archivo) cubre `<nombre_archivo>_*.log` al cerrarse.
    Depende de comportamiento interno de Loguru (probado con 0.7.3):
    `test_log_creacion.py` avisa si se rompe al actualizar.
    """
    sink_id = logger.add(
        log.carpeta / f"{log.nombre_archivo}_{{time}}.log",
        retention=log.retencion,
        delay=True,
    )
    logger.remove(sink_id)
