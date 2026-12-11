"""Router del resumen: GET /resumen."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from desarrollo_api_dcero.api.dependencias import obtener_bd, obtener_reportsmodule
from desarrollo_api_dcero.api.schemas import Respuesta, Resumen, respuestas_error
from desarrollo_api_dcero.db.sesion import BaseDatos
from desarrollo_api_dcero.errores import CodigoError
from desarrollo_api_dcero.services.integraciones.reportsmodule import ReportsModule
from desarrollo_api_dcero.services.resumen.resumen_flujo import obtener_resumen

router = APIRouter(prefix="/resumen", tags=["resumen"])


@router.get(
    "",
    response_model=Respuesta[Resumen],
    responses=respuestas_error(
        CodigoError.CATALOGO_REPORTES_NO_DISPONIBLE,
        CodigoError.CATALOGO_REPORTES_SIN_RESPUESTA,
        CodigoError.PARAMETROS_NO_DISPONIBLES,
    ),
)
async def obtener(
    request: Request,
    bd: Annotated[BaseDatos, Depends(obtener_bd)],
    reportsmodule: Annotated[ReportsModule, Depends(obtener_reportsmodule)],
) -> Respuesta[Resumen]:
    """Informa cuántos parámetros y reportes habilitados hay en este momento.

    No recibe datos: la query string y el cuerpo que se envíen se ignoran.
    """
    resumen = await obtener_resumen(bd, reportsmodule)
    return Respuesta(
        code=0, message="OK", data=resumen, request_id=request.state.request_id
    )
