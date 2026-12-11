"""SP real dbo.ParameterList. Requiere config/config.toml y config/.env reales."""

import pytest

from desarrollo_api_dcero.config import cargar_settings
from desarrollo_api_dcero.db.sesion import BaseDatos
from desarrollo_api_dcero.services.resumen.resumen_operaciones import (
    contar_parametros_habilitados,
)


@pytest.mark.integration
@pytest.mark.anyio
async def test_contar_parametros_habilitados_real_devuelve_entero() -> None:
    bd = BaseDatos(cargar_settings())
    try:
        cantidad = await contar_parametros_habilitados(bd)
    finally:
        bd.cerrar()
    assert isinstance(cantidad, int)
    assert cantidad >= 0
