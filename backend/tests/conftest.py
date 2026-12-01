import os

# Los tests corren sin gunicorn ni modo multiproceso de Prometheus.
os.environ.pop("PROMETHEUS_MULTIPROC_DIR", None)
os.environ.setdefault("CORS_ORIGINS", "*")

import pytest

from api import crear_app
from store import EmailDuplicado


class FakeStore:
    """Store en memoria con el mismo contrato que UsuariosPostgres."""

    def __init__(self, usuarios=None):
        self.usuarios = {}
        for usuario in usuarios or []:
            self.usuarios[usuario["id"]] = dict(usuario)
        self._siguiente_id = max(self.usuarios, default=0) + 1

    def listar(self, nombre=None):
        usuarios = list(self.usuarios.values())
        if nombre:
            buscado = nombre.lower()
            usuarios = [
                usuario
                for usuario in usuarios
                if buscado in usuario["nombre"].lower()
            ]
        return [
            dict(usuario)
            for usuario in sorted(
                usuarios, key=lambda usuario: usuario["nombre"].lower()
            )
        ]

    def obtener(self, usuario_id):
        usuario = self.usuarios.get(usuario_id)
        return dict(usuario) if usuario is not None else None

    def crear(self, datos):
        if any(
            usuario["email"] == datos["email"]
            for usuario in self.usuarios.values()
        ):
            raise EmailDuplicado()
        usuario = {"id": self._siguiente_id, **datos}
        self.usuarios[usuario["id"]] = usuario
        self._siguiente_id += 1
        return dict(usuario)

    def actualizar(self, usuario_id, datos):
        if usuario_id not in self.usuarios:
            return None
        if any(
            otro_id != usuario_id and usuario["email"] == datos["email"]
            for otro_id, usuario in self.usuarios.items()
        ):
            raise EmailDuplicado()
        usuario = {"id": usuario_id, **datos}
        self.usuarios[usuario_id] = usuario
        return dict(usuario)

    def eliminar(self, usuario_id):
        return self.usuarios.pop(usuario_id, None) is not None

    def contar(self):
        return len(self.usuarios)


@pytest.fixture
def store():
    return FakeStore()


@pytest.fixture
def app(store):
    return crear_app(store, {"TESTING": True})


@pytest.fixture
def client(app):
    return app.test_client()
