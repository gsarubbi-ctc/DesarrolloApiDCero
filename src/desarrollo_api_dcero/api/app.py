"""Fábrica de la app FastAPI: lifespan, middleware, handlers de error y routers."""

import re
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from loguru import logger
from starlette.exceptions import HTTPException as StarletteHTTPException

from desarrollo_api_dcero.api.routers import resumen
from desarrollo_api_dcero.api.schemas import Respuesta
from desarrollo_api_dcero.api.seguridad import autenticar
from desarrollo_api_dcero.config import Settings, cargar_settings
from desarrollo_api_dcero.db.sesion import BaseDatos
from desarrollo_api_dcero.errores import CodigoError, ErrorApp
from desarrollo_api_dcero.logging_setup import configurar_logging, nuevo_run_id

_REQUEST_ID_VALIDO = re.compile(r"[A-Za-z0-9._-]{1,64}")
# Errores HTTP que responde el framework -> entrada del catálogo.
_ERROR_POR_STATUS = {
    401: CodigoError.NO_AUTORIZADO,
    403: CodigoError.PROHIBIDO,
    404: CodigoError.NO_ENCONTRADO,
    405: CodigoError.METODO_NO_PERMITIDO,
}
# Routers del proyecto: uno por recurso. `crear_app` los registra a todos.
_ROUTERS: tuple[APIRouter, ...] = (resumen.router,)


def crear_app_desde_config() -> FastAPI:
    """Config + logging + app: la usan `__main__` y uvicorn con `--factory`."""
    settings = cargar_settings()
    configurar_logging(settings.log, run_id=nuevo_run_id())
    return crear_app(settings)


def crear_app(settings: Settings) -> FastAPI:
    """Construye la app con los settings recibidos (los tests pasan los de prueba)."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Crea los recursos compartidos al arrancar y los cierra al apagar."""
        app.state.bd = BaseDatos(settings)
        app.state.cliente_reportsmodule = httpx.AsyncClient(
            base_url=settings.reportsmodule.url,
            timeout=settings.reportsmodule.timeout_segundos,
            headers={
                "Authorization": "Bearer "
                + settings.reportsmodule_token.get_secret_value()
            },
            follow_redirects=False,
        )
        logger.info("API iniciada")
        yield
        await app.state.cliente_reportsmodule.aclose()
        app.state.bd.cerrar()
        logger.info("API detenida")

    docs = settings.api.docs_habilitadas
    app = FastAPI(
        lifespan=lifespan,
        docs_url="/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
    )
    app.state.settings = settings
    app.middleware("http")(_request_id)
    app.add_exception_handler(ErrorApp, _error_app)
    app.add_exception_handler(RequestValidationError, _validacion)
    app.add_exception_handler(StarletteHTTPException, _http)
    app.add_exception_handler(Exception, _interno)
    app.add_api_route("/health", _health, methods=["GET"], include_in_schema=False)
    # La autenticación se aplica acá, a cada router: ninguna ruta queda sin ella.
    for router in _ROUTERS:
        app.include_router(router, dependencies=[Depends(autenticar)])
    return app


async def _health(request: Request) -> Respuesta[None]:
    """Responde si el proceso está vivo. Sin autenticación ni dependencias."""
    return Respuesta(code=0, message="OK", request_id=request.state.request_id)


async def _request_id(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Asigna request_id (header X-Request-ID o uno nuevo) y loguea entrada y salida."""
    entrante = request.headers.get("X-Request-ID", "")
    request_id = (
        entrante if _REQUEST_ID_VALIDO.fullmatch(entrante) else uuid.uuid4().hex
    )
    request.state.request_id = request_id
    inicio = time.perf_counter()
    with logger.contextualize(request_id=request_id):
        logger.info("-> {} {}", request.method, request.url.path)
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
        finally:
            logger.info(
                "<- {} {} status={} duration_ms={:.0f}",
                request.method,
                request.url.path,
                status,
                (time.perf_counter() - inicio) * 1000,
            )
    response.headers["X-Request-ID"] = request_id
    return response


def _respuesta_error(
    request: Request,
    error: CodigoError,
    mensaje: str,
    status_code: int | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Arma la respuesta de error con el envelope y el header X-Request-ID.

    Sin `status_code`, el status sale del catálogo. Los errores del framework
    pasan el suyo y sus headers (ej. `Allow` del 405) para conservarlos.
    """
    request_id = getattr(request.state, "request_id", "-")
    cuerpo = Respuesta[None](code=error.codigo, message=mensaje, request_id=request_id)
    return JSONResponse(
        status_code=status_code or error.status_http,
        content=cuerpo.model_dump(mode="json"),
        headers={**(headers or {}), "X-Request-ID": request_id},
    )


async def _error_app(request: Request, exc: Exception) -> JSONResponse:
    """ErrorApp -> status, código y mensaje del catálogo."""
    if not isinstance(exc, ErrorApp):  # pragma: no cover - lo garantiza FastAPI
        raise exc
    logger.warning("{}", exc)
    return _respuesta_error(request, exc.error, exc.mensaje)


async def _validacion(request: Request, exc: Exception) -> JSONResponse:
    """422 de FastAPI -> VALIDACION, con los campos inválidos en el mensaje."""
    if not isinstance(exc, RequestValidationError):  # pragma: no cover
        raise exc
    campos = ", ".join(
        ".".join(str(parte) for parte in e["loc"][1:]) or str(e["loc"][0])
        for e in exc.errors()
    )
    error = CodigoError.VALIDACION
    return _respuesta_error(request, error, error.mensaje.format(campos=campos))


async def _http(request: Request, exc: Exception) -> JSONResponse:
    """Errores HTTP del framework (404, 405, 401...): conserva status y headers."""
    if not isinstance(exc, StarletteHTTPException):  # pragma: no cover
        raise exc
    error = _ERROR_POR_STATUS.get(exc.status_code)
    if error is None and exc.status_code < 500:
        error = CodigoError.SOLICITUD_RECHAZADA
        logger.warning("status {} sin entrada en el catálogo", exc.status_code)
    elif error is None:
        error = CodigoError.INTERNO
        logger.error("status {} sin entrada en el catálogo", exc.status_code)
    return _respuesta_error(
        request, error, error.mensaje, status_code=exc.status_code, headers=exc.headers
    )


async def _interno(request: Request, exc: Exception) -> JSONResponse:
    """Cualquier excepción no prevista -> 500 INTERNO, con traceback en el log."""
    request_id = getattr(request.state, "request_id", "-")
    with logger.contextualize(request_id=request_id):
        logger.opt(exception=exc).error("Error no previsto")
    error = CodigoError.INTERNO
    return _respuesta_error(request, error, error.mensaje)
