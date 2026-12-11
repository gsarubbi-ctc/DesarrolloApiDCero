"""Operaciones del resumen: una por fuente de datos."""

from loguru import logger
from mssql_python import Connection

from desarrollo_api_dcero.db.sesion import Ejecutor
from desarrollo_api_dcero.errores import CodigoError, ErrorApp
from desarrollo_api_dcero.services.integraciones.reportsmodule import ReportsModule


def _contar_habilitados(conexion: Connection) -> int:
    """Ejecuta dbo.ParameterList y cuenta las filas con `enabled` verdadero."""
    cursor = conexion.cursor()
    try:
        cursor.execute("EXEC dbo.ParameterList")
        return sum(1 for fila in cursor.fetchall() if fila.enabled)
    finally:
        cursor.close()


async def contar_parametros_habilitados(bd: Ejecutor) -> int:
    """Cuenta los parámetros con `enabled` verdadero (NULL y 0 no cuentan).

    Raises:
        ErrorApp: PARAMETROS_NO_DISPONIBLES ante cualquier error del driver o
            timeout de la base.
    """
    try:
        return await bd.ejecutar(_contar_habilitados)
    except Exception as exc:
        # Tipo y mensaje de la excepción; la cadena de conexión no viaja en ella.
        logger.error("dbo.ParameterList falló: {}: {}", type(exc).__name__, exc)
        raise ErrorApp(CodigoError.PARAMETROS_NO_DISPONIBLES) from exc


async def contar_reportes_habilitados(reportsmodule: ReportsModule) -> int:
    """Cuenta los reportes (por accion_id) con alguna aparición habilitada.

    Raises:
        ErrorApp: 502/-1 o 504/-1, propagados desde `ReportsModule`.
    """
    catalogo = await reportsmodule.obtener_catalogo()
    return len({r.accion_id for r in catalogo if r.habilitado})
