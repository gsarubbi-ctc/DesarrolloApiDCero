# DesarrolloApiDCero: funcional

DesarrolloApiDCero es una API de prueba: no resuelve un problema de negocio
real. Le informa a quien la consulta el resumen de cuántos parámetros
habilitados y cuántos reportes habilitados existen en el momento de la
consulta.

## Alcance

**Incluye:**

- Informar el resumen: la cantidad de parámetros habilitados y la cantidad
  de reportes habilitados.

**No incluye:**

- Devolver el detalle de los parámetros o de los reportes: solo sus
  cantidades.
- Crear, modificar o eliminar parámetros o reportes.
- Filtrar el resumen por algún criterio: la consulta no recibe datos.
- Contar los parámetros que tiene cada reporte en el catálogo de reportes.
- Generar o ejecutar reportes.
- Guardar el historial de resúmenes anteriores.

## Actores

| Actor | Qué hace con el sistema |
|---|---|
| Consumidor | Quien consulta el resumen, con un token válido de esta API |
| ReportsModule | Sistema externo que publica el catálogo de reportes. Esta API lo consulta con credenciales propias |

## Glosario

| Término | Definición |
|---|---|
| Parámetro | Dato fijo de configuración que usan otros desarrollos. No confundir con los parámetros que tiene cada reporte en el catálogo de reportes, que no se cuentan |
| Parámetro habilitado | Parámetro marcado como habilitado. Un parámetro sin esa marca no está habilitado |
| Reporte | Reporte que ofrece la plataforma Mi Gift Card y que figura en el catálogo de reportes |
| Catálogo de reportes | Listado de reportes que publica ReportsModule |
| Reporte habilitado | Reporte del catálogo de reportes marcado como habilitado, o que no trae esa marca |
| Identificador de reporte | Número que identifica a cada reporte en el catálogo de reportes |
| Código de resultado | Valor con el que ReportsModule informa si una consulta salió bien (0) o no (cualquier otro valor) |
| Resumen | La cantidad de parámetros habilitados y la cantidad de reportes habilitados, informadas juntas |

## Funcionalidades

### F-01 Obtener el resumen

El consumidor obtiene, en una sola consulta, cuántos parámetros habilitados
y cuántos reportes habilitados hay en ese momento.

- **Actor:** consumidor.
- **Punto de entrada:** `GET /resumen`.
- **Entrada:** ninguna.
- **Reglas:**
  - R1. Los datos que el consumidor envíe en la consulta se ignoran: no
    cambian el resultado ni provocan un error.
  - R2. Se cuentan solo los parámetros habilitados.
  - R3. Se cuentan solo los reportes habilitados del catálogo de reportes.
    Un reporte que no trae la marca de habilitado también se cuenta.
  - R4. Un reporte que aparece más de una vez en el catálogo de reportes,
    con el mismo identificador de reporte, se cuenta una sola vez. Se
    cuenta si al menos una de sus apariciones es un reporte habilitado.
  - R5. Cada cantidad se calcula solo con su propia fuente: la de
    parámetros, con los parámetros; la de reportes, con el catálogo de
    reportes.
  - R6. Cero es un resultado válido para cualquiera de las dos cantidades y
    se informa como éxito.
  - R7. Las dos cantidades se calculan con los datos del momento de la
    consulta, sin reutilizar resultados de consultas anteriores.
  - R8. Primero se obtienen los parámetros y después el catálogo de
    reportes. Si falla la obtención de los parámetros, se informa su error
    y no se consulta ReportsModule. Si falla la obtención del catálogo de
    reportes, se informa su error y no se informa ninguna cantidad, tampoco
    la de parámetros.
  - R9. Si ReportsModule responde con un código de resultado distinto de 0,
    se informa el error `502/-1`, aunque la respuesta HTTP sea exitosa.
  - R10. Si ReportsModule responde con un status HTTP que no es de éxito, se
    informa el error `502/-1`.
  - R11. Si la respuesta de ReportsModule no trae el listado de reportes, o
    lo trae nulo, se informa el error `502/-1`. Un listado vacío no es error:
    la cantidad de reportes es 0 (R6).
  - R12. Si ReportsModule no responde dentro del tiempo máximo configurado,
    se informa el error `504/-1`.
  - R13. Si falla la obtención de los parámetros, o no se obtienen dentro
    del tiempo máximo configurado, se informa el error `500/-2`.
  - R14. ReportsModule se consulta con credenciales propias del sistema, no
    con las del consumidor. Si ReportsModule las rechaza, el consumidor
    recibe el error `502/-1`, no un `401`.
  - R15. El mensaje de error que devuelva ReportsModule no se le transmite al
    consumidor: recibe solo el mensaje de la sección Errores.
  - R16. La consulta exige un token válido de esta API. Si no lo trae, o el
    token no es válido, se informa el error `401/-1`. Este token es distinto
    de las credenciales con las que se consulta ReportsModule (R14).
  - R17. Si la respuesta de ReportsModule no trae código de resultado, no se
    puede leer, trae un reporte sin identificador de reporte o tiene un
    status HTTP de redirección, se informa el error `502/-1`.
- **Resultado:** el consumidor obtiene el resumen. La consulta no modifica
  nada en ningún sistema.
- **Errores:** `401/-1`, `502/-1`, `504/-1`, `500/-2`.

## Reglas generales

Sin reglas generales.

## Errores

| Status | Código | Mensaje | Cuándo ocurre |
|---|---|---|---|
| 502 | -1 | No se pudo obtener el catálogo de reportes | ReportsModule respondió con error, sin el listado de reportes o rechazó las credenciales del sistema, o su respuesta no se puede interpretar (F-01/R9, F-01/R10, F-01/R11, F-01/R14, F-01/R17) |
| 504 | -1 | El catálogo de reportes no respondió a tiempo | ReportsModule no respondió dentro del tiempo máximo configurado (F-01/R12) |
| 500 | -2 | No se pudieron obtener los parámetros | Falló la obtención de los parámetros o no terminó dentro del tiempo máximo configurado (F-01/R13) |
| 401 | -1 | No autorizado | La consulta no trae un token válido de esta API (F-01/R16) |
| 403 | -1 | Acceso denegado | El framework deniega el acceso |
| 404 | -1 | Recurso no encontrado | La ruta consultada no existe |
| 405 | -1 | Método no permitido | La ruta existe, pero no admite el método usado |
| 422 | -1 | Datos de entrada inválidos: {campos} | El framework rechaza la consulta por datos mal formados |
| 400 | -1 | Solicitud rechazada | El framework rechaza la consulta con un 4xx que no tiene entrada propia |
| 500 | -1 | Error interno | Falla no prevista |
