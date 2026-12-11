"""Arranque de la API: `python -m desarrollo_api_dcero` o el ejecutable empaquetado."""

import uvicorn

from desarrollo_api_dcero.api.app import crear_app_desde_config


def main() -> None:
    """Carga config y logging, construye la app y la sirve con uvicorn."""
    app = crear_app_desde_config()
    api = app.state.settings.api
    # El middleware ya loguea cada petición: se apaga el access log de uvicorn.
    uvicorn.run(
        app,
        host=api.host,
        port=api.puerto,
        root_path=api.root_path,
        access_log=False,
    )


if __name__ == "__main__":
    main()
