
import os
import math
import json
import pickle
import hashlib

import pandas as pd
from asgiref.wsgi import WsgiToAsgi
from flasgger import Swagger, swag_from
from flask import Flask, jsonify, request
from sklearn.linear_model import LinearRegression
from werkzeug.exceptions import HTTPException

import database as db
import swagger_docs as docs


# ---------- Configuración de Flask ----------

app = Flask(__name__)
app.json.sort_keys = False

Swagger(
    app,
    config=docs.SWAGGER_CONFIG,
    template=docs.SWAGGER_TEMPLATE
)

db.init_db()

# Adaptar Flask para ejecutarse con Uvicorn
asgi_app = WsgiToAsgi(app)


# ---------- Configuración de Pickle ----------

RUTA_MODELO = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "modelo_regresion.pkl"
)


# ---------- Utilidades ----------

def error(mensaje, codigo):
    return jsonify({"error": mensaje}), codigo


def es_numero(valor):
    return (
        isinstance(valor, (int, float))
        and not isinstance(valor, bool)
        and math.isfinite(valor)
    )


def validar_campos(datos, campos):
    """Valida los campos obligatorios y sus tipos."""

    if not isinstance(datos, dict):
        return "El cuerpo de la solicitud debe ser un objeto JSON."

    faltantes = [
        campo for campo in campos
        if campo not in datos or datos[campo] is None
    ]

    if faltantes:
        return f"Faltan campos obligatorios: {', '.join(faltantes)}."

    no_numericos = [
        campo for campo in campos
        if not es_numero(datos[campo])
    ]

    if no_numericos:
        return (
            "Los siguientes campos deben ser numéricos: "
            f"{', '.join(no_numericos)}."
        )

    return None


# ---------- Entrenamiento y almacenamiento del modelo ----------

def obtener_modelo(registros):
    """
    Carga el modelo guardado si los datos no han cambiado.
    Si los datos cambiaron, entrena y guarda un nuevo modelo.
    """

    firma_datos = hashlib.sha256(
        json.dumps(
            registros,
            sort_keys=True
        ).encode("utf-8")
    ).hexdigest()

    # Intentar cargar el modelo existente
    if os.path.exists(RUTA_MODELO):
        try:
            with open(RUTA_MODELO, "rb") as archivo:
                guardado = pickle.load(archivo)

            if guardado["firma"] == firma_datos:
                return guardado["modelo"], False

        except (
            OSError,
            pickle.PickleError,
            EOFError,
            KeyError,
            TypeError,
            ValueError
        ):
            app.logger.warning(
                "No se pudo cargar el modelo guardado. "
                "Se entrenará uno nuevo."
            )

    # Entrenar un nuevo modelo
    df = pd.DataFrame(registros)

    X = df[["horas"]]
    y = df["temperatura"]

    modelo = LinearRegression()
    modelo.fit(X, y)

    # Guardar el modelo y la firma de los datos
    guardado = {
        "modelo": modelo,
        "firma": firma_datos
    }

    ruta_temporal = RUTA_MODELO + ".tmp"

    with open(ruta_temporal, "wb") as archivo:
        pickle.dump(guardado, archivo)

    os.replace(ruta_temporal, RUTA_MODELO)

    return modelo, True


# ---------- CRUD ----------

@app.get("/datos")
@swag_from(docs.LISTAR_DATOS)
def listar_datos():
    return jsonify(db.obtener_todos()), 200


@app.get("/datos/<int:registro_id>")
@swag_from(docs.OBTENER_DATO)
def obtener_dato(registro_id):
    registro = db.obtener_por_id(registro_id)

    if registro is None:
        return error(
            f"No existe el registro con id {registro_id}.",
            404
        )

    return jsonify(registro), 200


@app.post("/datos")
@swag_from(docs.CREAR_DATO)
def crear_dato():
    datos = request.get_json(silent=True)

    mensaje = validar_campos(
        datos,
        ["horas", "temperatura"]
    )

    if mensaje:
        return error(mensaje, 400)

    registro = db.crear(
        datos["horas"],
        datos["temperatura"]
    )

    return jsonify(registro), 201


@app.put("/datos/<int:registro_id>")
@swag_from(docs.ACTUALIZAR_DATO)
def actualizar_dato(registro_id):
    datos = request.get_json(silent=True)

    mensaje = validar_campos(
        datos,
        ["horas", "temperatura"]
    )

    if mensaje:
        return error(mensaje, 400)

    registro = db.actualizar(
        registro_id,
        datos["horas"],
        datos["temperatura"]
    )

    if registro is None:
        return error(
            f"No existe el registro con id {registro_id}.",
            404
        )

    return jsonify(registro), 200


@app.delete("/datos/<int:registro_id>")
@swag_from(docs.ELIMINAR_DATO)
def eliminar_dato(registro_id):
    if not db.eliminar(registro_id):
        return error(
            f"No existe el registro con id {registro_id}.",
            404
        )

    return jsonify({
        "mensaje": f"Registro {registro_id} eliminado correctamente."
    }), 200


# ---------- Estado del modelo ----------

@app.get("/modelo")
def consultar_modelo():
    """
    Consulta si existe un modelo Pickle guardado.
    """

    if not os.path.exists(RUTA_MODELO):
        return jsonify({
            "modelo_guardado": False,
            "archivo": "modelo_regresion.pkl",
            "mensaje": "Todavía no se ha entrenado ningún modelo."
        }), 200

    return jsonify({
        "modelo_guardado": True,
        "archivo": "modelo_regresion.pkl",
        "mensaje": "Existe un modelo entrenado y guardado."
    }), 200


# ---------- Predicción ----------

@app.post("/predecir")
@swag_from(docs.PREDECIR)
def predecir():
    datos = request.get_json(silent=True)

    mensaje = validar_campos(
        datos,
        ["horas_prediccion"]
    )

    if mensaje:
        return error(mensaje, 400)

    registros = db.obtener_todos()

    if len(registros) < 2:
        return error(
            "Se necesitan al menos 2 registros "
            "para entrenar el modelo.",
            422
        )

    df = pd.DataFrame(registros)

    if df["horas"].nunique() < 2:
        return error(
            "Se necesitan al menos 2 valores distintos "
            "de horas para entrenar el modelo.",
            422
        )

    # Obtener el modelo guardado o entrenar uno nuevo
    modelo, modelo_entrenado = obtener_modelo(registros)

    # Obtener los parámetros del modelo
    m = float(modelo.coef_[0])
    b = float(modelo.intercept_)
    r2 = float(modelo.score(
        df[["horas"]],
        df["temperatura"]
    ))

    horas = datos["horas_prediccion"]

    # Realizar la predicción
    prediccion = float(
        modelo.predict(
            pd.DataFrame({"horas": [horas]})
        )[0]
    )

    return jsonify({
        "registros_utilizados": len(registros),
        "pendiente": round(m, 4),
        "intercepto": round(b, 4),
        "ecuacion": f"Y = {b:.2f} + {m:.2f}X",
        "r2": round(r2, 4),
        "horas_prediccion": horas,
        "temperatura_estimada": round(prediccion, 2),
        "modelo_entrenado": modelo_entrenado,
        "archivo_modelo": "modelo_regresion.pkl"
    }), 200


# ---------- Manejo de errores en JSON ----------

@app.errorhandler(HTTPException)
def manejar_http(e):
    return error(e.description, e.code)


@app.errorhandler(Exception)
def manejar_excepcion(e):
    app.logger.exception(e)
    return error("Error interno del servidor.", 500)


# ---------- Ejecución tradicional de Flask ----------

if __name__ == "__main__":
    app.run(debug=True)
