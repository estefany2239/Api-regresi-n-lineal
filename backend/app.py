
import math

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

# Adaptar Flask para que pueda ejecutarse con Uvicorn
asgi_app = WsgiToAsgi(app)


# ---------- Utilidades ----------

def error(mensaje, codigo):
    return jsonify({"error": mensaje}), codigo


def es_numero(valor):
    # bool es subclase de int en Python; se excluye explícitamente
    return (
        isinstance(valor, (int, float))
        and not isinstance(valor, bool)
        and math.isfinite(valor)
    )


def validar_campos(datos, campos):
    """Devuelve un mensaje de error o None si todos los campos son válidos."""
    if not isinstance(datos, dict):
        return "El cuerpo de la solicitud debe ser un objeto JSON."

    faltantes = [
        c for c in campos
        if c not in datos or datos[c] is None
    ]

    if faltantes:
        return f"Faltan campos obligatorios: {', '.join(faltantes)}."

    no_numericos = [
        c for c in campos
        if not es_numero(datos[c])
    ]

    if no_numericos:
        return (
            f"Los siguientes campos deben ser numéricos: "
            f"{', '.join(no_numericos)}."
        )

    return None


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
        return error(f"No existe el registro con id {registro_id}.", 404)

    return jsonify(registro), 200


@app.post("/datos")
@swag_from(docs.CREAR_DATO)
def crear_dato():
    datos = request.get_json(silent=True)
    mensaje = validar_campos(datos, ["horas", "temperatura"])

    if mensaje:
        return error(mensaje, 400)

    registro = db.crear(datos["horas"], datos["temperatura"])

    return jsonify(registro), 201


@app.put("/datos/<int:registro_id>")
@swag_from(docs.ACTUALIZAR_DATO)
def actualizar_dato(registro_id):
    datos = request.get_json(silent=True)
    mensaje = validar_campos(datos, ["horas", "temperatura"])

    if mensaje:
        return error(mensaje, 400)

    registro = db.actualizar(
        registro_id,
        datos["horas"],
        datos["temperatura"]
    )

    if registro is None:
        return error(f"No existe el registro con id {registro_id}.", 404)

    return jsonify(registro), 200


@app.delete("/datos/<int:registro_id>")
@swag_from(docs.ELIMINAR_DATO)
def eliminar_dato(registro_id):
    if not db.eliminar(registro_id):
        return error(f"No existe el registro con id {registro_id}.", 404)

    return jsonify({
        "mensaje": f"Registro {registro_id} eliminado correctamente."
    }), 200


# ---------- Predicción ----------

@app.post("/predecir")
@swag_from(docs.PREDECIR)
def predecir():
    datos = request.get_json(silent=True)
    mensaje = validar_campos(datos, ["horas_prediccion"])

    if mensaje:
        return error(mensaje, 400)

    registros = db.obtener_todos()

    if len(registros) < 2:
        return error(
            "Se necesitan al menos 2 registros para entrenar el modelo.",
            422
        )

    df = pd.DataFrame(registros)

    if df["horas"].nunique() < 2:
        return error(
            "Se necesitan al menos 2 valores distintos de horas "
            "para entrenar el modelo.",
            422
        )

    X = df[["horas"]]
    y = df["temperatura"]

    modelo = LinearRegression()
    modelo.fit(X, y)

    m = float(modelo.coef_[0])
    b = float(modelo.intercept_)
    r2 = float(modelo.score(X, y))

    horas = datos["horas_prediccion"]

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
