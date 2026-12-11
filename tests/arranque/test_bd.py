"""Arranque: la base no bloquea, aplica el timeout y cierra sus transacciones."""

import time
from typing import Any, cast

import anyio
import mssql_python
import pytest
from mssql_python import Connection

from desarrollo_api_dcero.config import Settings
from desarrollo_api_dcero.db.sesion import BaseDatos, error_de_sp


class _ConexionFalsa:
    """Conexión que registra lo que le piden, sin base real."""

    def __init__(self, autocommit: bool, login_timeout: int) -> None:
        self.autocommit = autocommit
        self.login_timeout = login_timeout
        self.timeout = 0
        self.eventos: list[str] = []

    def commit(self) -> None:
        self.eventos.append("commit")

    def rollback(self) -> None:
        self.eventos.append("rollback")

    def close(self) -> None:
        self.eventos.append("close")


@pytest.fixture
def conexiones() -> list[_ConexionFalsa]:
    """Las conexiones que abrió la base de prueba, en orden."""
    return []


@pytest.fixture
def bd(settings: Settings, conexiones: list[_ConexionFalsa]) -> BaseDatos:
    """`BaseDatos` real, con conexiones falsas."""

    def conectar(cadena: str, **opciones: Any) -> Connection:
        conexion = _ConexionFalsa(opciones["autocommit"], opciones["timeout"])
        conexiones.append(conexion)
        return cast(Connection, conexion)

    return BaseDatos(settings, conectar=conectar)


def _consulta_lenta(conexion: Connection) -> None:
    """Simula una consulta lenta del driver (sync)."""
    time.sleep(0.3)


@pytest.mark.anyio
async def test_bd_no_bloquea_el_event_loop(bd: BaseDatos) -> None:
    orden: list[str] = []

    async def lenta() -> None:
        await bd.ejecutar(_consulta_lenta)
        orden.append("lenta")

    async def rapida() -> None:
        await anyio.sleep(0.05)
        orden.append("rapida")

    async with anyio.create_task_group() as grupo:
        grupo.start_soon(lenta)
        grupo.start_soon(rapida)
    assert orden == ["rapida", "lenta"]


@pytest.mark.anyio
async def test_bd_ejecutar_no_abre_transaccion_y_aplica_el_timeout(
    bd: BaseDatos, conexiones: list[_ConexionFalsa], settings: Settings
) -> None:
    await bd.ejecutar(lambda conexion: None)
    (conexion,) = conexiones
    esperado = settings.bd.timeout_segundos
    assert conexion.autocommit is True
    assert (conexion.login_timeout, conexion.timeout) == (esperado, esperado)
    assert conexion.eventos == ["close"]


@pytest.mark.anyio
async def test_bd_transaccion_sin_fallo_hace_commit_y_cierra(
    bd: BaseDatos, conexiones: list[_ConexionFalsa], settings: Settings
) -> None:
    async with bd.transaccion() as transaccion:
        await transaccion.ejecutar(lambda conexion: None)
        await transaccion.ejecutar(lambda conexion: None)
    (conexion,) = conexiones  # toda la unidad usa la misma conexión
    assert conexion.autocommit is False
    assert conexion.timeout == settings.bd.timeout_segundos
    assert conexion.eventos == ["commit", "close"]


@pytest.mark.anyio
async def test_bd_transaccion_con_fallo_hace_rollback_y_cierra(
    bd: BaseDatos, conexiones: list[_ConexionFalsa]
) -> None:
    with pytest.raises(OSError, match="no se pudo crear el archivo"):
        async with bd.transaccion():
            raise OSError("no se pudo crear el archivo")
    assert conexiones[0].eventos == ["rollback", "close"]


@pytest.mark.anyio
async def test_bd_transaccion_dentro_de_otra_falla(
    bd: BaseDatos, conexiones: list[_ConexionFalsa]
) -> None:
    with pytest.raises(RuntimeError, match="Ya hay una transacción abierta"):
        async with bd.transaccion():
            async with bd.transaccion():
                pass
    assert len(conexiones) == 1
    assert conexiones[0].eventos == ["rollback", "close"]


@pytest.mark.anyio
async def test_bd_ejecutar_dentro_de_una_transaccion_falla(bd: BaseDatos) -> None:
    with pytest.raises(RuntimeError, match="Ya hay una transacción abierta"):
        async with bd.transaccion():
            await bd.ejecutar(lambda conexion: None)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        (
            "[Microsoft][SQL Server]dbo.ObjectAction:50002 Example failure",
            ("dbo.ObjectAction", 50002),
        ),
        ("dbo.ObjectAction:50002 Example failure", ("dbo.ObjectAction", 50002)),
        ("[Microsoft][SQL Server]Transaction was deadlocked", None),
        ("", None),
    ],
)
def test_error_de_sp_lee_el_par_del_prefijo(
    texto: str, esperado: tuple[str, int] | None
) -> None:
    error = mssql_python.DatabaseError(driver_error="error", ddbc_error=texto)
    assert error_de_sp(error) == esperado
