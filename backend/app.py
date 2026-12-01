"""Punto de entrada de la API del Padrón.

La lógica de las rutas vive en api.py y el acceso a datos en store.py. Acá solo
se arma la aplicación con el store real para que gunicorn importe `app:app`.
"""
import os

from api import crear_app
from store import crear_store

app = crear_app(crear_store())


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
