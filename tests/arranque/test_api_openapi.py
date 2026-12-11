"""Arranque API: el openapi tiene un ejemplo de cada error declarado."""

from typing import Any

from fastapi.routing import APIRoute

from desarrollo_api_dcero.api.app import crear_app
from desarrollo_api_dcero.config import Settings
from desarrollo_api_dcero.errores import CodigoError

OBLIGATORIOS = {
    CodigoError.NO_AUTORIZADO.name,
    CodigoError.VALIDACION.name,
    CodigoError.INTERNO.name,
}


def _ejemplos(respuestas: dict[Any, Any]) -> set[str]:
    """Claves de los ejemplos JSON de un `responses` (de la ruta o del openapi)."""
    return {
        clave
        for resp in respuestas.values()
        for clave in resp.get("content", {})
        .get("application/json", {})
        .get("examples", {})
    }


def test_openapi_tiene_ejemplo_de_cada_error_declarado(settings: Settings) -> None:
    app = crear_app(settings)
    esquema = app.openapi()
    for ruta in app.routes:
        if not isinstance(ruta, APIRoute) or not ruta.include_in_schema:
            continue
        declarados = _ejemplos(ruta.responses) | OBLIGATORIOS
        for metodo in ruta.methods or ():
            operacion = esquema["paths"][ruta.path][metodo.lower()]
            faltan = declarados - _ejemplos(operacion["responses"])
            assert not faltan, f"{metodo} {ruta.path} sin ejemplo de {faltan}"
