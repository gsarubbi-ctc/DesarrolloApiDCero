"""Arranque API: toda respuesta pasa por el envelope y conserva su status."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException as StarletteHTTPException

from desarrollo_api_dcero.errores import CodigoError

# Ruta de prueba que registra tests/conftest.py: no depende de ningún servicio.
SONDA = "/sonda"


def test_exito(cliente: TestClient) -> None:
    r = cliente.post(SONDA, json={"valor": 3})
    assert r.status_code == 200
    cuerpo = r.json()
    assert (cuerpo["code"], cuerpo["message"], cuerpo["data"]) == (
        0,
        "OK",
        {"valor": 3},
    )
    assert cuerpo["request_id"] == r.headers["X-Request-ID"]


def test_error_app_sale_del_catalogo(cliente: TestClient) -> None:
    r = cliente.post(SONDA, json={"valor": 99})
    error = CodigoError.SOLICITUD_RECHAZADA
    assert r.status_code == error.status_http
    cuerpo = r.json()
    assert (cuerpo["code"], cuerpo["message"]) == (error.codigo, error.mensaje)
    assert cuerpo["data"] is None


def test_validacion_informa_campos(cliente: TestClient) -> None:
    r = cliente.post(SONDA, json={"valor": 0})
    assert r.status_code == 422
    assert r.json()["code"] == CodigoError.VALIDACION.codigo
    assert "valor" in r.json()["message"]


def test_ruta_inexistente(cliente: TestClient) -> None:
    r = cliente.get("/no-existe")
    assert (r.status_code, r.json()["code"]) == (404, CodigoError.NO_ENCONTRADO.codigo)


def test_metodo_no_permitido_conserva_header_allow(cliente: TestClient) -> None:
    r = cliente.get(SONDA)
    assert r.status_code == 405
    assert r.json()["code"] == CodigoError.METODO_NO_PERMITIDO.codigo
    assert "POST" in r.headers["Allow"]


def test_request_id_valido_se_respeta_e_invalido_se_reemplaza(
    cliente: TestClient,
) -> None:
    r = cliente.get("/health", headers={"X-Request-ID": "abc-123"})
    assert r.json()["request_id"] == r.headers["X-Request-ID"] == "abc-123"
    r = cliente.get("/health", headers={"X-Request-ID": "a" * 65})
    assert r.headers["X-Request-ID"] != "a" * 65


def test_errores_http_del_framework_conservan_status(
    app: FastAPI, cliente: TestClient
) -> None:
    casos = {
        403: CodigoError.PROHIBIDO,
        418: CodigoError.SOLICITUD_RECHAZADA,
        503: CodigoError.INTERNO,
    }
    for status in casos:

        async def lanzar(status: int = status) -> None:
            raise StarletteHTTPException(status)

        app.add_api_route(f"/prueba/{status}", lanzar)
    for status, error in casos.items():
        r = cliente.get(f"/prueba/{status}")
        assert (r.status_code, r.json()["code"]) == (status, error.codigo)


def test_error_no_previsto(app: FastAPI, cliente: TestClient) -> None:
    async def explotar() -> None:
        raise RuntimeError("detalle interno")

    app.add_api_route("/prueba/explota", explotar)
    r = cliente.get("/prueba/explota")
    assert r.status_code == 500
    assert r.json()["code"] == CodigoError.INTERNO.codigo
    assert "detalle interno" not in r.text
    assert r.json()["request_id"] == r.headers["X-Request-ID"]


def test_health(cliente: TestClient) -> None:
    r = cliente.get("/health")
    assert r.status_code == 200
    assert (r.json()["code"], r.json()["message"]) == (0, "OK")
