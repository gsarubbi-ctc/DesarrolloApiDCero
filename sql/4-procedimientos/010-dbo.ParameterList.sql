/*
Descripción:
    Lista todos los parámetros de dbo.Parametros, habilitados y deshabilitados.

Consumidores:
    - API DesarrolloApiDCero · GET /resumen

Parámetros:
    Ninguno.

Resultado:
    Una fila por parámetro: nombre, valor, enabled.

Errores:
    Ninguno propio.

Movimientos:
    Ninguno (solo lectura).

Transacción:
    No abre.
*/
CREATE OR ALTER PROCEDURE dbo.ParameterList
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    SELECT nombre, valor, enabled
      FROM dbo.Parametros;
END;
