"""Métricas Prometheus de la API del Padrón.

En docker-compose gunicorn corre con varios workers y
PROMETHEUS_MULTIPROC_DIR apunta a un directorio compartido. Cada worker escribe
sus métricas ahí y /metrics las agrega con MultiProcessCollector.
"""
import logging
import os

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)
from prometheus_client.metrics_core import GaugeMetricFamily
from prometheus_client.multiprocess import MultiProcessCollector

log = logging.getLogger(__name__)

OPERACIONES = Counter(
    "padron_usuarios_operaciones_total",
    "Operaciones exitosas sobre usuarios.",
    ["operacion"],
)

# Se crean las tres series en cero al arrancar. Sin esto, la primera operación
# de cada tipo aparece directamente en 1 y increase() no puede ver el salto 0→1.
for _operacion in ("crear", "actualizar", "eliminar"):
    OPERACIONES.labels(operacion=_operacion)

PETICIONES = Counter(
    "padron_http_requests_total",
    "Peticiones HTTP atendidas por la API.",
    ["metodo", "ruta", "estado"],
)

DURACION = Histogram(
    "padron_http_request_duration_seconds",
    "Duración de las peticiones HTTP en segundos.",
    ["metodo", "ruta"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)


def contar_operacion(operacion):
    OPERACIONES.labels(operacion=operacion).inc()


def observar_peticion(metodo, ruta, estado, duracion):
    PETICIONES.labels(metodo=metodo, ruta=ruta, estado=str(estado)).inc()
    DURACION.labels(metodo=metodo, ruta=ruta).observe(duracion)


class _UsuariosRegistrados:
    """Gauge calculado contra la base en cada scrape."""

    def __init__(self, contar_usuarios):
        self._contar_usuarios = contar_usuarios

    def describe(self):
        yield GaugeMetricFamily(
            "padron_usuarios_registrados",
            "Cantidad de usuarios guardados en PostgreSQL.",
        )

    def collect(self):
        try:
            total = self._contar_usuarios()
        except Exception as exc:  # la base puede estar caída
            log.warning("No se pudo calcular padron_usuarios_registrados: %s", exc)
            return
        yield GaugeMetricFamily(
            "padron_usuarios_registrados",
            "Cantidad de usuarios guardados en PostgreSQL.",
            value=total,
        )


def render_metrics(contar_usuarios):
    registro = CollectorRegistry()
    if os.getenv("PROMETHEUS_MULTIPROC_DIR"):
        MultiProcessCollector(registro)
    else:
        for collector in (OPERACIONES, PETICIONES, DURACION):
            registro.register(collector)
    registro.register(_UsuariosRegistrados(contar_usuarios))
    return generate_latest(registro)
