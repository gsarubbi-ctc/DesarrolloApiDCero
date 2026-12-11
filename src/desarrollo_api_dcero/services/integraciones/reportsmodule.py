"""Adaptador de ReportsModule (ver docs/CONTRACTS.md, Contratos externos)."""

import time
from dataclasses import dataclass

import httpx
from loguru import logger

from desarrollo_api_dcero.errores import CodigoError, ErrorApp

_RUTA_CATALOGO = "/api/Reportes_Unificados"


@dataclass(frozen=True)
class ReporteCatalogo:
    """Una aparición de un reporte en el catálogo."""

    accion_id: int
    habilitado: bool


class ReportsModule:
    """Cliente de ReportsModule. Recibe el `httpx.AsyncClient` del lifespan."""

    def __init__(self, cliente: httpx.AsyncClient) -> None:
        self._cliente = cliente

    async def obtener_catalogo(self) -> list[ReporteCatalogo]:
        """Devuelve todas las apariciones del catálogo, sin deduplicar.

        Raises:
            ErrorApp: CATALOGO_REPORTES_SIN_RESPUESTA si vence el timeout;
                CATALOGO_REPORTES_NO_DISPONIBLE ante cualquier otra falla.
        """
        inicio = time.perf_counter()
        try:
            respuesta = await self._cliente.get(_RUTA_CATALOGO)
        except httpx.TimeoutException as exc:
            logger.warning("reportsmodule obtener_catalogo timeout")
            raise ErrorApp(CodigoError.CATALOGO_REPORTES_SIN_RESPUESTA) from exc
        except httpx.HTTPError as exc:
            logger.warning(
                "reportsmodule obtener_catalogo falló: {}", type(exc).__name__
            )
            raise ErrorApp(CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE) from exc
        logger.debug(
            "reportsmodule obtener_catalogo status={} duration_ms={:.0f}",
            respuesta.status_code,
            (time.perf_counter() - inicio) * 1000,
        )
        if not 200 <= respuesta.status_code < 300:
            return self._rechazar(f"status HTTP {respuesta.status_code}")
        return self._interpretar(respuesta)

    def _interpretar(self, respuesta: httpx.Response) -> list[ReporteCatalogo]:
        """Valida el cuerpo y arma la lista; toda anomalía es 502/-1."""
        try:
            cuerpo = respuesta.json()
        except ValueError:
            return self._rechazar("cuerpo no es JSON")
        if not isinstance(cuerpo, dict):
            return self._rechazar("cuerpo no es un objeto")
        codigo = cuerpo.get("ResponseCode")
        if not _es_entero(codigo):
            return self._rechazar("sin ResponseCode válido")
        if codigo != 0:
            return self._rechazar(f"ResponseCode {codigo}")
        reportes = cuerpo.get("reports")
        if not isinstance(reportes, list):
            return self._rechazar("sin listado de reportes")
        catalogo: list[ReporteCatalogo] = []
        for reporte in reportes:
            if not isinstance(reporte, dict) or not _es_entero(reporte.get("accionID")):
                return self._rechazar("reporte sin accionID válido")
            enabled = reporte.get("enabled", 1)
            if not _es_entero(enabled) or enabled not in (0, 1):
                return self._rechazar("reporte con enabled inválido")
            catalogo.append(ReporteCatalogo(reporte["accionID"], enabled == 1))
        return catalogo

    @staticmethod
    def _rechazar(motivo: str) -> list[ReporteCatalogo]:
        """Loguea el motivo (sin el mensaje del proveedor) y lanza 502/-1."""
        logger.warning("reportsmodule obtener_catalogo rechazado: {}", motivo)
        raise ErrorApp(CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE)


def _es_entero(valor: object) -> bool:
    """True para un int que no sea bool."""
    return isinstance(valor, int) and not isinstance(valor, bool)
