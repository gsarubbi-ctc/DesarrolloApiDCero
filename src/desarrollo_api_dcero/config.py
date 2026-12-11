"""Carga y validación de configuración: único punto de lectura de config.toml y .env."""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from desarrollo_api_dcero.rutas import raiz_proyecto, resolver

HOSTS_LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})


class _Seccion(BaseModel):
    """Base de las secciones de config.toml: claves desconocidas son error."""

    model_config = ConfigDict(extra="forbid")


class ApiSettings(_Seccion):
    """Sección `api` de config.toml."""

    host: str
    puerto: int
    root_path: str
    docs_habilitadas: bool

    @field_validator("host")
    @classmethod
    def _solo_loopback(cls, valor: str) -> str:
        """La API escucha solo en loopback: a la red la expone el servidor web."""
        if valor not in HOSTS_LOOPBACK:
            raise ValueError(f"host debe ser uno de {sorted(HOSTS_LOOPBACK)}")
        return valor

    @field_validator("root_path")
    @classmethod
    def _normalizar(cls, valor: str) -> str:
        """Barra inicial y sin final: "prueba/" -> "/prueba"; vacío = sin proxy."""
        valor = valor.strip("/")
        return f"/{valor}" if valor else ""


class LogSettings(_Seccion):
    """Sección `log` de config.toml."""

    carpeta: Path
    nombre_archivo: str
    nivel: str
    rotacion: str
    retencion: str

    @field_validator("carpeta")
    @classmethod
    def _absoluta(cls, valor: Path) -> Path:
        """Una carpeta relativa se toma desde la raíz del proyecto."""
        return resolver(valor)


class BdSettings(_Seccion):
    """Sección `bd` de config.toml."""

    tamano_pool: int
    timeout_segundos: int


class ReportsModuleSettings(_Seccion):
    """Sección `reportsmodule` de config.toml."""

    url: str
    timeout_segundos: int


class Settings(BaseSettings):
    """Settings tipados: secciones de config.toml + secretos de .env o del entorno."""

    model_config = SettingsConfigDict(extra="forbid")

    api: ApiSettings
    log: LogSettings
    bd: BdSettings
    reportsmodule: ReportsModuleSettings
    cadena_conexion_bd: SecretStr  # .env o entorno -> CADENA_CONEXION_BD
    api_key: SecretStr  # .env o entorno -> API_KEY (header X-API-Key)
    reportsmodule_token: SecretStr  # .env o entorno -> REPORTSMODULE_TOKEN


RUTA_CONFIG = raiz_proyecto() / "config" / "config.toml"
RUTA_ENV = raiz_proyecto() / "config" / ".env"


def cargar_settings(
    archivo_config: Path = RUTA_CONFIG, archivo_env: Path | None = RUTA_ENV
) -> Settings:
    """Lee config.toml y .env; lanza ValidationError si falta algo o es inválido.

    Las variables de entorno del proceso pisan al .env. Los tests pasan su
    config de prueba y `archivo_env=None`.
    """
    datos = tomllib.loads(archivo_config.read_text(encoding="utf-8"))
    return Settings(**datos, _env_file=archivo_env)
