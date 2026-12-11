"""Humo: el ejecutable armado arranca, responde /health y llega hasta el driver."""

import os
import shutil
import socket
import subprocess
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest

NOMBRE = "desarrollo_api_dcero"
DIST = Path(__file__).parents[2] / "dist" / NOMBRE
API_KEY = "clave-humo"

pytestmark = pytest.mark.humo


@dataclass
class Ejecutable:
    url: str
    carpeta: Path
    salida: Path

    def texto_de_logs(self) -> str:
        """Salida estándar del proceso más los archivos de log de la carpeta."""
        partes = [self.salida.read_text(encoding="utf-8", errors="replace")]
        partes += [
            p.read_text(encoding="utf-8", errors="replace")
            for p in (self.carpeta / "logs").glob("*.log")
        ]
        return "\n".join(partes)


def _puerto_libre() -> int:
    """Devuelve un puerto TCP libre."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto: int = s.getsockname()[1]
        return puerto


@pytest.fixture
def ejecutable(tmp_path: Path) -> Iterator[Ejecutable]:
    """Arranca una copia de dist/ con su config, como haría un despliegue."""
    if not DIST.exists():
        pytest.skip("no hay ejecutable en dist/: correr scripts/build.ps1")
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
        "API_KEY": API_KEY,
        "REPORTSMODULE_TOKEN": "token-humo",
    }
    salida = tmp_path / "salida.txt"
    with salida.open("wb") as destino_salida:
        proceso = subprocess.Popen(  # noqa: S603 - ruta propia
            [exe], env=entorno, stdout=destino_salida, stderr=subprocess.STDOUT
        )
        try:
            url = f"http://127.0.0.1:{puerto}"
            for _ in range(60):
                try:
                    httpx.get(f"{url}/health", timeout=1)
                    break
                except httpx.TransportError:
                    time.sleep(0.5)
            else:
                pytest.fail("el ejecutable no respondió /health en 30 segundos")
            yield Ejecutable(url, destino, salida)
        finally:
            proceso.terminate()
            proceso.wait(timeout=10)


def test_ejecutable_responde_health(ejecutable: Ejecutable) -> None:
    r = httpx.get(f"{ejecutable.url}/health", timeout=5)
    assert r.status_code == 200
    assert r.json()["code"] == 0


def test_ejecutable_llega_al_driver_sin_import_error(ejecutable: Ejecutable) -> None:
    # Con una cadena ficticia la conexión falla de forma controlada (500/-2). Un
    # ImportError significa que el build no empaquetó algo que el driver importa
    # recién al conectar.
    r = httpx.get(
        f"{ejecutable.url}/resumen", headers={"X-API-Key": API_KEY}, timeout=60
    )
    assert r.status_code == 500
    assert r.json()["code"] == -2
    logs = ejecutable.texto_de_logs()
    assert "dbo.ParameterList falló" in logs
    assert "ImportError" not in logs
