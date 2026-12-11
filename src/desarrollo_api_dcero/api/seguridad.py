"""Enganche de autenticación: `crear_app` lo aplica a todos los routers."""

import hmac

from fastapi import Depends, Request
from fastapi.security import APIKeyHeader

from desarrollo_api_dcero.api.dependencias import obtener_settings
from desarrollo_api_dcero.errores import CodigoError, ErrorApp

HEADER_API_KEY = "X-API-Key"

# Declara el esquema apiKey en el OpenAPI (botón Authorize de Swagger). Con
# auto_error=False el rechazo lo decide `autenticar`: ErrorApp -> 401/-1.
esquema_api_key = APIKeyHeader(name=HEADER_API_KEY, auto_error=False)


async def autenticar(
    request: Request,
    recibida: str | None = Depends(esquema_api_key),
) -> None:
    """Valida la API key estática del header `X-API-Key`.

    La clave esperada es el secreto `API_KEY` de los settings. Se compara en
    tiempo constante y nunca se loguea.

    Raises:
        ErrorApp: NO_AUTORIZADO sin header, con header vacío o con clave distinta.
    """
    esperada = obtener_settings(request).api_key.get_secret_value()
    if not recibida or not hmac.compare_digest(
        recibida.encode("utf-8"), esperada.encode("utf-8")
    ):
        raise ErrorApp(CodigoError.NO_AUTORIZADO)
