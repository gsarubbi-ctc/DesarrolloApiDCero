"""Acceso a la base: conexiones, transacciones y ejecución en hilos (el driver es sync).

Todo el acceso es por stored procedures. Lo normal es `bd.ejecutar`: la
transacción, si hace falta, vive dentro del SP. `bd.transaccion()` es solo para
un proceso que debe ser una unidad e incluye algo que ocurre fuera de la base.
"""

import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from contextvars import ContextVar
from functools import partial
from typing import Protocol

import anyio
import anyio.to_thread
import mssql_python
from mssql_python import Connection

from desarrollo_api_dcero.config import Settings

# Prefijo con que un SP identifica sus errores de negocio en el texto del
# THROW: `dbo.ObjectAction:50002 Example failure`.
_PREFIJO_ERROR_SP = re.compile(r"(?<![\w.])([A-Za-z_]\w*\.[A-Za-z_]\w*):(\d{5,})\b")

# Hay una transacción de aplicación abierta en este contexto.
_transaccion_abierta = ContextVar("transaccion_abierta", default=False)


class Ejecutor(Protocol):
    """Con qué llaman a la base las operaciones: `BaseDatos` o `Transaccion`."""

    async def ejecutar[T](self, funcion: Callable[[Connection], T]) -> T:
        """Corre `funcion(conexion)` sin bloquear el event loop."""
        ...


class Transaccion:
    """Transacción abierta por la aplicación. La crea `BaseDatos.transaccion`.

    Se pasa a todo lo que opere contra la base dentro de la unidad.
    """

    def __init__(self, conexion: Connection, limite: anyio.CapacityLimiter) -> None:
        self._conexion = conexion
        self._limite = limite

    async def ejecutar[T](self, funcion: Callable[[Connection], T]) -> T:
        """Corre `funcion(conexion)` en un hilo, dentro de la transacción."""
        return await anyio.to_thread.run_sync(
            partial(funcion, self._conexion), limiter=self._limite
        )


class BaseDatos:
    """Conexiones + límites. Se crea en el lifespan de la app y se cierra al apagar.

    Nunca hay más conexiones en uso que `tamano_pool`: quien llega de más espera
    su turno en lugar de recibir el error del driver por pool agotado.
    """

    def __init__(
        self,
        settings: Settings,
        conectar: Callable[..., Connection] = mssql_python.connect,
    ) -> None:
        self._cadena = settings.cadena_conexion_bd.get_secret_value()
        self._timeout = settings.bd.timeout_segundos
        self._conectar = conectar
        mssql_python.pooling(max_size=settings.bd.tamano_pool)
        self._conexiones = anyio.Semaphore(settings.bd.tamano_pool)
        self._limite = anyio.CapacityLimiter(settings.bd.tamano_pool)

    async def ejecutar[T](self, funcion: Callable[[Connection], T]) -> T:
        """Corre `funcion(conexion)` en un hilo, sin transacción de aplicación.

        Nunca se llama al driver directo desde código async: bloquearía el event
        loop.
        """
        _exigir_sin_transaccion("usar la transacción recibida, no `bd.ejecutar`")
        async with self._conexiones:
            return await anyio.to_thread.run_sync(
                partial(self._con_conexion, funcion), limiter=self._limite
            )

    @asynccontextmanager
    async def transaccion(self) -> AsyncIterator[Transaccion]:
        """Abre una transacción: commit al salir bien, rollback ante cualquier fallo."""
        _exigir_sin_transaccion("pasar la transacción abierta, no abrir otra")
        async with self._conexiones:
            conexion = await anyio.to_thread.run_sync(
                partial(self._abrir, autocommit=False), limiter=self._limite
            )
            marca = _transaccion_abierta.set(True)
            try:
                yield Transaccion(conexion, self._limite)
                await self._en_hilo(conexion.commit)
            except BaseException:
                await self._en_hilo(conexion.rollback)
                raise
            finally:
                _transaccion_abierta.reset(marca)
                await self._en_hilo(conexion.close)

    async def _en_hilo(self, funcion: Callable[[], None]) -> None:
        """Corre el cierre de una transacción aunque la tarea esté cancelada."""
        with anyio.CancelScope(shield=True):
            await anyio.to_thread.run_sync(funcion, limiter=self._limite)

    def _con_conexion[T](self, funcion: Callable[[Connection], T]) -> T:
        """Abre una conexión sin transacción, ejecuta `funcion` y la cierra."""
        conexion = self._abrir(autocommit=True)
        try:
            return funcion(conexion)
        finally:
            conexion.close()

    def _abrir(self, *, autocommit: bool) -> Connection:
        """Abre una conexión con el timeout de la config (login y cada sentencia)."""
        conexion = self._conectar(
            self._cadena, autocommit=autocommit, timeout=self._timeout
        )
        conexion.timeout = self._timeout
        return conexion

    def cerrar(self) -> None:
        """Cierra el pool de conexiones."""
        mssql_python.pooling(enabled=False)


def error_de_sp(exc: mssql_python.Error) -> tuple[str, int] | None:
    """Devuelve el par (SP, número) de un error de negocio de un SP, o `None`.

    El driver entrega el texto del error y no su número: el par se lee del
    prefijo que todo SP pone en el texto de su THROW. Un error sin prefijo
    (uno del motor, o de un SP anterior al estándar) devuelve `None`.
    """
    encontrado = _PREFIJO_ERROR_SP.search(exc.ddbc_error or "")
    if encontrado is None:
        return None
    return encontrado.group(1), int(encontrado.group(2))


def _exigir_sin_transaccion(que_hacer: str) -> None:
    """Falla si ya hay una transacción abierta: no se anidan ni se esquivan."""
    if _transaccion_abierta.get():
        raise RuntimeError(f"Ya hay una transacción abierta: {que_hacer}.")
