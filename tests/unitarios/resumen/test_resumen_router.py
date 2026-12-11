"""GET /resumen, con las operaciones del servicio reemplazadas."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from desarrollo_api_dcero.api.schemas import Resumen
from desarrollo_api_dcero.errores import CodigoError, ErrorApp


def _flujo(
    monkeypatch: pytest.MonkeyPatch, resultado: Resumen | ErrorApp
) -> list[tuple[object, object]]:
    recibidos: list[tuple[object, object]] = []

    async def falso(bd: object, reportsmodule: object) -> Resumen:
        recibidos.append((bd, reportsmodule))
        if isinstance(resultado, ErrorApp):
            raise resultado
        return resultado

    # El router lo importó por nombre: se reemplaza donde se usa.
    from desarrollo_api_dcero.api.routers import resumen as router

    monkeypatch.setattr(router, "obtener_resumen", falso)
    return recibidos


def test_get_resumen_ok(cliente: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    recibidos = _flujo(
        monkeypatch, Resumen(parametros_habilitados=4, reportes_habilitados=2)
    )
    r = cliente.get("/resumen")
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["code"] == 0
    assert cuerpo["data"] == {"parametros_habilitados": 4, "reportes_habilitados": 2}
    assert cuerpo["request_id"] == r.headers["X-Request-ID"]
    assert len(recibidos) == 1


def test_get_resumen_con_ceros_es_exito(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _flujo(monkeypatch, Resumen(parametros_habilitados=0, reportes_habilitados=0))
    r = cliente.get("/resumen")
    assert r.status_code == 200
    assert r.json()["code"] == 0


def test_query_string_y_body_se_ignoran(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _flujo(monkeypatch, Resumen(parametros_habilitados=1, reportes_habilitados=1))
    base = cliente.get("/resumen").json()["data"]
    r = cliente.request(
        "GET",
        "/resumen?x=1&enabled=false&parametros_habilitados=99",
        content=b'{"cualquier": "cosa"}',
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 200
    assert r.json()["data"] == base
    r = cliente.request("GET", "/resumen", content=b"no es json")
    assert r.status_code == 200


@pytest.mark.parametrize(
    "codigo",
    [
        CodigoError.PARAMETROS_NO_DISPONIBLES,
        CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE,
        CodigoError.CATALOGO_REPORTES_SIN_RESPUESTA,
    ],
)
def test_errores_del_servicio_llegan_con_status_y_codigo(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch, codigo: CodigoError
) -> None:
    _flujo(monkeypatch, ErrorApp(codigo))
    r = cliente.get("/resumen")
    assert r.status_code == codigo.status_http
    cuerpo = r.json()
    assert cuerpo["code"] == codigo.codigo
    assert cuerpo["message"] == codigo.mensaje
    assert cuerpo["data"] is None


def test_sin_api_key_es_401(app_cerrada: FastAPI) -> None:
    with TestClient(app_cerrada, raise_server_exceptions=False) as c:
        r = c.get("/resumen")
    assert (r.status_code, r.json()["code"]) == (401, -1)


def test_openapi_declara_los_errores_con_ejemplo(app: FastAPI) -> None:
    operacion = app.openapi()["paths"]["/resumen"]["get"]
    ejemplos = {
        clave
        for resp in operacion["responses"].values()
        for clave in resp.get("content", {})
        .get("application/json", {})
        .get("examples", {})
    }
    assert {
        CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE.name,
        CodigoError.CATALOGO_REPORTES_SIN_RESPUESTA.name,
        CodigoError.PARAMETROS_NO_DISPONIBLES.name,
    } <= ejemplos
    assert {"502", "504", "500"} <= set(operacion["responses"])
    assert "requestBody" not in operacion
    assert not [p for p in operacion.get("parameters", []) if p["in"] == "query"]
