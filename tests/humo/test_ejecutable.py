"""Humo: el ejecutable armado arranca con una config y responde /health."""

import os
import shutil
import socket
import subprocess
import time
from pathlib import Path

import httpx
import pytest

NOMBRE = "desarrollo_api_dcero"
DIST = Path(__file__).parents[2] / "dist" / NOMBRE

pytestmark = pytest.mark.humo


def _puerto_libre() -> int:
    """Devuelve un puerto TCP libre."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto: int = s.getsockname()[1]
        return puerto


def test_ejecutable_responde_health(tmp_path: Path) -> None:
    if not DIST.exists():
        pytest.skip("no hay ejecutable en dist/: correr scripts/build.ps1")
    # Copia de dist/ con su config, como haría un despliegue.
    destino = shutil.copytree(DIST, tmp_path / NOMBRE)
    ejemplo = (destino / "config" / "config.example.toml").read_text(encoding="utf-8")
    puerto = _puerto_libre()
    config = ejemplo.replace("puerto = 8000", f"puerto = {puerto}")
    assert f"puerto = {puerto}" in config
    (destino / "config" / "config.toml").write_text(config, encoding="utf-8")
    exe = destino / f"{NOMBRE}.exe"
    # Secretos ficticios: no se conecta a nada hasta la primera operación.
    entorno = {
        **os.environ,
        "CADENA_CONEXION_BD": "Server=humo;Database=humo",
        "API_KEY": "clave-humo",
        "REPORTSMODULE_TOKEN": "token-humo",
    }
    proceso = subprocess.Popen([exe], env=entorno)  # noqa: S603 - ruta propia
    try:
        for _ in range(60):
            try:
                r = httpx.get(f"http://127.0.0.1:{puerto}/health", timeout=1)
                break
            except httpx.TransportError:
                time.sleep(0.5)
        else:
            pytest.fail("el ejecutable no respondió /health en 30 segundos")
        assert r.status_code == 200
        assert r.json()["code"] == 0
    finally:
        proceso.terminate()
        proceso.wait(timeout=10)
