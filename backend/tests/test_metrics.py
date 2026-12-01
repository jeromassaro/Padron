from prometheus_client.parser import text_string_to_metric_families

from api import crear_app


def _texto_metrics(client):
    respuesta = client.get("/metrics")

    assert respuesta.status_code == 200
    assert respuesta.content_type.startswith("text/plain")
    return respuesta.get_data(as_text=True)


def _buscar(texto, nombre, **etiquetas):
    for familia in text_string_to_metric_families(texto):
        for muestra in familia.samples:
            if muestra.name != nombre:
                continue
            if all(
                muestra.labels.get(clave) == valor
                for clave, valor in etiquetas.items()
            ):
                return muestra.value
    return None


def _crear_usuario(client, email="ana@ejemplo.com"):
    return client.post(
        "/api/usuarios",
        json={"nombre": "Ana", "email": email, "rol": "Lector"},
    ).get_json()


def test_metrics_expone_las_series_de_operaciones(client):
    texto = _texto_metrics(client)

    for operacion in ("crear", "actualizar", "eliminar"):
        assert _buscar(
            texto,
            "padron_usuarios_operaciones_total",
            operacion=operacion,
        ) is not None


def test_metrics_cuentan_operaciones_exitosas(client):
    antes = _texto_metrics(client)
    bases = {
        operacion: _buscar(
            antes,
            "padron_usuarios_operaciones_total",
            operacion=operacion,
        )
        or 0.0
        for operacion in ("crear", "actualizar", "eliminar")
    }

    usuario = _crear_usuario(client)
    client.put(
        f"/api/usuarios/{usuario['id']}",
        json={
            "nombre": "Ana",
            "email": "ana@ejemplo.com",
            "rol": "Editor",
        },
    )
    client.delete(f"/api/usuarios/{usuario['id']}")

    despues = _texto_metrics(client)
    for operacion in ("crear", "actualizar", "eliminar"):
        assert _buscar(
            despues,
            "padron_usuarios_operaciones_total",
            operacion=operacion,
        ) == bases[operacion] + 1


def test_metrics_no_cuentan_operaciones_fallidas(client):
    antes = _texto_metrics(client)
    base = _buscar(
        antes,
        "padron_usuarios_operaciones_total",
        operacion="crear",
    ) or 0.0

    client.post("/api/usuarios", json={"nombre": "", "email": "mal"})

    despues = _texto_metrics(client)
    assert _buscar(
        despues,
        "padron_usuarios_operaciones_total",
        operacion="crear",
    ) == base


def test_metrics_gauge_refleja_usuarios_registrados(client):
    assert _buscar(
        _texto_metrics(client), "padron_usuarios_registrados"
    ) == 0.0

    usuario = _crear_usuario(client)
    assert _buscar(
        _texto_metrics(client), "padron_usuarios_registrados"
    ) == 1.0

    client.delete(f"/api/usuarios/{usuario['id']}")
    assert _buscar(
        _texto_metrics(client), "padron_usuarios_registrados"
    ) == 0.0


def test_metrics_registran_peticiones_http(client):
    antes = _texto_metrics(client)
    base = _buscar(
        antes,
        "padron_http_requests_total",
        metodo="GET",
        ruta="/health",
        estado="200",
    ) or 0.0

    client.get("/health")

    despues = _texto_metrics(client)
    assert _buscar(
        despues,
        "padron_http_requests_total",
        metodo="GET",
        ruta="/health",
        estado="200",
    ) == base + 1


def test_metrics_no_cuenta_su_propia_ruta(client):
    _texto_metrics(client)
    texto = _texto_metrics(client)

    assert _buscar(
        texto,
        "padron_http_requests_total",
        metodo="GET",
        ruta="/metrics",
    ) is None


def test_metrics_sigue_respondiendo_si_la_base_falla():
    class StoreCaido:
        def contar(self):
            raise RuntimeError("sin conexión")

    app = crear_app(StoreCaido(), {"TESTING": True})
    client = app.test_client()

    respuesta = client.get("/metrics")

    assert respuesta.status_code == 200
    assert "padron_usuarios_registrados" not in respuesta.get_data(as_text=True)
