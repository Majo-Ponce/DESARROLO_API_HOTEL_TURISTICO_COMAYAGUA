"""Alta, edición, acceso y baja lógica del directorio de personal."""
from conftest import admin_headers


def _personal(nombre, area, documento, **extras):
    return {
        "nombre": nombre, "area": area, "documento_identidad": documento,
        "telefono": "+504 9999-1000", "email_contacto": "", "turno": "MATUTINO",
        "email_sistema": None, **extras,
    }


def test_personal_operativo_y_recepcion_con_acceso(api_client):
    pagina = api_client.get("/admin_personal.html")
    assert pagina.status_code == 200
    assert "no-store" in pagina.headers["cache-control"]
    headers = admin_headers(api_client)

    sin_acceso = api_client.post("/personal/", headers=headers, json=_personal(
        "Empleada Spa", "SPA", "EMP-100", email_contacto="spa@example.hn", email_sistema=None,
    ))
    assert sin_acceso.status_code == 201, sin_acceso.text
    assert sin_acceso.json()["id_usuario"] is None

    falta_correo = api_client.post("/personal/", headers=headers, json=_personal(
        "Recepcionista Sin Correo", "RECEPCION", "EMP-101",
    ))
    assert falta_correo.status_code == 400

    con_acceso = api_client.post("/personal/", headers=headers, json=_personal(
        "Recepcionista Nueva", "RECEPCION", "EMP-102",
        email_sistema="recepcion@example.hn", password_temporal="Temporal-recep-2026!",
    ))
    assert con_acceso.status_code == 201, con_acceso.text
    empleado = con_acceso.json()
    assert empleado["email_sistema"] == "recepcion@example.hn"
    assert empleado["password_temporal"] == "Temporal-recep-2026!"
    assert empleado["turno"] == "MATUTINO"

    login = api_client.post("/auth/login", json={
        "email": empleado["email_sistema"], "password": empleado["password_temporal"],
    })
    assert login.status_code == 200

    correo_repetido = api_client.post("/personal/", headers=headers, json=_personal(
        "Otra Recepcionista", "RECEPCION", "EMP-103", email_sistema="recepcion@example.hn",
        password_temporal="Temporal-recep-2026!",
    ))
    assert correo_repetido.status_code == 400
    documento_repetido = api_client.post("/personal/", headers=headers, json=_personal(
        "Otro Personal Spa", "SPA", "EMP-100",
    ))
    assert documento_repetido.status_code == 400

    editado = api_client.put(f"/personal/{empleado['id_empleado']}", headers=headers, json=_personal(
        "Recepcionista Actualizada", "RECEPCION", "EMP-102", turno="NOCTURNO",
        email_sistema="recepcion@example.hn", estado="INACTIVO",
    ))
    assert editado.status_code == 200 and editado.json()["turno"] == "NOCTURNO"
    cuenta = next(u for u in api_client.get("/usuarios/", headers=headers).json()
                  if u["id_usuario"] == empleado["id_usuario"])
    assert cuenta["estado"] == "INACTIVO"

    reactivado = api_client.put(f"/personal/{empleado['id_empleado']}", headers=headers, json=_personal(
        "Recepcionista Actualizada", "RECEPCION", "EMP-102", turno="VESPERTINO",
        email_sistema="recepcion@example.hn", estado="ACTIVO",
    ))
    assert reactivado.status_code == 200
    cuenta = next(u for u in api_client.get("/usuarios/", headers=headers).json()
                  if u["id_usuario"] == empleado["id_usuario"])
    assert cuenta["estado"] == "ACTIVO"
    assert api_client.get("/personal/").status_code == 401


def test_cambiar_a_recepcion_provisiona_acceso_y_area_operativa_lo_suspende(api_client):
    headers = admin_headers(api_client)
    creado = api_client.post("/personal/", headers=headers, json=_personal(
        "Agente de Transporte", "TRANSPORTE", "EMP-201", turno="ROTATIVO",
    ))
    empleado = creado.json()
    assert empleado["id_usuario"] is None

    sin_correo = api_client.put(f"/personal/{empleado['id_empleado']}", headers=headers, json=_personal(
        "Agente de Transporte", "RECEPCION", "EMP-201", estado="ACTIVO",
    ))
    assert sin_correo.status_code == 400

    con_correo = api_client.put(f"/personal/{empleado['id_empleado']}", headers=headers, json=_personal(
        "Agente de Transporte", "RECEPCION", "EMP-201", estado="ACTIVO",
        email_sistema="agente@example.hn", password_temporal="Temporal-agente-2026!",
    ))
    assert con_correo.status_code == 200
    assert con_correo.json()["password_temporal"]
    assert con_correo.json()["id_usuario"]

    operativo = api_client.put(f"/personal/{empleado['id_empleado']}", headers=headers, json=_personal(
        "Agente de Transporte", "TRANSPORTE", "EMP-201", estado="ACTIVO",
    ))
    assert operativo.status_code == 200
    assert operativo.json()["id_usuario"]
    cuenta = next(u for u in api_client.get("/usuarios/", headers=headers).json()
                  if u["id_usuario"] == operativo.json()["id_usuario"])
    assert cuenta["estado"] == "INACTIVO"
