"""API de usuarios - DiploDevOps (versión 3: PostgreSQL).

Los datos viven en PostgreSQL. La clase UsuariosPostgres concentra todo el
acceso a datos, así que las rutas no saben cómo se persiste la información.

La tabla se crea al arrancar y se siembra con tres usuarios solo si está vacía.
El volumen padron-data de docker-compose conserva los datos aunque el
contenedor se elimine y se vuelva a levantar.
"""
import os
import time
from contextlib import contextmanager

import psycopg
from flask import Flask, g, jsonify, request
from flask_cors import CORS
from prometheus_client import CONTENT_TYPE_LATEST
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row

from metrics import contar_operacion, observar_peticion, render_metrics

app = Flask(__name__)
CORS(app, origins=os.getenv("CORS_ORIGINS", "*").split(","))

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://padron:padron@localhost:5432/padron"
)
DB_CONNECT_RETRIES = int(os.getenv("DB_CONNECT_RETRIES", "10"))
DB_CONNECT_DELAY = float(os.getenv("DB_CONNECT_DELAY", "2"))

TABLA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    rol VARCHAR(50) NOT NULL DEFAULT 'Lector'
)
"""

# Datos de ejemplo para ver la página con contenido desde el primer arranque.
SEMILLA = [
    ("Ana Beltrán", "ana.beltran@ejemplo.com", "Administrador"),
    ("Martín Quiroga", "martin.quiroga@ejemplo.com", "Editor"),
    ("Lucía Ferreyra", "lucia.ferreyra@ejemplo.com", "Lector"),
]


class EmailDuplicado(Exception):
    pass


class UsuariosPostgres:
    def __init__(self, dsn):
        self._dsn = dsn
        self._crear_esquema()

    @contextmanager
    def _conexion(self):
        with psycopg.connect(
            self._dsn, row_factory=dict_row, connect_timeout=5
        ) as conexion:
            yield conexion

    def _crear_esquema(self):
        with self._conexion() as conexion, conexion.cursor() as cursor:
            # Serializa la inicialización entre los workers de gunicorn: si dos
            # arrancan a la vez, uno espera al otro antes de sembrar la tabla.
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", (7281,))
            cursor.execute(TABLA)
            cursor.execute("SELECT COUNT(*) AS total FROM usuarios")
            if cursor.fetchone()["total"] == 0:
                cursor.executemany(
                    "INSERT INTO usuarios (nombre, email, rol) VALUES (%s, %s, %s)",
                    SEMILLA,
                )

    def listar(self, nombre=None):
        consulta = "SELECT id, nombre, email, rol FROM usuarios"
        parametros = ()
        if nombre:
            consulta += " WHERE nombre ILIKE %s"
            parametros = (f"%{_escapar_like(nombre)}%",)
        consulta += " ORDER BY lower(nombre)"
        with self._conexion() as conexion, conexion.cursor() as cursor:
            cursor.execute(consulta, parametros)
            return cursor.fetchall()

    def obtener(self, usuario_id):
        with self._conexion() as conexion, conexion.cursor() as cursor:
            cursor.execute(
                "SELECT id, nombre, email, rol FROM usuarios WHERE id = %s",
                (usuario_id,),
            )
            return cursor.fetchone()

    def crear(self, datos):
        try:
            with self._conexion() as conexion, conexion.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO usuarios (nombre, email, rol)
                    VALUES (%s, %s, %s)
                    RETURNING id, nombre, email, rol
                    """,
                    (datos["nombre"], datos["email"], datos["rol"]),
                )
                return cursor.fetchone()
        except UniqueViolation as exc:
            raise EmailDuplicado() from exc

    def actualizar(self, usuario_id, datos):
        try:
            with self._conexion() as conexion, conexion.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE usuarios
                    SET nombre = %s, email = %s, rol = %s
                    WHERE id = %s
                    RETURNING id, nombre, email, rol
                    """,
                    (datos["nombre"], datos["email"], datos["rol"], usuario_id),
                )
                return cursor.fetchone()
        except UniqueViolation as exc:
            raise EmailDuplicado() from exc

    def eliminar(self, usuario_id):
        with self._conexion() as conexion, conexion.cursor() as cursor:
            cursor.execute(
                "DELETE FROM usuarios WHERE id = %s RETURNING id", (usuario_id,)
            )
            return cursor.fetchone() is not None

    def contar(self):
        with self._conexion() as conexion, conexion.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS total FROM usuarios")
            return cursor.fetchone()["total"]


def _escapar_like(texto):
    """Neutraliza los comodines de LIKE para buscar el texto tal cual."""
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def crear_store():
    for intento in range(1, DB_CONNECT_RETRIES + 1):
        try:
            return UsuariosPostgres(DATABASE_URL)
        except psycopg.OperationalError:
            if intento == DB_CONNECT_RETRIES:
                raise
            app.logger.warning(
                "PostgreSQL no disponible (intento %s/%s). Reintentando en %ss.",
                intento,
                DB_CONNECT_RETRIES,
                DB_CONNECT_DELAY,
            )
            time.sleep(DB_CONNECT_DELAY)


store = crear_store()


@app.before_request
def iniciar_medicion():
    g.inicio_peticion = time.perf_counter()


@app.after_request
def registrar_metricas(respuesta):
    if request.path == "/metrics":
        return respuesta
    inicio = getattr(g, "inicio_peticion", None)
    if inicio is None:
        return respuesta
    ruta = request.url_rule.rule if request.url_rule else "unmatched"
    observar_peticion(
        request.method, ruta, respuesta.status_code, time.perf_counter() - inicio
    )
    return respuesta


def validar(datos):
    """Devuelve (datos_limpios, errores_por_campo)."""
    if not isinstance(datos, dict):
        datos = {}
    nombre = str(datos.get("nombre") or "").strip()
    email = str(datos.get("email") or "").strip().lower()
    rol = str(datos.get("rol") or "").strip() or "Lector"

    errores = {}
    if not nombre:
        errores["nombre"] = "Ingresá un nombre."
    elif len(nombre) > 100:
        errores["nombre"] = "El nombre no puede superar los 100 caracteres."
    if not email or "@" not in email or len(email) > 120:
        errores["email"] = "Ingresá un email válido."
    if len(rol) > 50:
        errores["rol"] = "El rol no puede superar los 50 caracteres."

    return {"nombre": nombre, "email": email, "rol": rol}, errores


def error_validacion(errores):
    return jsonify({"error": "Revisá los datos ingresados.", "campos": errores}), 400


def error_email():
    return jsonify({
        "error": "Ya existe un usuario con ese email.",
        "campos": {"email": "Ya existe un usuario con ese email."},
    }), 409


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/metrics")
def metricas():
    return app.response_class(
        render_metrics(store.contar), content_type=CONTENT_TYPE_LATEST
    )


@app.get("/api/usuarios")
def listar_usuarios():
    nombre = request.args.get("nombre", "").strip()
    return jsonify(store.listar(nombre or None))


@app.get("/api/usuarios/<int:usuario_id>")
def obtener_usuario(usuario_id):
    usuario = store.obtener(usuario_id)
    if usuario is None:
        return jsonify({"error": "Usuario no encontrado."}), 404
    return jsonify(usuario)


@app.post("/api/usuarios")
def crear_usuario():
    datos, errores = validar(request.get_json(silent=True))
    if errores:
        return error_validacion(errores)
    try:
        usuario = store.crear(datos)
    except EmailDuplicado:
        return error_email()
    contar_operacion("crear")
    return jsonify(usuario), 201


@app.put("/api/usuarios/<int:usuario_id>")
def actualizar_usuario(usuario_id):
    datos, errores = validar(request.get_json(silent=True))
    if errores:
        return error_validacion(errores)
    try:
        usuario = store.actualizar(usuario_id, datos)
    except EmailDuplicado:
        return error_email()
    if usuario is None:
        return jsonify({"error": "Usuario no encontrado."}), 404
    contar_operacion("actualizar")
    return jsonify(usuario)


@app.delete("/api/usuarios/<int:usuario_id>")
def eliminar_usuario(usuario_id):
    if not store.eliminar(usuario_id):
        return jsonify({"error": "Usuario no encontrado."}), 404
    contar_operacion("eliminar")
    return "", 204


@app.errorhandler(psycopg.OperationalError)
def error_base_de_datos(exc):
    app.logger.error("Error de conexión a PostgreSQL: %s", exc)
    return jsonify({"error": "La base de datos no está disponible."}), 503


@app.errorhandler(404)
def no_encontrado(_):
    return jsonify({"error": "Ruta no encontrada."}), 404


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
