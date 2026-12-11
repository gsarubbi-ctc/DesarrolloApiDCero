"""Seguridad: toda ruta exige autenticación, salvo /health."""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from loguru import logger
from pydantic import SecretStr

from desarrollo_api_dcero.api.app import crear_app
from desarrollo_api_dcero.api.seguridad import autenticar
from desarrollo_api_dcero.config import Settings
from desarrollo_api_dcero.errores import CodigoError


def test_toda_ruta_salvo_health_exige_autenticacion(settings: Settings) -> None:
    app = crear_app(settings)
    for ruta in app.routes:
        if not isinstance(ruta, APIRoute) or ruta.path == "/health":
            continue
        dependencias = {d.dependency for d in ruta.dependencies}
        assert autenticar in dependencias, f"{ruta.path} sin autenticación"


def test_sin_credenciales_responde_401(app_cerrada: FastAPI) -> None:
    # La ruta de prueba está bajo `autenticar`, como todo router del proyecto.
    with TestClient(app_cerrada) as cliente:
        r = cliente.post("/sonda", json={"valor": 1})
        assert r.status_code == 401
        assert r.json()["code"] == CodigoError.NO_AUTORIZADO.codigo
        assert cliente.get("/health").status_code == 200


def _verificar_401(respuesta: Any) -> None:
    assert respuesta.status_code == 401
    cuerpo = respuesta.json()
    assert cuerpo["code"] == CodigoError.NO_AUTORIZADO.codigo
    assert cuerpo["message"] == CodigoError.NO_AUTORIZADO.mensaje


def test_sin_header_api_key_responde_401(app_cerrada: FastAPI) -> None:
    with TestClient(app_cerrada) as cliente:
        _verificar_401(cliente.post("/sonda", json={"valor": 1}))


@pytest.mark.parametrize("clave", ["", "   ", "clave-incorrecta", "clave-de-prueba-x"])
def test_header_vacio_o_clave_incorrecta_responde_401(
    app_cerrada: FastAPI, clave: str
) -> None:
    with TestClient(app_cerrada) as cliente:
        _verificar_401(
            cliente.post("/sonda", json={"valor": 1}, headers={"X-API-Key": clave})
        )


def test_clave_correcta_pasa_la_autenticacion(
    app_cerrada: FastAPI, settings: Settings
) -> None:
    clave = settings.api_key.get_secret_value()
    with TestClient(app_cerrada) as cliente:
        r = cliente.post("/sonda", json={"valor": 1}, headers={"X-API-Key": clave})
        assert r.status_code == 200
        assert r.json()["code"] == 0


def test_clave_configurada_distinta_se_respeta(
    app_cerrada: FastAPI, settings: Settings
) -> None:
    """La clave sale del objeto de settings, no de un literal."""
    app_cerrada.state.settings = settings.model_copy(
        update={"api_key": SecretStr("otra-clave")}
    )
    with TestClient(app_cerrada) as cliente:
        _verificar_401(
            cliente.post(
                "/sonda", json={"valor": 1}, headers={"X-API-Key": "clave-de-prueba"}
            )
        )
        r = cliente.post(
            "/sonda", json={"valor": 1}, headers={"X-API-Key": "otra-clave"}
        )
        assert r.status_code == 200


def test_health_responde_sin_clave(app_cerrada: FastAPI) -> None:
    with TestClient(app_cerrada) as cliente:
        assert cliente.get("/health").status_code == 200


def test_la_clave_no_se_loguea(app_cerrada: FastAPI, settings: Settings) -> None:
    mensajes: list[str] = []
    sumidero = logger.add(lambda m: mensajes.append(str(m)), level="TRACE")
    try:
        with TestClient(app_cerrada) as cliente:
            cliente.post(
                "/sonda", json={"valor": 1}, headers={"X-API-Key": "intento-secreto"}
            )
            cliente.post(
                "/sonda",
                json={"valor": 1},
                headers={"X-API-Key": settings.api_key.get_secret_value()},
            )
    finally:
        logger.remove(sumidero)
    registro = "".join(mensajes)
    assert "intento-secreto" not in registro
    assert settings.api_key.get_secret_value() not in registro


def test_openapi_declara_esquema_api_key_en_header(settings: Settings) -> None:
    esquemas = crear_app(settings).openapi()["components"]["securitySchemes"]
    assert any(
        e["type"] == "apiKey" and e["in"] == "header" and e["name"] == "X-API-Key"
        for e in esquemas.values()
    )


def test_openapi_exige_seguridad_en_rutas_protegidas_y_no_en_health(
    settings: Settings,
) -> None:
    rutas = crear_app(settings).openapi()["paths"]
    assert rutas["/resumen"]["get"].get("security")
    # /health no está en el esquema (include_in_schema=False): sin candado.
    assert "security" not in rutas.get("/health", {}).get("get", {})
