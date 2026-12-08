import database
import seguridad
from conftest import admin_headers, crear_turista


def _recepcion_headers(client):
    with database.obtener_conexion() as connection:
        connection.execute(
            "UPDATE usuarios SET password_hash = ?, estado = 'ACTIVO', "
            "debe_cambiar_password = 1 WHERE rol = 'recepcionista'",
            (seguridad.hashear_password("Password.recepcionista"),),
        )
    login = client.post(
        "/auth/login",
        json={
            "email": "recepcionista@hotelvalladolid.com.hn",
            "password": "Password.recepcionista",
        },
    )
    assert login.status_code == 200
    change = client.post(
        "/auth/cambiar-password",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
        json={
            "password_nueva": "Recepcion-nueva-clave-2026!",
            "confirmar_password": "Recepcion-nueva-clave-2026!",
        },
    )
    assert change.status_code == 200
    return {"Authorization": f"Bearer {change.json()['access_token']}"}


def test_contacto_publico_validado_y_seguimiento_por_personal(api_client):
    client = api_client
    payload = {
        "nombre_completo": "María Pineda",
        "email": "Maria.Pineda@example.hn",
        "telefono": "+504 9999-1234",
        "motivo": "Habitaciones y tarifas",
        "mensaje": "Quisiera conocer las tarifas para dos personas.",
    }

    assert client.get("/contacto/consultas/").status_code == 401
    assert client.patch(
        "/contacto/consultas/1", json={"estado": "ATENDIDA"}
    ).status_code == 401

    creada = client.post("/contacto/consultas/", json=payload)
    assert creada.status_code == 201, creada.text
    consulta = creada.json()
    id_consulta = consulta["id_consulta"]
    assert consulta["email"] == "maria.pineda@example.hn"
    assert consulta["estado"] == "PENDIENTE"
    assert consulta["fecha_atendida"] is None

    invalida = client.post(
        "/contacto/consultas/",
        json={**payload, "motivo": "Promoción", "telefono": "123"},
    )
    assert invalida.status_code == 400

    headers_admin = admin_headers(client)
    headers_recepcion = _recepcion_headers(client)
    assert client.get(
        "/contacto/consultas/?estado=INVALIDO", headers=headers_recepcion
    ).status_code == 400
    headers_turista, _ = crear_turista(client, "contacto-test@casona.hn")
    assert client.get("/contacto/consultas/", headers=headers_turista).status_code == 403
    assert client.patch(
        f"/contacto/consultas/{id_consulta}",
        headers=headers_turista,
        json={"estado": "ATENDIDA"},
    ).status_code == 403

    pendientes = client.get(
        "/contacto/consultas/?estado=PENDIENTE", headers=headers_recepcion
    )
    assert pendientes.status_code == 200
    assert [item["id_consulta"] for item in pendientes.json()] == [id_consulta]
    atendida = client.patch(
        f"/contacto/consultas/{id_consulta}",
        headers=headers_recepcion,
        json={"estado": "ATENDIDA"},
    )
    assert atendida.status_code == 200
    assert atendida.json()["estado"] == "ATENDIDA"
    assert atendida.json()["fecha_atendida"]
    assert client.get(
        "/contacto/consultas/?estado=PENDIENTE", headers=headers_recepcion
    ).json() == []
    assert client.get(
        "/contacto/consultas/?estado=ATENDIDA", headers=headers_admin
    ).json()[0]["id_consulta"] == id_consulta

    assert client.delete(
        f"/contacto/consultas/{id_consulta}", headers=headers_recepcion
    ).status_code == 405
    with database.obtener_conexion() as connection:
        total = connection.execute(
            "SELECT count(*) FROM consultas_contacto WHERE id_consulta = ?",
            (id_consulta,),
        ).fetchone()[0]
    assert total == 1


