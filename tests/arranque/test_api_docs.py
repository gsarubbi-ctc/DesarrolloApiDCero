"""Arranque API: documentación habilitable y root_path."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from desarrollo_api_dcero import __main__ as principal
from desarrollo_api_dcero.api.app import crear_app
from desarrollo_api_dcero.config import Settings

DOCS = ["/docs", "/openapi.json"]


@pytest.mark.parametrize("habilitadas", [True, False])
def test_docs_se_habilitan_y_apagan_juntas(
    settings: Settings, habilitadas: bool
) -> None:
    api = settings.api.model_copy(update={"docs_habilitadas": habilitadas})
    app = crear_app(settings.model_copy(update={"api": api}))
    cliente = TestClient(app)
    esperado = 200 if habilitadas else 404
    assert [cliente.get(ruta).status_code for ruta in DOCS] == [esperado] * 2


def test_redoc_no_se_sirve(settings: Settings) -> None:
    assert TestClient(crear_app(settings)).get("/redoc").status_code == 404


def test_root_path_se_publica_y_las_rutas_no_lo_llevan(settings: Settings) -> None:
    # uvicorn recibe root_path en __main__; TestClient lo simula igual.
    cliente = TestClient(crear_app(settings), root_path="/prueba")
    esquema = cliente.get("/openapi.json").json()
    assert esquema["servers"] == [{"url": "/prueba"}]
    assert all(not ruta.startswith("/prueba") for ruta in esquema["paths"])


def test_main_pasa_host_puerto_y_root_path_a_uvicorn(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = settings.api.model_copy(update={"root_path": "/prueba"})
    app = crear_app(settings.model_copy(update={"api": api}))
    recibido: dict[str, Any] = {}
    monkeypatch.setattr(principal, "crear_app_desde_config", lambda: app)
    monkeypatch.setattr(
        principal.uvicorn, "run", lambda _app, **kw: recibido.update(kw)
    )
    principal.main()
    assert recibido["root_path"] == "/prueba"
    assert (recibido["host"], recibido["port"]) == (api.host, api.puerto)
