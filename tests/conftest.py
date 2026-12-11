"""Fixtures compartidas.

Los tests de arranque y de seguridad no usan ningún servicio del proyecto:
prueban la app con la ruta de prueba `/sonda`, que se registra solo acá.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from desarrollo_api_dcero.api.app import crear_app
from desarrollo_api_dcero.api.dependencias import obtener_usuario_id
from desarrollo_api_dcero.api.schemas import Respuesta, respuestas_error
from desarrollo_api_dcero.api.seguridad import autenticar
from desarrollo_api_dcero.config import Settings, cargar_settings
from desarrollo_api_dcero.errores import CodigoError, ErrorApp

CONFIG_PRUEBA = Path(__file__).parent / "config.test.toml"
CLAVE_PRUEBA = "clave-de-prueba"


@pytest.fixture
def anyio_backend() -> str:
    """Backend de los tests async (`@pytest.mark.anyio`)."""
    return "asyncio"


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    """Settings de prueba: config.test.toml, sin .env ni variables reales."""
    # Una variable real (ej. CADENA_CONEXION_BD en la máquina) pisaría la de prueba.
    for nombre in Settings.model_fields:
        monkeypatch.delenv(nombre.upper(), raising=False)
        monkeypatch.delenv(nombre.lower(), raising=False)
    monkeypatch.setenv("CADENA_CONEXION_BD", "Server=prueba;Database=prueba")
    monkeypatch.setenv("API_KEY", CLAVE_PRUEBA)
    monkeypatch.setenv("REPORTSMODULE_TOKEN", "token-reportsmodule-de-prueba")
    s = cargar_settings(CONFIG_PRUEBA, archivo_env=None)
    return s.model_copy(
        update={"log": s.log.model_copy(update={"carpeta": tmp_path / "logs"})}
    )


class _Sonda(BaseModel):
    """Cuerpo de la ruta de prueba."""

    valor: int = Field(gt=0)


_sonda = APIRouter(prefix="/sonda")


@_sonda.post(
    "",
    response_model=Respuesta[_Sonda],
    responses=respuestas_error(CodigoError.SOLICITUD_RECHAZADA),
)
async def _sondear(dato: _Sonda, request: Request) -> Respuesta[_Sonda]:
    """Devuelve lo que recibe; con un valor mayor a 10 lanza un `ErrorApp`."""
    if dato.valor > 10:
        raise ErrorApp(CodigoError.SOLICITUD_RECHAZADA)
    return Respuesta(
        code=0, message="OK", data=dato, request_id=request.state.request_id
    )


async def _sin_autenticacion() -> None:
    """Reemplaza a `autenticar` en los tests que no son de seguridad."""


def _usuario_de_prueba() -> int:
    """Reemplaza a `obtener_usuario_id` en los tests."""
    return 1


@pytest.fixture
def app_cerrada(settings: Settings) -> FastAPI:
    """App con la autenticación real, más la ruta de prueba bajo `autenticar`."""
    app = crear_app(settings)
    app.include_router(_sonda, dependencies=[Depends(autenticar)])
    return app


@pytest.fixture
def app(app_cerrada: FastAPI) -> FastAPI:
    """App de prueba, con la autenticación y el usuario reemplazados."""
    app_cerrada.dependency_overrides[autenticar] = _sin_autenticacion
    app_cerrada.dependency_overrides[obtener_usuario_id] = _usuario_de_prueba
    return app_cerrada


@pytest.fixture
def cliente(app: FastAPI) -> Iterator[TestClient]:
    """Cliente con el lifespan corriendo.

    No simula operaciones: el test de cada router reemplaza las de su servicio.
    """
    with TestClient(app, raise_server_exceptions=False) as cliente:
        yield cliente
