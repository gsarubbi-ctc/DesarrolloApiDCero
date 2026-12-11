# DesarrolloApiDCero

API de prueba que le informa al consumidor el resumen de cuántos parámetros
habilitados y cuántos reportes habilitados existen en el momento de la
consulta.

## Ficha

| Dato | Valor |
|---|---|
| Stack | Python |
| Tipo | API |
| Plataforma | Windows |
| Base de datos | Sí, esquema `dbo` (SQL Server) |
| Distribución | Ejecutable de Windows (PyInstaller onedir) que corre como servicio de Windows |

## Criterios

Antes de escribir o revisar código, leer estos skills en este orden:

1. `criterios-desarrollo`
2. `criterios-python-api`
3. `criterios-flujo-de-trabajo`, antes de crear una rama, hacer un commit o
   integrar un cambio.
4. `criterios-base-de-datos`, al crear o modificar un objeto de base o al
   usar un stored procedure.

Este archivo gana sobre los skills.

## Documentos

| Documento | Ubicación |
|---|---|
| README | `README.md` |
| Funcional | `docs/funcional.md` |
| CONTRACTS | `docs/CONTRACTS.md` |
| ADRs | `docs/adr/` |
| OpenAPI | Generado: `/openapi.json`, con la API en ejecución |

## Comandos

- Verificar: `scripts/verificar.ps1`. Una tarea está terminada cuando pasa.
- Instalación, ejecución y despliegue: ver el README.

## Decisiones del proyecto

- **Mecanismo de autenticación:** API key estática en el header
  `X-API-Key`. El secreto es `API_KEY`, en `config/.env`, y se compara en
  tiempo constante con `hmac.compare_digest`. Sin header, con header vacío
  o con otra clave, `autenticar` responde 401/-1. `/health` no se autentica.
  El esquema se declara en el OpenAPI con `APIKeyHeader(auto_error=False)`,
  lo que habilita el botón Authorize de Swagger sin cambiar el 401/-1.
- **Usuario informado a la base:** no aplica. El proyecto no modifica datos
  en ningún sistema, así que ningún SP recibe `@UserID` y
  `obtener_usuario_id` no se implementa.
- **Sistema externo:** ReportsModule, documentado en
  `docs/integrations/reportsmodule/openapi.json`. Se consulta con un Bearer
  token estático, secreto `REPORTSMODULE_TOKEN`.
- **Objetos de base:** SP propio `dbo.ParameterList`, en
  `sql/4-procedimientos/`. Tabla preexistente `dbo.Parametros`.
- **Respuestas fuera del envelope:** ninguna.
- **Librerías fuera de la lista:** ninguna. Sin `tenacity`: no hay
  reintentos.

## Excepciones a los criterios

Sin excepciones.
