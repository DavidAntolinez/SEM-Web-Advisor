"""Aplicación Flask (interfaz web)."""

from flask import Flask

app = Flask(__name__)

from app import routes  # noqa: E402,F401  (se registran las rutas al importar)
