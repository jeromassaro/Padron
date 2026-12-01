"""Fábrica de la aplicación Flask del Padrón.

Las rutas reciben un store por inyección de dependencias. En producción se usa
UsuariosPostgres; en los tests, un store en memoria.
"""
import os
import time

import psycopg
from flask import Flask, g, jsonify, request
from flask_cors import CORS
from prometheus_client import CONTENT_TYPE_LATEST

from metrics import contar_operacion, observar_peticion, render_metrics
from store import EmailDuplicado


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


def crear_app(store, config=None):
    app = Flask(__name__)
    if config:
        app.config.update(config)
    CORS(app, origins=os.getenv("CORS_ORIGINS", "*").split(","))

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
            request.method,
            ruta,
            respuesta.status_code,
            time.perf_counter() - inicio,
        )
        return respuesta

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

    return app
