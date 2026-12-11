# Contratos

Índice de las interfaces internas del proyecto y de las referencias a los
contratos externos. Antes de crear algo que otra pieza podría usar, buscar
acá si ya existe o ya está acordado.

## Contratos internos

### Base de datos — `sql/4-procedimientos/`

| Interfaz | Qué hace | Estado |
|---|---|---|
| `dbo.ParameterList` | Lista los parámetros de `dbo.Parametros`, una fila por parámetro con su nombre, su valor y si está habilitado | Implementado |

**`dbo.ParameterList`** (implementado)

- Firma:

  ```sql
  EXEC dbo.ParameterList
  ```

- Resultado: un result set con una fila por parámetro y las columnas
  `nombre`, `valor` y `enabled`.
- Errores: ninguno de negocio.
- Efectos: solo lectura.
- La implementa: PRUEB-141 (T2).
- La esperan: PRUEB-143 (T4).

### ReportsModule — `src/desarrollo_api_dcero/services/integraciones/reportsmodule.py`

| Interfaz | Qué hace | Estado |
|---|---|---|
| `ReportsModule.obtener_catalogo` | Obtiene el catálogo de reportes que publica ReportsModule y traduce sus fallas a los errores del catálogo | Implementado |

**`ReportsModule.obtener_catalogo`** (implementado)

- Firma:

  ```python
  @dataclass(frozen=True)
  class ReporteCatalogo:
      accion_id: int
      habilitado: bool


  class ReportsModule:
      def __init__(self, cliente: httpx.AsyncClient) -> None: ...

      async def obtener_catalogo(self) -> list[ReporteCatalogo]: ...
  ```

- Resultado: la lista de reportes del catálogo, una entrada por aparición,
  con su identificador y si está habilitado.
- Errores: `502/-1` y `504/-1`.
- Efectos: una llamada HTTP de solo lectura a ReportsModule.
- La implementa: PRUEB-142 (T3).
- La esperan: PRUEB-143 (T4).

### Resumen — `src/desarrollo_api_dcero/services/resumen/`

| Interfaz | Qué hace | Estado |
|---|---|---|
| `obtener_resumen` | Informa cuántos parámetros habilitados y cuántos reportes habilitados hay en el momento de la consulta | Implementado |
| `GET /resumen` | Expone el resumen al consumidor, bajo autenticación | Implementado |

**`obtener_resumen`** (implementado)

- Firma:

  ```python
  async def obtener_resumen(bd: Ejecutor, reportsmodule: ReportsModule) -> Resumen
  ```

  En `services/resumen/resumen_flujo.py`, con
  `Resumen(parametros_habilitados: int, reportes_habilitados: int)`.
- Resultado: el resumen con las dos cantidades.
- Errores: `500/-2`, `502/-1` y `504/-1`.
- Efectos: solo lectura, en la base y en ReportsModule.
- La implementa: PRUEB-143 (T4).
- La esperan: su propio router (`GET /resumen`), también de PRUEB-143.

**`GET /resumen`** (implementado)

- Firma: `GET /resumen`, con header `X-API-Key`. No declara entrada: la
  query string y el cuerpo se ignoran.
- Resultado: `200`, `code` 0, `data = {"parametros_habilitados": n,
  "reportes_habilitados": m}`.
- Errores: `401/-1`, `500/-2`, `502/-1` y `504/-1`; con error, `data` es null.
- Efectos: solo lectura; sin caché entre consultas.
- La implementa: PRUEB-143 (T4), en `api/routers/resumen.py`.

## Contratos externos

| Sistema o base | Qué se usa | Documento | Acceso |
|---|---|---|---|
| Base de datos, objetos propios | `dbo.ParameterList`, que lee la tabla preexistente `dbo.Parametros` | `sql/` | `src/desarrollo_api_dcero/services/resumen/` |
| ReportsModule | `GET /api/Reportes_Unificados` (catálogo de reportes; servidor `/RestAPIs/ctcReportsModule`, Bearer) | `docs/integrations/reportsmodule/openapi.json` | `src/desarrollo_api_dcero/services/integraciones/reportsmodule.py` |
