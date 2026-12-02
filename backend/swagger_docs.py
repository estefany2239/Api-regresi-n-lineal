"""Documentación Swagger (OpenAPI 2.0) de la API, usada por Flasgger.

Se mantiene separada de app.py para no mezclar la documentación con la lógica.
"""

TAG_DATOS = "Datos (CRUD)"
TAG_PREDICCION = "Predicción"

# ---------- Configuración general ----------

SWAGGER_CONFIG = {
    "title": "API de Regresión Lineal",
    "headers": [],
    "specs": [
        {
            "endpoint": "apispec",
            "route": "/apispec.json",
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/apidocs/",
}

SWAGGER_TEMPLATE = {
    "swagger": "2.0",
    "info": {
        "title": "API de Regresión Lineal",
        "description": (
            "API REST para gestionar registros de **horas** y **temperatura** "
            "almacenados en SQLite y entrenar un modelo de regresión lineal simple "
            "(scikit-learn) que estima la temperatura a partir de las horas.\n\n"
            "Todos los errores se devuelven en formato JSON: `{\"error\": \"mensaje\"}`."
        ),
        "version": "1.0.0",
    },
    "consumes": ["application/json"],
    "produces": ["application/json"],
    "tags": [
        {"name": TAG_DATOS, "description": "Consultar, crear, actualizar y eliminar registros."},
        {"name": TAG_PREDICCION, "description": "Entrenar el modelo y estimar la temperatura."},
    ],
    "definitions": {
        "Registro": {
            "type": "object",
            "properties": {
                "id": {"type": "integer", "example": 1},
                "horas": {"type": "number", "example": 2.5},
                "temperatura": {"type": "number", "example": 18.3},
            },
        },
        "RegistroEntrada": {
            "type": "object",
            "required": ["horas", "temperatura"],
            "properties": {
                "horas": {"type": "number", "description": "Horas (numérico).", "example": 2.5},
                "temperatura": {
                    "type": "number",
                    "description": "Temperatura registrada (numérico).",
                    "example": 18.3,
                },
            },
        },
        "PrediccionEntrada": {
            "type": "object",
            "required": ["horas_prediccion"],
            "properties": {
                "horas_prediccion": {
                    "type": "number",
                    "description": "Horas para las que se desea estimar la temperatura.",
                    "example": 5,
                }
            },
        },
        "PrediccionRespuesta": {
            "type": "object",
            "properties": {
                "registros_utilizados": {"type": "integer", "example": 4},
                "pendiente": {"type": "number", "example": 1.52},
                "intercepto": {"type": "number", "example": 14.8},
                "ecuacion": {"type": "string", "example": "Y = 14.80 + 1.52X"},
                "r2": {"type": "number", "example": 0.9876},
                "horas_prediccion": {"type": "number", "example": 5},
                "temperatura_estimada": {"type": "number", "example": 22.4},
            },
        },
        "Mensaje": {
            "type": "object",
            "properties": {
                "mensaje": {"type": "string", "example": "Registro 1 eliminado correctamente."}
            },
        },
        "Error": {
            "type": "object",
            "properties": {"error": {"type": "string", "example": "Descripción del error."}},
        },
    },
}

# ---------- Piezas reutilizables ----------

_PARAM_ID = {
    "name": "registro_id",
    "in": "path",
    "type": "integer",
    "required": True,
    "description": "Identificador del registro.",
    "example": 1,
}

_PARAM_BODY_REGISTRO = {
    "name": "body",
    "in": "body",
    "required": True,
    "description": "Datos del registro. Ambos campos son obligatorios y numéricos.",
    "schema": {"$ref": "#/definitions/RegistroEntrada"},
}


def _error(descripcion, ejemplo):
    return {
        "description": descripcion,
        "schema": {"$ref": "#/definitions/Error"},
        "examples": {"application/json": {"error": ejemplo}},
    }


_ERROR_400_REGISTRO = _error(
    "Solicitud inválida: el cuerpo no es un objeto JSON, faltan campos o no son numéricos.",
    "Faltan campos obligatorios: temperatura.",
)
_ERROR_404 = _error("No existe un registro con ese id.", "No existe el registro con id 99.")
_ERROR_500 = _error("Error interno del servidor.", "Error interno del servidor.")

_REGISTRO_EJEMPLO = {"id": 1, "horas": 2.5, "temperatura": 18.3}

# ---------- Especificaciones por endpoint ----------

LISTAR_DATOS = {
    "tags": [TAG_DATOS],
    "summary": "Consultar todos los registros",
    "description": "Devuelve la lista completa de registros ordenada por id.",
    "responses": {
        "200": {
            "description": "Lista de registros (puede estar vacía).",
            "schema": {"type": "array", "items": {"$ref": "#/definitions/Registro"}},
            "examples": {
                "application/json": [
                    _REGISTRO_EJEMPLO,
                    {"id": 2, "horas": 4, "temperatura": 21.1},
                ]
            },
        },
        "500": _ERROR_500,
    },
}

OBTENER_DATO = {
    "tags": [TAG_DATOS],
    "summary": "Consultar un registro específico",
    "description": "Devuelve el registro cuyo id se indica en la ruta.",
    "parameters": [_PARAM_ID],
    "responses": {
        "200": {
            "description": "Registro encontrado.",
            "schema": {"$ref": "#/definitions/Registro"},
            "examples": {"application/json": _REGISTRO_EJEMPLO},
        },
        "404": _ERROR_404,
        "500": _ERROR_500,
    },
}

CREAR_DATO = {
    "tags": [TAG_DATOS],
    "summary": "Crear un registro",
    "description": (
        "Crea un nuevo registro.\n\n"
        "Ejemplo de solicitud:\n\n"
        "```json\n{\"horas\": 2.5, \"temperatura\": 18.3}\n```"
    ),
    "parameters": [_PARAM_BODY_REGISTRO],
    "responses": {
        "201": {
            "description": "Registro creado. Devuelve el registro con su id asignado.",
            "schema": {"$ref": "#/definitions/Registro"},
            "examples": {"application/json": _REGISTRO_EJEMPLO},
        },
        "400": _ERROR_400_REGISTRO,
        "500": _ERROR_500,
    },
}

ACTUALIZAR_DATO = {
    "tags": [TAG_DATOS],
    "summary": "Actualizar un registro",
    "description": (
        "Reemplaza los valores de horas y temperatura del registro indicado.\n\n"
        "Ejemplo de solicitud:\n\n"
        "```json\n{\"horas\": 3, \"temperatura\": 19.5}\n```"
    ),
    "parameters": [_PARAM_ID, _PARAM_BODY_REGISTRO],
    "responses": {
        "200": {
            "description": "Registro actualizado.",
            "schema": {"$ref": "#/definitions/Registro"},
            "examples": {"application/json": {"id": 1, "horas": 3, "temperatura": 19.5}},
        },
        "400": _ERROR_400_REGISTRO,
        "404": _ERROR_404,
        "500": _ERROR_500,
    },
}

ELIMINAR_DATO = {
    "tags": [TAG_DATOS],
    "summary": "Eliminar un registro",
    "description": "Elimina el registro cuyo id se indica en la ruta.",
    "parameters": [_PARAM_ID],
    "responses": {
        "200": {
            "description": "Registro eliminado.",
            "schema": {"$ref": "#/definitions/Mensaje"},
            "examples": {"application/json": {"mensaje": "Registro 1 eliminado correctamente."}},
        },
        "404": _ERROR_404,
        "500": _ERROR_500,
    },
}

PREDECIR = {
    "tags": [TAG_PREDICCION],
    "summary": "Entrenar el modelo y realizar una predicción",
    "description": (
        "Entrena una regresión lineal simple (temperatura en función de horas) con "
        "**todos** los registros almacenados y estima la temperatura para "
        "`horas_prediccion`.\n\n"
        "Requisitos: al menos 2 registros y al menos 2 valores distintos de horas.\n\n"
        "Ejemplo de solicitud:\n\n"
        "```json\n{\"horas_prediccion\": 5}\n```"
    ),
    "parameters": [
        {
            "name": "body",
            "in": "body",
            "required": True,
            "description": "Horas para la predicción (numérico).",
            "schema": {"$ref": "#/definitions/PrediccionEntrada"},
        }
    ],
    "responses": {
        "200": {
            "description": "Modelo entrenado y predicción calculada.",
            "schema": {"$ref": "#/definitions/PrediccionRespuesta"},
            "examples": {
                "application/json": {
                    "registros_utilizados": 4,
                    "pendiente": 1.52,
                    "intercepto": 14.8,
                    "ecuacion": "Y = 14.80 + 1.52X",
                    "r2": 0.9876,
                    "horas_prediccion": 5,
                    "temperatura_estimada": 22.4,
                }
            },
        },
        "400": _error(
            "Solicitud inválida: falta `horas_prediccion` o no es numérico.",
            "Faltan campos obligatorios: horas_prediccion.",
        ),
        "422": _error(
            "No hay datos suficientes para entrenar el modelo "
            "(menos de 2 registros o menos de 2 valores distintos de horas).",
            "Se necesitan al menos 2 registros para entrenar el modelo.",
        ),
        "500": _ERROR_500,
    },
}
