"""Modelos Pydantic de request/response de la API y envelope `Respuesta[T]`."""

from typing import Any

from pydantic import BaseModel

from desarrollo_api_dcero.errores import CodigoError


class Respuesta[T](BaseModel):
    """Envelope de toda respuesta de la API."""

    code: int
    message: str
    data: T | None = None
    request_id: str


class Resumen(BaseModel):
    """Cantidades de parámetros y reportes habilitados al momento de la consulta."""

    parametros_habilitados: int
    reportes_habilitados: int


def respuestas_error(*errores: CodigoError) -> dict[int | str, dict[str, Any]]:
    """Arma el `responses=` de una ruta: un ejemplo por error, agrupados por status.

    Suma siempre NO_AUTORIZADO (401), VALIDACION (422) e INTERNO (500), que
    cualquier ruta protegida puede devolver.
    """
    todos = dict.fromkeys(
        [
            *errores,
            CodigoError.NO_AUTORIZADO,
            CodigoError.VALIDACION,
            CodigoError.INTERNO,
        ]
    )
    respuestas: dict[int | str, dict[str, Any]] = {}
    for error in todos:
        ejemplo = Respuesta[None](
            code=error.codigo, message=error.mensaje, request_id="3f2a9c1e"
        ).model_dump(mode="json")
        entrada = respuestas.setdefault(
            error.status_http,
            {
                "model": Respuesta[None],
                "content": {"application/json": {"examples": {}}},
            },
        )
        entrada["content"]["application/json"]["examples"][error.name] = {
            "summary": error.mensaje,
            "value": ejemplo,
        }
    return respuestas
