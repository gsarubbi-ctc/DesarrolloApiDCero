"""Catálogo real de ReportsModule. Requiere config/config.toml y config/.env reales."""

import httpx
import pytest

from desarrollo_api_dcero.config import cargar_settings
from desarrollo_api_dcero.services.integraciones.reportsmodule import ReportsModule


@pytest.mark.integration
@pytest.mark.anyio
async def test_obtener_catalogo_real_devuelve_lista() -> None:
    settings = cargar_settings()
    async with httpx.AsyncClient(
        base_url=settings.reportsmodule.url,
        timeout=settings.reportsmodule.timeout_segundos,
        headers={
            "Authorization": "Bearer " + settings.reportsmodule_token.get_secret_value()
        },
        follow_redirects=False,
    ) as cliente:
        catalogo = await ReportsModule(cliente).obtener_catalogo()
    assert isinstance(catalogo, list)
