"""Adaptador de ReportsModule, con el sistema externo simulado."""

from collections.abc import Callable
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from loguru import logger

from desarrollo_api_dcero.api.app import crear_app
from desarrollo_api_dcero.config import Settings
from desarrollo_api_dcero.errores import CodigoError, ErrorApp
from desarrollo_api_dcero.services.integraciones.reportsmodule import (
    ReporteCatalogo,
    ReportsModule,
)

Manejador = Callable[[httpx.Request], httpx.Response]


def _adaptador(manejador: Manejador, **kw: Any) -> ReportsModule:
    cliente = httpx.AsyncClient(
        transport=httpx.MockTransport(manejador),
        base_url="http://reportsmodule",
        follow_redirects=False,
        **kw,
    )
    return ReportsModule(cliente)


def _json(cuerpo: Any, status: int = 200) -> Manejador:
    return lambda r: httpx.Response(status, json=cuerpo)


def _ok(reportes: Any) -> dict[str, Any]:
    return {"ResponseCode": 0, "ResponseDetail": "ok", "reports": reportes}


async def _error_de(manejador: Manejador) -> CodigoError:
    with pytest.raises(ErrorApp) as exc:
        await _adaptador(manejador).obtener_catalogo()
    return exc.value.error


@pytest.mark.anyio
async def test_obtener_catalogo_con_reportes_devuelve_lista() -> None:
    reportes = [
        {"accionID": 1, "enabled": 1},
        {"accionID": 2, "enabled": 0},
        {"accionID": 2, "enabled": 1},
        {"accionID": 3},
    ]
    catalogo = await _adaptador(_json(_ok(reportes))).obtener_catalogo()
    assert catalogo == [
        ReporteCatalogo(1, True),
        ReporteCatalogo(2, False),
        ReporteCatalogo(2, True),
        ReporteCatalogo(3, True),
    ]


@pytest.mark.anyio
async def test_obtener_catalogo_vacio_devuelve_lista_vacia() -> None:
    assert await _adaptador(_json(_ok([]))).obtener_catalogo() == []


@pytest.mark.anyio
async def test_obtener_catalogo_response_code_distinto_de_cero_es_502() -> None:
    cuerpo = {"ResponseCode": 5, "ResponseDetail": "secreto del proveedor"}
    assert await _error_de(_json(cuerpo)) is CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE


@pytest.mark.anyio
async def test_obtener_catalogo_token_rechazado_es_502_no_401() -> None:
    cuerpo = {"ResponseCode": -100, "ResponseDetail": "Missing or malformed token"}
    error = await _error_de(_json(cuerpo))
    assert error is CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE
    assert error.status_http == 502


@pytest.mark.anyio
@pytest.mark.parametrize("status", [400, 401, 404, 500, 503])
async def test_obtener_catalogo_status_no_2xx_es_502(status: int) -> None:
    error = await _error_de(_json(_ok([]), status))
    assert error is CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE


@pytest.mark.anyio
async def test_obtener_catalogo_redireccion_es_502_sin_seguirla() -> None:
    visitadas: list[str] = []

    def manejador(r: httpx.Request) -> httpx.Response:
        visitadas.append(r.url.path)
        return httpx.Response(302, headers={"Location": "/otra"})

    error = await _error_de(manejador)
    assert error is CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE
    assert visitadas == ["/api/Reportes_Unificados"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "cuerpo", [{"ResponseCode": 0}, {"ResponseCode": 0, "reports": None}]
)
async def test_obtener_catalogo_sin_reports_es_502(cuerpo: dict[str, Any]) -> None:
    error = await _error_de(_json(cuerpo))
    assert error is CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE


@pytest.mark.anyio
@pytest.mark.parametrize(
    "cuerpo",
    [
        {"reports": []},
        {"ResponseCode": "0", "reports": []},
        _ok([{"enabled": 1}]),
        _ok([{"accionID": "1"}]),
        _ok([{"accionID": 1, "enabled": 2}]),
        _ok([{"accionID": 1, "enabled": "1"}]),
        _ok([{"accionID": 1, "enabled": None}]),
        _ok(["x"]),
        [1, 2],
    ],
)
async def test_obtener_catalogo_respuesta_ilegible_es_502(cuerpo: Any) -> None:
    error = await _error_de(_json(cuerpo))
    assert error is CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE


@pytest.mark.anyio
async def test_obtener_catalogo_json_ilegible_es_502() -> None:
    error = await _error_de(lambda r: httpx.Response(200, content=b"<html>"))
    assert error is CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE


@pytest.mark.anyio
async def test_obtener_catalogo_timeout_es_504() -> None:
    def manejador(r: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("lento", request=r)

    assert await _error_de(manejador) is CodigoError.CATALOGO_REPORTES_SIN_RESPUESTA


@pytest.mark.anyio
async def test_obtener_catalogo_conexion_caida_es_502() -> None:
    def manejador(r: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("caido", request=r)

    assert await _error_de(manejador) is CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE


@pytest.mark.anyio
async def test_obtener_catalogo_mensaje_es_del_catalogo_sin_detalle() -> None:
    cuerpo = {"ResponseCode": 7, "ResponseDetail": "DETALLE-INTERNO"}
    with pytest.raises(ErrorApp) as exc:
        await _adaptador(_json(cuerpo)).obtener_catalogo()
    assert exc.value.mensaje == CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE.mensaje
    assert "DETALLE-INTERNO" not in str(exc.value)
    assert exc.value.__cause__ is None


@pytest.mark.anyio
async def test_obtener_catalogo_no_loguea_token_ni_authorization(
    settings: Settings,
) -> None:
    token = settings.reportsmodule_token.get_secret_value()
    mensajes: list[str] = []
    ident = logger.add(lambda m: mensajes.append(str(m)), level="TRACE")
    try:
        adaptador = _adaptador(
            _json(_ok([])), headers={"Authorization": f"Bearer {token}"}
        )
        await adaptador.obtener_catalogo()
        await _error_de(_json({"ResponseCode": -100}))
    finally:
        logger.remove(ident)
    log = "\n".join(mensajes)
    assert "obtener_catalogo" in log
    assert token not in log
    assert "authorization" not in log.lower()


def test_lifespan_crea_cliente_con_config_y_token(settings: Settings) -> None:
    with TestClient(crear_app(settings)) as cliente:
        http = cliente.app.state.cliente_reportsmodule  # type: ignore[attr-defined]
        assert str(http.base_url).startswith(settings.reportsmodule.url)
        assert http.timeout.read == settings.reportsmodule.timeout_segundos
        assert http.headers["Authorization"] == (
            "Bearer " + settings.reportsmodule_token.get_secret_value()
        )
        assert http.follow_redirects is False
    assert http.is_closed
