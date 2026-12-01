import psycopg

from api import crear_app


def crear_usuario(
    client,
    nombre="Ana Beltrán",
    email="ana.beltran@ejemplo.com",
    rol="Administrador",
):
    return client.post(
        "/api/usuarios",
        json={"nombre": nombre, "email": email, "rol": rol},
    )


def test_health(client):
    respuesta = client.get("/health")

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {"status": "ok"}


def test_listar_usuarios_vacio(client):
    respuesta = client.get("/api/usuarios")

    assert respuesta.status_code == 200
    assert respuesta.get_json() == []


def test_crear_usuario_normaliza_datos(client):
    respuesta = crear_usuario(
        client,
        nombre="  Ana Beltrán  ",
        email="  ANA.BELTRAN@EJEMPLO.COM  ",
    )

    assert respuesta.status_code == 201
    assert respuesta.get_json() == {
        "id": 1,
        "nombre": "Ana Beltrán",
        "email": "ana.beltran@ejemplo.com",
        "rol": "Administrador",
    }


def test_crear_usuario_sin_rol_usa_lector(client):
    respuesta = client.post(
        "/api/usuarios",
        json={"nombre": "Ana", "email": "ana@ejemplo.com"},
    )

    assert respuesta.status_code == 201
    assert respuesta.get_json()["rol"] == "Lector"


def test_crear_usuario_invalido(client):
    respuesta = client.post(
        "/api/usuarios",
        json={"nombre": "   ", "email": "sin-arroba"},
    )

    assert respuesta.status_code == 400
    assert respuesta.get_json() == {
        "error": "Revisá los datos ingresados.",
        "campos": {
            "nombre": "Ingresá un nombre.",
            "email": "Ingresá un email válido.",
        },
    }


def test_crear_email_duplicado(client):
    crear_usuario(client, email="ana@ejemplo.com")

    respuesta = crear_usuario(
        client,
        nombre="Otra Ana",
        email="ANA@ejemplo.com",
    )

    assert respuesta.status_code == 409
    assert respuesta.get_json()["error"] == (
        "Ya existe un usuario con ese email."
    )


def test_obtener_usuario(client):
    creado = crear_usuario(client).get_json()

    respuesta = client.get(f"/api/usuarios/{creado['id']}")

    assert respuesta.status_code == 200
    assert respuesta.get_json() == creado


def test_obtener_usuario_inexistente(client):
    respuesta = client.get("/api/usuarios/999")

    assert respuesta.status_code == 404
    assert respuesta.get_json() == {"error": "Usuario no encontrado."}


def test_actualizar_usuario(client):
    creado = crear_usuario(client).get_json()

    respuesta = client.put(
        f"/api/usuarios/{creado['id']}",
        json={
            "nombre": "Ana Beltrán",
            "email": "ana.beltran@ejemplo.com",
            "rol": "Editor",
        },
    )

    assert respuesta.status_code == 200
    assert respuesta.get_json()["rol"] == "Editor"
    assert client.get(f"/api/usuarios/{creado['id']}").get_json()["rol"] == (
        "Editor"
    )


def test_actualizar_usuario_inexistente(client):
    respuesta = client.put(
        "/api/usuarios/999",
        json={"nombre": "Ana", "email": "ana@ejemplo.com"},
    )

    assert respuesta.status_code == 404
    assert respuesta.get_json() == {"error": "Usuario no encontrado."}


def test_actualizar_email_duplicado(client):
    crear_usuario(client, email="ana@ejemplo.com")
    otro = crear_usuario(
        client,
        nombre="Otro",
        email="otro@ejemplo.com",
    ).get_json()

    respuesta = client.put(
        f"/api/usuarios/{otro['id']}",
        json={"nombre": "Otro", "email": "ana@ejemplo.com"},
    )

    assert respuesta.status_code == 409


def test_eliminar_usuario(client):
    creado = crear_usuario(client).get_json()

    respuesta = client.delete(f"/api/usuarios/{creado['id']}")

    assert respuesta.status_code == 204
    assert respuesta.data == b""
    assert client.get(f"/api/usuarios/{creado['id']}").status_code == 404
    assert client.delete(f"/api/usuarios/{creado['id']}").status_code == 404


def test_buscar_por_nombre(client):
    crear_usuario(client, nombre="Ana Beltrán", email="ana@ejemplo.com")
    crear_usuario(client, nombre="Martín Quiroga", email="martin@ejemplo.com")
    crear_usuario(client, nombre="Lucía Ferreyra", email="lucia@ejemplo.com")

    respuesta = client.get("/api/usuarios?nombre=AN")

    assert respuesta.status_code == 200
    assert [usuario["nombre"] for usuario in respuesta.get_json()] == [
        "Ana Beltrán"
    ]
    assert client.get("/api/usuarios?nombre=zzz").get_json() == []


def test_listar_ordena_por_nombre(client):
    crear_usuario(client, nombre="Martín Quiroga", email="martin@ejemplo.com")
    crear_usuario(client, nombre="ana", email="ana@ejemplo.com")
    crear_usuario(client, nombre="Lucía Ferreyra", email="lucia@ejemplo.com")

    nombres = [
        usuario["nombre"]
        for usuario in client.get("/api/usuarios").get_json()
    ]

    assert nombres == ["ana", "Lucía Ferreyra", "Martín Quiroga"]


def test_ruta_inexistente(client):
    respuesta = client.get("/api/no-existe")

    assert respuesta.status_code == 404
    assert respuesta.get_json() == {"error": "Ruta no encontrada."}


def test_store_no_disponible_devuelve_503():
    class StoreCaido:
        def listar(self, nombre=None):
            raise psycopg.OperationalError("sin conexión")

    app = crear_app(StoreCaido(), {"TESTING": True})
    client = app.test_client()

    respuesta = client.get("/api/usuarios")

    assert respuesta.status_code == 503
    assert respuesta.get_json() == {
        "error": "La base de datos no está disponible."
    }
