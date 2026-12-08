import os
import shutil

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-at-least-32-bytes-long")

import database
import seguridad
from main import app


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    """Usa una copia aislada de SQLite para no tocar datos del proyecto."""
    database_original = database.RUTA_BD
    database_test = tmp_path / "hotel_test.db"
    shutil.copy2(database_original, database_test)
    monkeypatch.setattr(database, "RUTA_BD", database_test)
    monkeypatch.setattr(seguridad, "ITERACIONES_HASH", 10_000)
    monkeypatch.setenv("HOTEL_ADMIN_EMAIL", "admin-test@casona.hn")
    monkeypatch.setenv("HOTEL_ADMIN_PASSWORD", "Admin-test-clave-2026")

    with TestClient(app) as client:
        yield client


def admin_headers(client) -> dict:
    """Inicia sesión como administrador y entrega encabezados listos para usar."""
    login = client.post(
        "/auth/login",
        json={"email": "admin-test@casona.hn", "password": "Admin-test-clave-2026"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    cambio = client.post(
        "/auth/cambiar-password",
        headers=headers,
        json={
            "password_nueva": "Admin-nueva-clave-2026!",
            "confirmar_password": "Admin-nueva-clave-2026!",
        },
    )
    return {"Authorization": f"Bearer {cambio.json()['access_token']}"}


def crear_turista(client, email="turista-servicios@casona.hn") -> dict:
    """Registra una cuenta turista y entrega sus encabezados y datos."""
    registro = client.post(
        "/auth/registro",
        json={
            "nombre_completo": "Turista de servicios",
            "documento_identidad": f"DOC-{email}",
            "nacionalidad": "Hondureña",
            "email": email,
            "telefono": "+504 9999-1234",
            "direccion": "Comayagua",
            "password": "Turista-clave-2026",
        },
    )
    datos = registro.json()
    headers = {"Authorization": f"Bearer {datos['access_token']}"}
    return headers, datos["usuario"]
