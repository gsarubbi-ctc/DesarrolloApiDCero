"""Enganche de autenticación: `crear_app` lo aplica a todos los routers."""

import hmac

from fastapi import Request

from desarrollo_api_dcero.api.dependencias import obtener_settings
from desarrollo_api_dcero.errores import CodigoError, ErrorApp

HEADER_API_KEY = "X-API-Key"


async def autenticar(request: Request) -> None:
    """Valida la API key estática del header `X-API-Key`.

    La clave esperada es el secreto `API_KEY` de los settings. Se compara en
    tiempo constante y nunca se loguea.

    Raises:
        ErrorApp: NO_AUTORIZADO sin header, con header vacío o con clave distinta.
    """
    recibida = request.headers.get(HEADER_API_KEY, "")
    esperada = obtener_settings(request).api_key.get_secret_value()
    if not recibida or not hmac.compare_digest(
        recibida.encode("utf-8"), esperada.encode("utf-8")
    ):
        raise ErrorApp(CodigoError.NO_AUTORIZADO)
