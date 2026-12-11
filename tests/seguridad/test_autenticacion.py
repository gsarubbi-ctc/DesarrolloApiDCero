"""Seguridad: toda ruta exige autenticación, salvo /health."""

from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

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
