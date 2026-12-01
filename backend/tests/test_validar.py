import pytest

from api import validar
from store import _escapar_like


def test_validar_normaliza_datos():
    datos, errores = validar({
        "nombre": "  Ana  ",
        "email": " ANA@EJEMPLO.COM ",
        "rol": " Editor ",
    })

    assert errores == {}
    assert datos == {
        "nombre": "Ana",
        "email": "ana@ejemplo.com",
        "rol": "Editor",
    }


def test_validar_rol_por_defecto():
    datos, errores = validar({
        "nombre": "Ana",
        "email": "ana@ejemplo.com",
    })

    assert errores == {}
    assert datos["rol"] == "Lector"


@pytest.mark.parametrize(
    ("datos", "campo"),
    [
        ({}, "nombre"),
        ({"nombre": "   ", "email": "ana@ejemplo.com"}, "nombre"),
        ({"nombre": "Ana", "email": ""}, "email"),
        ({"nombre": "Ana", "email": "sin-arroba"}, "email"),
    ],
)
def test_validar_rechaza_campos_invalidos(datos, campo):
    _, errores = validar(datos)

    assert campo in errores


def test_validar_respeta_longitudes_maximas():
    _, errores = validar({
        "nombre": "a" * 101,
        "email": ("a" * 119) + "@b",
        "rol": "r" * 51,
    })

    assert set(errores) == {"nombre", "email", "rol"}


def test_validar_acepta_datos_que_no_son_dict():
    datos, errores = validar(None)

    assert datos == {"nombre": "", "email": "", "rol": "Lector"}
    assert set(errores) == {"nombre", "email"}


def test_escapar_like_neutraliza_comodines():
    assert _escapar_like("50%_\\") == "50\\%\\_\\\\"
