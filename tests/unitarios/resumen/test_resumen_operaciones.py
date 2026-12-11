"""Operaciones del resumen, con conexión y catálogo simulados."""

from collections.abc import Callable
from typing import Any, NamedTuple, cast

import pytest
from loguru import logger
from mssql_python import Connection

from desarrollo_api_dcero.errores import CodigoError, ErrorApp
from desarrollo_api_dcero.services.integraciones.reportsmodule import (
    ReporteCatalogo,
    ReportsModule,
)
from desarrollo_api_dcero.services.resumen.resumen_operaciones import (
    contar_parametros_habilitados,
    contar_reportes_habilitados,
)


class Fila(NamedTuple):
    nombre: str
    valor: str
    enabled: bool | int | None


class _Cursor:
    def __init__(self, filas: list[Fila], conexion: _Conexion) -> None:
        self._filas = filas
        self._conexion = conexion

    def execute(self, sql: str, *parametros: Any) -> None:
        self._conexion.ejecutadas.append((sql, parametros))
        if self._conexion.error is not None:
            raise self._conexion.error

    def fetchall(self) -> list[Fila]:
        return self._filas

    def close(self) -> None:
        self._conexion.cursores_cerrados += 1


class _Conexion:
    def __init__(self, filas: list[Fila], error: Exception | None = None) -> None:
        self._filas = filas
        self.error = error
        self.ejecutadas: list[tuple[str, tuple[Any, ...]]] = []
        self.cursores_cerrados = 0

    def cursor(self) -> _Cursor:
        return _Cursor(self._filas, self)


class _Bd:
    """Ejecutor que corre la función contra una conexión falsa."""

    def __init__(self, conexion: _Conexion) -> None:
        self.conexion = conexion

    async def ejecutar[T](self, funcion: Callable[[Connection], T]) -> T:
        return funcion(cast(Connection, self.conexion))


class _Catalogo:
    def __init__(self, catalogo: list[ReporteCatalogo] | ErrorApp) -> None:
        self._catalogo = catalogo
        self.llamadas = 0

    async def obtener_catalogo(self) -> list[ReporteCatalogo]:
        self.llamadas += 1
        if isinstance(self._catalogo, ErrorApp):
            raise self._catalogo
        return self._catalogo


def _rm(catalogo: list[ReporteCatalogo] | ErrorApp) -> ReportsModule:
    return cast(ReportsModule, _Catalogo(catalogo))


@pytest.mark.anyio
async def test_parametros_cuenta_solo_enabled_verdadero() -> None:
    filas = [
        Fila("a", "1", True),
        Fila("b", "2", 1),
        Fila("c", "3", False),
        Fila("d", "4", 0),
        Fila("e", "5", None),
    ]
    assert await contar_parametros_habilitados(_Bd(_Conexion(filas))) == 2


@pytest.mark.anyio
async def test_parametros_llama_exec_sin_parametros_y_cierra_el_cursor() -> None:
    conexion = _Conexion([])
    assert await contar_parametros_habilitados(_Bd(conexion)) == 0
    assert conexion.ejecutadas == [("EXEC dbo.ParameterList", ())]
    assert conexion.cursores_cerrados == 1


@pytest.mark.anyio
@pytest.mark.parametrize("error", [RuntimeError("driver"), TimeoutError("tiempo")])
async def test_parametros_error_o_timeout_es_500_menos_2(error: Exception) -> None:
    with pytest.raises(ErrorApp) as exc:
        await contar_parametros_habilitados(_Bd(_Conexion([], error)))
    assert exc.value.error is CodigoError.PARAMETROS_NO_DISPONIBLES


@pytest.mark.anyio
async def test_reportes_sin_marca_cuenta_como_habilitado() -> None:
    # El adaptador ya traduce "sin enabled" a habilitado=True.
    assert await contar_reportes_habilitados(_rm([ReporteCatalogo(1, True)])) == 1


@pytest.mark.anyio
async def test_reportes_repetidos_cuentan_una_vez_si_alguno_esta_habilitado() -> None:
    catalogo = [
        ReporteCatalogo(1, False),
        ReporteCatalogo(1, True),
        ReporteCatalogo(1, True),
        ReporteCatalogo(2, False),
        ReporteCatalogo(2, False),
        ReporteCatalogo(3, True),
    ]
    assert await contar_reportes_habilitados(_rm(catalogo)) == 2


@pytest.mark.anyio
async def test_reportes_catalogo_vacio_es_cero() -> None:
    assert await contar_reportes_habilitados(_rm([])) == 0


@pytest.mark.anyio
async def test_reportes_propaga_el_error_del_catalogo() -> None:
    error = ErrorApp(CodigoError.CATALOGO_REPORTES_SIN_RESPUESTA)
    with pytest.raises(ErrorApp) as exc:
        await contar_reportes_habilitados(_rm(error))
    assert exc.value is error


@pytest.mark.anyio
async def test_parametros_registra_tipo_y_mensaje_sin_la_cadena_de_conexion() -> None:
    mensajes: list[str] = []
    id_sink = logger.add(lambda m: mensajes.append(str(m)), level="ERROR")
    try:
        with pytest.raises(ErrorApp):
            await contar_parametros_habilitados(
                _Bd(_Conexion([], ImportError("falta el modulo _ddbc_x")))
            )
    finally:
        logger.remove(id_sink)
    registro = "".join(mensajes)
    assert "ImportError" in registro
    assert "falta el modulo _ddbc_x" in registro
    assert "Server=" not in registro
    assert "PWD" not in registro
