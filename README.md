# DesarrolloApiDCero

API de prueba para quien consume sus datos: le informa, en una sola consulta
(`GET /resumen`), cuántos parámetros habilitados y cuántos reportes
habilitados existen en ese momento. Habla con una base SQL Server, de donde
lee los parámetros, y con ReportsModule, el sistema externo que publica el
catálogo de reportes. Está hecha en Python con FastAPI y corre en Windows.

## Repositorio

| Dato | Valor |
|---|---|
| Nombre | `DesarrolloApiDCero` |
| URL | `https://github.com/gsarubbi-ctc/DesarrolloApiDCero` |
| Rama de producción | `main` |
| Rama de test | `test` |

## Requisitos

- Windows.
- Python 3.15 o superior.
- Git.
- Acceso de red a la base SQL Server y permiso de ejecución sobre
  `dbo.ParameterList`.
- Acceso de red a ReportsModule y su token.

## Instalación

```powershell
git clone https://github.com/gsarubbi-ctc/DesarrolloApiDCero.git
cd DesarrolloApiDCero
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item config\.env.example config\.env
```

Completar los secretos (ver Configuración) y comprobar que todo funciona:

```powershell
scripts\verificar.ps1
```

## Configuración

- `config/config.toml`: configuración no sensible, con valores de
  desarrollo. Cada clave está explicada en el propio archivo.
- `config/.env`: secretos, no versionado. Su ejemplo, con las claves sin
  valor, es `config/.env.example`. Una variable de entorno del proceso con el
  mismo nombre tiene prioridad sobre el archivo.

| Clave | Dónde | Para qué |
|---|---|---|
| `CADENA_CONEXION_BD` | Secreto | Cadena de conexión a la base SQL Server |
| `API_KEY` | Secreto | Clave que el consumidor envía en el header `X-API-Key` |
| `REPORTSMODULE_TOKEN` | Secreto | Bearer token con el que la API consulta a ReportsModule |
| `reportsmodule.url`, `reportsmodule.timeout_segundos` | `config/config.toml` | URL base de ReportsModule (con el prefijo `/RestAPIs/ctcReportsModule`) y espera máxima por su respuesta |
| `api.host`, `api.puerto` | `config/config.toml` | Dirección de escucha; el host solo admite loopback, y a la red la expone el servidor web |
| `api.root_path` | `config/config.toml` | Prefijo del proxy, si lo hay; `""` si no |
| `api.docs_habilitadas` | `config/config.toml` | `false` en los ambientes expuestos: apaga juntos `/docs` y `/openapi.json` |
| `log.nivel` | `config/config.toml` | `INFO` fuera de desarrollo |
| `bd.timeout_segundos`, `bd.tamano_pool` | `config/config.toml` | Timeout de cada operación contra la base y tamaño del pool |

## Ejecución y verificación

```powershell
.venv\Scripts\python.exe -m desarrollo_api_dcero

scripts\verificar.ps1
```

La verificación corre lint, formato, tipos y tests, sin los de integración.
Los tests de integración, que necesitan la base y ReportsModule disponibles,
se ejecutan con:

```powershell
.venv\Scripts\python.exe -m pytest -m integration
```

## Despliegue

### Armar el ejecutable

Se distribuye como ejecutable de Windows (PyInstaller, modo onedir). Se arma
en Windows, con el entorno instalado con el extra `build`:

```powershell
.venv\Scripts\python.exe -m pip install -e ".[dev,build]"
scripts\build.ps1
```

El script deja `dist\desarrollo_api_dcero\` con el ejecutable y `config\` con
`config.example.toml` y `.env.example` (sin configuración real ni secretos),
corre el test de humo (levanta el ejecutable, verifica que `/health`
responda y que `GET /resumen` con una cadena de conexión falsa llegue al driver
sin `ImportError`) y borra `build\` y el `.spec` aunque falle. `sql/` no va en el
ejecutable.

### Aplicar la base

Aplicar a la base los scripts de `sql/`, todos, ordenados alfabéticamente por
ruta. Son idempotentes: se pueden aplicar en cada despliegue, y se aplican
por separado del ejecutable (por ejemplo, con `sqlcmd -S <servidor> -d <base>
-i <script>` para cada uno).

### Instalar en el host

1. Primer despliegue: copiar la carpeta `desarrollo_api_dcero` al host, y en
   `config\` copiar `config.example.toml` a `config.toml` y `.env.example` a
   `.env`; completar ambos (los secretos pueden ir también como variables de
   entorno del servicio).
2. Despliegues siguientes: reemplazar todo menos `config\`.
3. Detrás del proxy, configurar el mismo prefijo en `api.root_path`.

### Instalar como servicio de Windows

La API corre como servicio de Windows que ejecuta el binario. Con un
administrador de servicios como NSSM (`nssm.exe` debe estar disponible en el
host):

```powershell
nssm install DesarrolloApiDCero "C:\servicios\desarrollo_api_dcero\desarrollo_api_dcero.exe"
nssm set DesarrolloApiDCero AppDirectory "C:\servicios\desarrollo_api_dcero"
nssm set DesarrolloApiDCero Start SERVICE_AUTO_START
nssm start DesarrolloApiDCero
```

Para detenerlo o quitarlo: `nssm stop DesarrolloApiDCero` y
`nssm remove DesarrolloApiDCero confirm`. Verificar con
`GET http://127.0.0.1:<api.puerto>/health`.

## Operación

- **Arranque y parada:** como servicio, `nssm start|stop DesarrolloApiDCero`.
  En desarrollo, `.venv\Scripts\python.exe -m desarrollo_api_dcero` arranca la
  API en primer plano; `Ctrl+C` la detiene.
- **Señal de vida:** `GET /health` responde `{"code": 0, "message": "OK", ...}`
  sin autenticación.
- **Resumen:** `GET /resumen` con el header `X-API-Key` responde
  `{"code": 0, "data": {"parametros_habilitados": n, "reportes_habilitados": m}, ...}`.
  Errores: `401/-1`, `500/-2` (parámetros), `502/-1` y `504/-1` (catálogo de
  reportes). No guarda resultados: cada consulta lee la base y ReportsModule.
- **Logs:** carpeta `logs/`, un archivo por arranque, llamado
  `desarrollo_api_dcero_<fecha>_<run_id>.log`. Rotan a los 10 MB y se
  conservan 30 días (`log.rotacion` y `log.retencion`).
- **Diagnóstico:** cada petición lleva un `request_id`, que viaja en el
  header `X-Request-ID` de la respuesta, en su cuerpo y en el log. Se sigue
  una petición buscando `req=<request_id>` en el archivo de log.

## Documentación

- [Funcional](docs/funcional.md): qué hace el sistema, sus reglas y sus errores.
- [CONTRACTS.md](docs/CONTRACTS.md): interfaces internas y referencias a los contratos externos.
- [ADRs](docs/adr/): decisiones de arquitectura registradas.
- [OpenAPI de ReportsModule](docs/integrations/reportsmodule/openapi.json): contrato del sistema externo.
- OpenAPI de esta API: se genera en `/openapi.json`, con la API en ejecución.
- [CLAUDE.md](CLAUDE.md): criterios que rigen el desarrollo.
