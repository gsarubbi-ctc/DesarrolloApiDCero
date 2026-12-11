"""Enganche de autenticación: `crear_app` lo aplica a todos los routers."""

from fastapi import Request

from desarrollo_api_dcero.errores import CodigoError, ErrorApp


async def autenticar(request: Request) -> None:
    """Valida las credenciales de la petición con el mecanismo del proyecto.

    Cada proyecto lo implementa (API key, JWT, etc.) y lo documenta en su
    CLAUDE.md. Sin implementar, rechaza todo: cerrado por defecto.

    Raises:
        ErrorApp: NO_AUTORIZADO sin credenciales válidas, PROHIBIDO sin permiso.
    """
    raise ErrorApp(CodigoError.NO_AUTORIZADO)
