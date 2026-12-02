import os
import sqlite3

# En Render, DB_PATH puede apuntar a un disco persistente (ej. /var/data/datos.db)
DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(__file__), "datos.db"))


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    directorio = os.path.dirname(DB_PATH)
    if directorio:
        os.makedirs(directorio, exist_ok=True)
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS registros (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                horas REAL NOT NULL,
                temperatura REAL NOT NULL
            )
            """
        )


def obtener_todos():
    with get_connection() as conn:
        filas = conn.execute("SELECT id, horas, temperatura FROM registros ORDER BY id").fetchall()
    return [dict(f) for f in filas]


def obtener_por_id(registro_id):
    with get_connection() as conn:
        fila = conn.execute(
            "SELECT id, horas, temperatura FROM registros WHERE id = ?", (registro_id,)
        ).fetchone()
    return dict(fila) if fila else None


def crear(horas, temperatura):
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO registros (horas, temperatura) VALUES (?, ?)", (horas, temperatura)
        )
        nuevo_id = cur.lastrowid
    return obtener_por_id(nuevo_id)


def actualizar(registro_id, horas, temperatura):
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE registros SET horas = ?, temperatura = ? WHERE id = ?",
            (horas, temperatura, registro_id),
        )
        if cur.rowcount == 0:
            return None
    return obtener_por_id(registro_id)


def eliminar(registro_id):
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM registros WHERE id = ?", (registro_id,))
    return cur.rowcount > 0
