"""Catálogo de errores que salen del programa y excepción base `ErrorApp`."""

from enum import Enum, unique


@unique
class CodigoError(Enum):
    """Errores publicados: status HTTP + código negativo + mensaje.

    El par (status, código) identifica al error y no cambia de significado ni
    se reutiliza. Los códigos de cada status se numeran desde -1.
    """

    # Errores del proyecto, definidos en el funcional (sección Errores).
    CATALOGO_REPORTES_NO_DISPONIBLE = (
        502,
        -1,
        "No se pudo obtener el catálogo de reportes",
    )
    CATALOGO_REPORTES_SIN_RESPUESTA = (
        504,
        -1,
        "El catálogo de reportes no respondió a tiempo",
    )
    PARAMETROS_NO_DISPONIBLES = (500, -2, "No se pudieron obtener los parámetros")
    # Errores que responde el framework.
    NO_AUTORIZADO = (401, -1, "No autorizado")
    PROHIBIDO = (403, -1, "Acceso denegado")
    NO_ENCONTRADO = (404, -1, "Recurso no encontrado")
    METODO_NO_PERMITIDO = (405, -1, "Método no permitido")
    VALIDACION = (422, -1, "Datos de entrada inválidos: {campos}")
    INTERNO = (500, -1, "Error interno")
    # 4xx del framework sin entrada propia: la respuesta conserva su status real.
    SOLICITUD_RECHAZADA = (400, -1, "Solicitud rechazada")

    def __init__(self, status_http: int, codigo: int, mensaje: str) -> None:
        self.status_http = status_http
        self.codigo = codigo
        self.mensaje = mensaje


class ErrorApp(Exception):
    """Error que sale del programa: su entrada del catálogo y el mensaje armado."""

    def __init__(self, error: CodigoError, **parametros: object) -> None:
        self.error = error
        self.mensaje = error.mensaje.format(**parametros)
        super().__init__(f"{error.status_http}/{error.codigo}: {self.mensaje}")
