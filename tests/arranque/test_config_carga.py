"""Arranque: la configuración carga y valida."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from desarrollo_api_dcero.config import Settings, cargar_settings

CONFIG_PRUEBA = Path(__file__).parents[1] / "config.test.toml"


def _config_con(tmp_path: Path, buscar: str, reemplazo: str) -> Path:
    """Copia la config de prueba con un cambio."""
    archivo = tmp_path / "config.toml"
    texto = CONFIG_PRUEBA.read_text(encoding="utf-8")
    archivo.write_text(texto.replace(buscar, reemplazo), encoding="utf-8")
    return archivo


def test_config_carga_valores_de_prueba(settings: Settings) -> None:
    assert settings.api.puerto == 8000
    assert settings.cadena_conexion_bd.get_secret_value().startswith("Server=")


def test_config_tipo_invalido_falla(settings: Settings, tmp_path: Path) -> None:
    archivo = _config_con(tmp_path, "puerto = 8000", 'puerto = "ocho mil"')
    with pytest.raises(ValidationError):
        cargar_settings(archivo, archivo_env=None)


def test_config_clave_desconocida_falla(settings: Settings, tmp_path: Path) -> None:
    archivo = _config_con(tmp_path, "puerto = 8000", "puerto = 8000\npuerta = 1")
    with pytest.raises(ValidationError):
        cargar_settings(archivo, archivo_env=None)


def test_config_sin_secreto_falla(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CADENA_CONEXION_BD")
    with pytest.raises(ValidationError):
        cargar_settings(CONFIG_PRUEBA, archivo_env=None)


def test_config_sin_api_key_falla(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("API_KEY")
    with pytest.raises(ValidationError):
        cargar_settings(CONFIG_PRUEBA, archivo_env=None)


def test_config_host_no_loopback_falla(settings: Settings, tmp_path: Path) -> None:
    archivo = _config_con(tmp_path, 'host = "127.0.0.1"', 'host = "0.0.0.0"')
    with pytest.raises(ValidationError):
        cargar_settings(archivo, archivo_env=None)


@pytest.mark.parametrize("valor", ["prueba", "/prueba", "/prueba/"])
def test_config_root_path_se_normaliza(
    settings: Settings, tmp_path: Path, valor: str
) -> None:
    archivo = _config_con(tmp_path, 'root_path = ""', f'root_path = "{valor}"')
    assert cargar_settings(archivo, archivo_env=None).api.root_path == "/prueba"
