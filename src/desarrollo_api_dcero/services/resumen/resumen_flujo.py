"""Flujo del resumen: parámetros primero, catálogo de reportes después."""

from desarrollo_api_dcero.api.schemas import Resumen
from desarrollo_api_dcero.db.sesion import Ejecutor
from desarrollo_api_dcero.services.integraciones.reportsmodule import ReportsModule
from desarrollo_api_dcero.services.resumen.resumen_operaciones import (
    contar_parametros_habilitados,
    contar_reportes_habilitados,
)


async def obtener_resumen(bd: Ejecutor, reportsmodule: ReportsModule) -> Resumen:
    """Arma el resumen con los datos del momento, sin caché.

    Si fallan los parámetros no se consulta ReportsModule; si falla el catálogo
    no se informa ninguna cantidad.

    Raises:
        ErrorApp: PARAMETROS_NO_DISPONIBLES (500/-2), 502/-1 o 504/-1.
    """
    parametros = await contar_parametros_habilitados(bd)
    reportes = await contar_reportes_habilitados(reportsmodule)
    return Resumen(parametros_habilitados=parametros, reportes_habilitados=reportes)
