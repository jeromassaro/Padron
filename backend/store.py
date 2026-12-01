"""Acceso a PostgreSQL para la API del Padrón.

Concentra el esquema, la semilla y las consultas. La API solo conoce esta
interfaz, así que los tests pueden reemplazarla por un store en memoria.
"""
import logging
import os
import time
from contextlib import contextmanager

import psycopg
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row

log = logging.getLogger(__name__)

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


def crear_store(dsn=None, reintentos=None, espera=None):
    dsn = dsn or DATABASE_URL
    reintentos = DB_CONNECT_RETRIES if reintentos is None else reintentos
    espera = DB_CONNECT_DELAY if espera is None else espera

    for intento in range(1, reintentos + 1):
        try:
            return UsuariosPostgres(dsn)
        except psycopg.OperationalError:
            if intento == reintentos:
                raise
            log.warning(
                "PostgreSQL no disponible (intento %s/%s). Reintentando en %ss.",
                intento,
                reintentos,
                espera,
            )
            time.sleep(espera)
