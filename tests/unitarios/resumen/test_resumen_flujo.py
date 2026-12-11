"""Flujo del resumen: orden, cálculo por fuente, errores y ausencia de caché."""

from collections.abc import Callable
from typing import cast

import pytest
from mssql_python import Connection

from desarrollo_api_dcero.api.schemas import Resumen
from desarrollo_api_dcero.errores import CodigoError, ErrorApp
from desarrollo_api_dcero.services.integraciones.reportsmodule import (
    ReporteCatalogo,
    ReportsModule,
)
from desarrollo_api_dcero.services.resumen import resumen_flujo
from desarrollo_api_dcero.services.resumen.resumen_flujo import obtener_resumen


class _Bd:
    async def ejecutar[T](self, funcion: Callable[[Connection], T]) -> T:
        raise AssertionError("no se usa: las operaciones están reemplazadas")


class _Rm:
    pass


def _simular(
    monkeypatch: pytest.MonkeyPatch,
    parametros: int | ErrorApp,
    reportes: int | ErrorApp,
) -> list[str]:
    """Reemplaza las operaciones y devuelve el registro de llamadas."""
    llamadas: list[str] = []

    async def contar_parametros(bd: object) -> int:
        llamadas.append("parametros")
        if isinstance(parametros, ErrorApp):
            raise parametros
        return parametros

    async def contar_reportes(rm: object) -> int:
        llamadas.append("reportes")
        if isinstance(reportes, ErrorApp):
            raise reportes
        return reportes

    monkeypatch.setattr(
        resumen_flujo, "contar_parametros_habilitados", contar_parametros
    )
    monkeypatch.setattr(resumen_flujo, "contar_reportes_habilitados", contar_reportes)
    return llamadas


async def _correr() -> Resumen:
    return await obtener_resumen(_Bd(), cast(ReportsModule, _Rm()))


@pytest.mark.anyio
async def test_cada_cantidad_sale_de_su_fuente(monkeypatch: pytest.MonkeyPatch) -> None:
    llamadas = _simular(monkeypatch, 7, 3)
    assert await _correr() == Resumen(parametros_habilitados=7, reportes_habilitados=3)
    assert llamadas == ["parametros", "reportes"]


@pytest.mark.anyio
@pytest.mark.parametrize(("p", "r"), [(0, 4), (5, 0), (0, 0)])
async def test_ceros_son_resultado_valido(
    monkeypatch: pytest.MonkeyPatch, p: int, r: int
) -> None:
    _simular(monkeypatch, p, r)
    assert await _correr() == Resumen(parametros_habilitados=p, reportes_habilitados=r)


@pytest.mark.anyio
async def test_falla_de_parametros_no_llama_a_reportsmodule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = ErrorApp(CodigoError.PARAMETROS_NO_DISPONIBLES)
    llamadas = _simular(monkeypatch, error, 3)
    with pytest.raises(ErrorApp) as exc:
        await _correr()
    assert exc.value.error is CodigoError.PARAMETROS_NO_DISPONIBLES
    assert llamadas == ["parametros"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "codigo",
    [
        CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE,
        CodigoError.CATALOGO_REPORTES_SIN_RESPUESTA,
    ],
)
async def test_falla_del_catalogo_propaga_su_error_sin_resumen(
    monkeypatch: pytest.MonkeyPatch, codigo: CodigoError
) -> None:
    _simular(monkeypatch, 7, ErrorApp(codigo))
    with pytest.raises(ErrorApp) as exc:
        await _correr()
    assert exc.value.error is codigo


@pytest.mark.anyio
async def test_dos_consultas_seguidas_vuelven_a_consultar_las_fuentes() -> None:
    """Sin caché: cada consulta llama otra vez al SP y a ReportsModule."""
    ejecuciones = 0
    llamadas_rm = 0

    class _Bd2:
        async def ejecutar[T](self, funcion: Callable[[Connection], T]) -> T:
            nonlocal ejecuciones
            ejecuciones += 1
            return funcion(_conexion())

    class _Fila:
        enabled = True

    class _Cur:
        def execute(self, sql: str) -> None: ...
        def fetchall(self) -> list[_Fila]:
            return [_Fila()]

        def close(self) -> None: ...

    class _Con:
        def cursor(self) -> _Cur:
            return _Cur()

    def _conexion() -> Connection:
        return cast(Connection, _Con())

    class _Rm2:
        async def obtener_catalogo(self) -> list[ReporteCatalogo]:
            nonlocal llamadas_rm
            llamadas_rm += 1
            return [ReporteCatalogo(1, True)]

    bd, rm = _Bd2(), cast(ReportsModule, _Rm2())
    primero = await obtener_resumen(bd, rm)
    segundo = await obtener_resumen(bd, rm)
    assert (
        primero == segundo == Resumen(parametros_habilitados=1, reportes_habilitados=1)
    )
    assert (ejecuciones, llamadas_rm) == (2, 2)
