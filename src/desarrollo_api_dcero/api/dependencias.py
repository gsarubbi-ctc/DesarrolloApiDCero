"""Dependencias de FastAPI compartidas por los routers."""

from fastapi import Request

from desarrollo_api_dcero.config import Settings
from desarrollo_api_dcero.db.sesion import BaseDatos
from desarrollo_api_dcero.services.integraciones.reportsmodule import ReportsModule


def obtener_settings(request: Request) -> Settings:
    """Devuelve los settings con los que se construyó la app."""
    settings: Settings = request.app.state.settings
    return settings


def obtener_usuario_id(request: Request) -> int:
    """Devuelve el usuario que se informa a la base en cada modificación.

    No es necesariamente el que se autentica. Cuál es y de dónde sale lo
    define cada proyecto y lo documenta en su CLAUDE.md. Sin implementar,
    falla: no se inventa un usuario.
    """
    raise NotImplementedError("obtener_usuario_id: definir el usuario del proyecto")


def obtener_bd(request: Request) -> BaseDatos:
    """Devuelve la base de datos creada en el lifespan de la app."""
    bd: BaseDatos = request.app.state.bd
    return bd


def obtener_reportsmodule(request: Request) -> ReportsModule:
    """Devuelve el adaptador de ReportsModule, sobre el cliente HTTP del lifespan."""
    return ReportsModule(request.app.state.cliente_reportsmodule)
