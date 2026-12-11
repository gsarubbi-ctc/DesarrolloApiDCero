"""Catálogo de errores."""

from desarrollo_api_dcero.errores import CodigoError


def test_errores_pares_status_codigo_sin_repetir() -> None:
    # __members__ incluye los alias que Enum esconde al iterar.
    pares = [(e.status_http, e.codigo) for e in CodigoError.__members__.values()]
    assert len(pares) == len(set(pares))


def test_errores_codigos_negativos() -> None:
    assert all(e.codigo < 0 for e in CodigoError)


def test_errores_catalogo_coincide_con_el_funcional() -> None:
    esperado = {
        (502, -1): "No se pudo obtener el catálogo de reportes",
        (504, -1): "El catálogo de reportes no respondió a tiempo",
        (500, -2): "No se pudieron obtener los parámetros",
        (401, -1): "No autorizado",
        (403, -1): "Acceso denegado",
        (404, -1): "Recurso no encontrado",
        (405, -1): "Método no permitido",
        (422, -1): "Datos de entrada inválidos: {campos}",
        (400, -1): "Solicitud rechazada",
        (500, -1): "Error interno",
    }
    catalogo = {(e.status_http, e.codigo): e.mensaje for e in CodigoError}
    assert len(CodigoError) == 10
    assert catalogo == esperado