def test_paginas_consultas_publicas_y_menus_rbac(api_client):
    client = api_client
    for path in (
        "/contacto.html",
        "/recepcion_consultas.html",
        "/admin_consultas.html",
    ):
        response = client.get(path)
        assert response.status_code == 200
        assert "no-store" in response.headers["cache-control"]
    assert "mailto:" not in client.get("/contacto.html").text
    assert "/js/contacto.js" in client.get("/contacto.html").text
    assert "/recepcion_consultas.html" in client.get("/js/admin-common.js").text
    assert "/admin_consultas.html" in client.get("/js/admin-common.js").text
    assert "Marcar atendida" in client.get("/js/consultas.js").text
    assert "/contacto/consultas/" in client.get("/js/contacto.js").text


def test_catalogo_migra_nombre_antiguo_del_masaje_a_spa(api_client):
    headers_admin = admin_headers(api_client)
    habitacion = api_client.post(
        "/habitaciones/",
        headers=headers_admin,
        json={
            "numero_habitacion": "930",
            "tipo": "Doble",
            "precio_noche": 900,
            "capacidad": 2,
            "estado": "DISPONIBLE",
        },
    ).json()
    headers_turista, _ = crear_turista(api_client, "spa-migration@casona.hn")
    reserva = api_client.post(
        "/reservas/mias",
        headers=headers_turista,
        json={
            "id_habitacion": habitacion["id_habitacion"],
            "fecha_checkin": "2099-12-10",
            "fecha_checkout": "2099-12-12",
            "cantidad_adultos": 1,
            "cantidad_ninos": 0,
        },
    ).json()["reserva"]
    with database.obtener_conexion() as connection:
        old_service_id = connection.execute(
            "INSERT INTO servicios "
            "(nombre_servicio, descripcion, precio, categoria, estado) "
            "VALUES ('Masaje Relajante', 'Nombre anterior', 780, 'RECREACION', 'ACTIVO')"
        ).lastrowid
        another_old_id = connection.execute(
            "INSERT INTO servicios "
            "(nombre_servicio, descripcion, precio, categoria, estado) "
            "VALUES ('Spa y masajes relajantes', 'Nombre anterior del catálogo', "
            "780, 'RECREACION', 'ACTIVO')"
        ).lastrowid
        connection.execute(
            "INSERT INTO reservas_servicios "
            "(id_reserva, id_servicio, cantidad, fecha_solicitud, costo_total) "
            "VALUES (?, ?, 1, '2099-01-01', 780)",
            (reserva["id_reserva"], old_service_id),
        )
        connection.execute(
            "INSERT INTO reservas_servicios "
            "(id_reserva, id_servicio, cantidad, fecha_solicitud, costo_total) "
            "VALUES (?, ?, 1, '2099-01-01', 780)",
            (reserva["id_reserva"], another_old_id),
        )

    database.inicializar_esquema_turismo()

    with database.obtener_conexion() as connection:
        nombres = [
            row["nombre_servicio"]
            for row in connection.execute(
                "SELECT nombre_servicio FROM servicios ORDER BY id_servicio"
            ).fetchall()
        ]
    assert "Masaje Relajante" not in nombres
    assert "Spa y masajes relajantes" not in nombres
    assert nombres.count("Spa") == 1
    with database.obtener_conexion() as connection:
        servicios_historicos = connection.execute(
            "SELECT rs.costo_total, s.nombre_servicio "
            "FROM reservas_servicios rs JOIN servicios s "
            "ON s.id_servicio = rs.id_servicio "
            "WHERE rs.id_reserva = ?",
            (reserva["id_reserva"],),
        ).fetchall()
    assert len(servicios_historicos) == 2
    assert all(row["nombre_servicio"] == "Spa" for row in servicios_historicos)
    assert all(row["costo_total"] == 780 for row in servicios_historicos)
    catalogo = api_client.get("/servicios/?solo_activos=true").json()
    assert sum(item["nombre_servicio"] == "Spa" for item in catalogo) == 1
