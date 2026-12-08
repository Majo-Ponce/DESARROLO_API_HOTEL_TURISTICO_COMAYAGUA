import shutil

import database
import seguridad
from repositorios.usuario_repository import UsuarioRepository


def test_auth_jwt_y_permisos_por_rol(api_client):
    client = api_client
    # El cliente de pruebas usa una copia aislada; fijamos el estado inicial
    # para comprobar la credencial y el cambio obligatorio exactos.
    with database.obtener_conexion() as connection:
        connection.execute(
            "UPDATE usuarios SET password_hash = ?, estado = 'ACTIVO', debe_cambiar_password = 1 "
            "WHERE lower(email) = lower(?) AND rol = 'recepcionista'",
            (seguridad.hashear_password("Password.recepcionista"),
             "recepcionista@hotelvalladolid.com.hn"),
        )
    recepcion_inicial = client.post(
        "/auth/login",
        json={
            "email": "recepcionista@hotelvalladolid.com.hn",
            "password": "Password.recepcionista",
        },
    )
    assert recepcion_inicial.status_code == 200
    assert recepcion_inicial.json()["requiere_cambiar_password"] is True
    headers_cambio_recepcion = {
        "Authorization": f"Bearer {recepcion_inicial.json()['access_token']}"
    }
    assert client.get("/auth/me", headers=headers_cambio_recepcion).status_code == 401
    cambio_inicial_recepcion = client.post(
        "/auth/cambiar-password",
        headers=headers_cambio_recepcion,
        json={
            "password_nueva": "Recepcion-nueva-clave-2026!",
            "confirmar_password": "Recepcion-nueva-clave-2026!",
        },
    )
    assert cambio_inicial_recepcion.status_code == 200
    assert cambio_inicial_recepcion.json()["requiere_cambiar_password"] is False

    turista_datos = {
        "nombre_completo": "Turista de prueba",
        "documento_identidad": "TEST-0001",
        "nacionalidad": "Hondureña",
        "email": "turista-test@casona.hn",
        "telefono": "+504 9999-0000",
        "direccion": "Comayagua",
        "password": "Turista-clave-2026",
    }

    inicio = client.get("/")
    assert inicio.status_code == 200
    assert "Hotel Real de Nueva Valladolid" in inicio.text
    for asset in (
        "/login.html", "/cambiar_password.html", "/admin_dashboard.html",
        "/recepcion_dashboard.html", "/cuenta.html", "/reservar.html",
        "/reservar_estadia.html", "/reservar_servicios.html", "/reservar_pago.html",
        "/static/img/login-hotel.jpg", "/static/img/Amenidad.jpg",
    ):
        respuesta_asset = client.get(asset)
        assert respuesta_asset.status_code == 200
        assert "no-store" in respuesta_asset.headers.get("cache-control", "")
    cuenta = client.get("/cuenta.html").text
    assert 'name="email" type="email" autocomplete="username" required' in cuenta
    assert 'name="password" type="password" autocomplete="current-password" required' in cuenta
    assert 'id="register-form"' not in cuenta
    assert "Crear cuenta" not in cuenta
    assert "Crear cuenta" not in client.get("/login.html").text
    reservar = client.get("/reservar.html").text
    assert "Reservar sin cuenta" not in reservar
    assert 'class="staff-body account-auth-page booking-background"' in reservar
    assert 'class="booking-stepper"' not in reservar
    assert 'id="booking-register-form"' in reservar
    assert 'name="password" type="password" minlength="10" maxlength="128" autocomplete="new-password" required' in reservar
    assert 'id="stay-form"' not in reservar
    assert 'id="booking-login-form"' in reservar
    assert "/reservar_estadia.html" in client.get("/js/reservar.js").text
    for path in ("reservar_estadia.html", "reservar_servicios.html", "reservar_pago.html"):
        page = client.get(f"/{path}")
        assert page.status_code == 200
        assert "no-store" in page.headers.get("cache-control", "")
        assert 'class="booking-stepper"' not in page.text
        assert 'class="staff-body booking-background"' in page.text
    stay_page = client.get("/reservar_estadia.html").text
    assert 'id="stay-room-type"' in stay_page
    assert "Tipo de habitación disponible" in stay_page
    services_page = client.get("/reservar_servicios.html").text
    assert 'id="transport-details" class="booking-transport-details" hidden' in services_page
    assert "Detalles del transporte" in services_page
    history_page = client.get("/mis_reservas.html").text
    assert "/reservar_estadia.html" in history_page
    assert 'id="new-reservation-form"' not in history_page
    assert 'id="account-reservation-receipt"' not in history_page
    assert "numero_habitacion" not in client.get("/js/reservar_estadia.js").text
    pago_js = client.get("/js/reservar_pago.js").text
    assert 'import { apiRequest } from "./api.js";' in pago_js
    assert 'apiRequest("/reservas/mias/checkout"' in pago_js
    assert "escapeHTML(item.tipo)" in client.get("/js/reservar_estadia.js").text
    assert 'page === "reservar_pago.html" && selectedTransport()' in client.get("/js/reservar_servicios.js").text
    assert "sessionStorage.setItem" not in pago_js
    assert "localStorage.setItem" not in pago_js
    payment_page = client.get("/reservar_pago.html").text
    assert payment_page.count('autocomplete="off"') == 4
    assert 'id="checkout-payment-form" class="booking-form" autocomplete="off"' in payment_page
    assert "/reservas/publicas" not in client.get("/js/main.js").text
    assert client.post("/auth/login", json={"email": "turista-test@casona.hn"}).status_code == 400
    assert client.get("/admin_login.html").status_code == 404
    for asset in (
        "/css/styles.css", "/js/api.js", "/js/auth.js", "/js/main.js",
        "/css/admin.css", "/js/password.js", "/js/admin.js",
        "/js/admin-common.js", "/js/recepcion.js",
    ):
        assert client.get(asset).status_code == 200
    recepcion_html = client.get("/recepcion_dashboard.html").text
    assert 'href="/css/admin.css"' in recepcion_html
    assert 'href="/css/styles.css"' not in recepcion_html
    assert '<div class="app">' in recepcion_html
    assert "/admin_personal.html" not in recepcion_html
    assert "/admin_reportes.html" not in recepcion_html
    assert "/admin_configuracion.html" not in recepcion_html
    for pagina in (
        "recepcion_reservas.html", "recepcion_habitaciones.html",
        "recepcion_huespedes.html", "recepcion_pagos.html",
        "recepcion_consultas.html",
    ):
        respuesta = client.get(f"/{pagina}")
        assert respuesta.status_code == 200
        assert "no-store" in respuesta.headers.get("cache-control", "")
        assert 'href="/css/admin.css"' in respuesta.text
        script = "consultas.js" if pagina == "recepcion_consultas.html" else "recepcion.js"
        assert f'src="/js/{script}"' in respuesta.text
        assert "/admin_personal.html" not in respuesta.text
        assert "/admin_reportes.html" not in respuesta.text
        assert "/admin_configuracion.html" not in respuesta.text
    recepcion_js = client.get("/js/recepcion.js").text
    assert 'from "./admin-common.js"' in recepcion_js
    assert 'rol: "recepcionista"' in recepcion_js
    assert client.get("/reservas/").status_code == 401

    registro = client.post("/auth/registro", json=turista_datos)
    assert registro.status_code == 201
    turista_token = registro.json()["access_token"]
    turista_headers = {"Authorization": f"Bearer {turista_token}"}
    identidad = client.get("/auth/me", headers=turista_headers)
    assert identidad.status_code == 200
    assert identidad.json()["rol"] == "turista"
    assert client.get("/reservas/", headers=turista_headers).status_code == 403
    assert client.get("/usuarios/", headers=turista_headers).status_code == 403
    assert client.get("/reportes/resumen", headers=turista_headers).status_code == 403

    admin_login = client.post(
        "/auth/login",
        json={"email": "admin-test@casona.hn", "password": "Admin-test-clave-2026"},
    )
    assert admin_login.status_code == 200
    assert admin_login.json()["requiere_cambiar_password"] is True
    admin_temp_headers = {
        "Authorization": f"Bearer {admin_login.json()['access_token']}"
    }
    assert client.get("/usuarios/", headers=admin_temp_headers).status_code == 401
    admin_password_change = client.post(
        "/auth/cambiar-password",
        headers=admin_temp_headers,
        json={
            "password_nueva": "Admin-nueva-clave-2026!",
            "confirmar_password": "Admin-nueva-clave-2026!",
        },
    )
    assert admin_password_change.status_code == 200
    assert admin_password_change.json()["requiere_cambiar_password"] is False
    assert client.get(
        "/auth/me",
        headers=admin_temp_headers,
    ).status_code == 401
    assert client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {admin_password_change.json()['access_token']}"},
    ).json()["debe_cambiar_password"] is False
    admin_headers = {
        "Authorization": f"Bearer {admin_password_change.json()['access_token']}"
    }
    cuentas = client.get("/usuarios/", headers=admin_headers)
    assert cuentas.status_code == 200
    assert all("password_hash" not in usuario for usuario in cuentas.json())
    assert client.get("/reportes/resumen", headers=admin_headers).status_code == 200

    recepcionista = client.post(
        "/usuarios/empleados",
        headers=admin_headers,
        json={
            "nombre": "Recepción de prueba",
            "email": "recepcion-test@hotelrealnuevavalladolid.com",
            "rol": "recepcionista",
        },
    )
    assert recepcionista.status_code == 201
    assert recepcionista.json()["debe_cambiar_password"] is True
    password_temporal_recepcion = seguridad.obtener_password_temporal_por_rol("recepcionista")
    assert recepcionista.json()["password_temporal"] == password_temporal_recepcion
    recepcion_login = client.post(
        "/auth/login",
        json={
            "email": "recepcion-test@hotelrealnuevavalladolid.com",
            "password": password_temporal_recepcion,
        },
    )
    assert recepcion_login.status_code == 200
    assert recepcion_login.json()["requiere_cambiar_password"] is True
    recepcion_change = client.post(
        "/auth/cambiar-password",
        headers={"Authorization": f"Bearer {recepcion_login.json()['access_token']}"},
        json={
            "password_nueva": "Recepcion-clave-nueva-2026!",
            "confirmar_password": "Recepcion-clave-nueva-2026!",
        },
    )
    assert recepcion_change.status_code == 200
    recepcion_headers = {
        "Authorization": f"Bearer {recepcion_change.json()['access_token']}"
    }
    assert client.get("/reservas/", headers=recepcion_headers).status_code == 200
    assert client.put("/reservas/1", headers=recepcion_headers, json={}).status_code == 403
    assert client.get("/usuarios/", headers=recepcion_headers).status_code == 403
    assert client.get("/reportes/resumen", headers=recepcion_headers).status_code == 403
    assert client.get("/reportes/panel", headers=recepcion_headers).status_code == 403
    assert client.get("/reportes/operativo", headers=recepcion_headers).status_code == 403
    assert client.get("/configuracion/", headers=recepcion_headers).status_code == 403
    assert client.get("/personal/", headers=recepcion_headers).status_code == 403
    assert client.get("/pagos/", headers=recepcion_headers).status_code == 403
    assert client.get("/pagos/saldos", headers=recepcion_headers).status_code == 403
    assert client.delete("/reservas/999", headers=recepcion_headers).status_code == 403
    assert client.post(
        "/habitaciones/",
        headers=recepcion_headers,
        json={"numero_habitacion": "RBAC-01", "tipo": "Suite", "precio_noche": 1000, "capacidad": 2},
    ).status_code == 403
    cliente_registrado = client.post(
        "/usuarios/turistas",
        headers=recepcion_headers,
        json={
            **turista_datos,
            "email": "turista-recepcion@casona.hn",
            "documento_identidad": "TEST-0002",
        },
    )
    assert cliente_registrado.status_code == 201
    huesped_presencial = client.post(
        "/huespedes/presencial",
        headers=recepcion_headers,
        json={
            "nombre_completo": "Visitante de recepción",
            "documento_identidad": "WALKIN-HUESPED-01",
            "telefono": "+504 9999-8876",
            "nacionalidad": "Hondureña",
        },
    )
    assert huesped_presencial.status_code == 201, huesped_presencial.text
    assert huesped_presencial.json()["email"] is None
    assert client.post(
        "/huespedes/presencial",
        headers=turista_headers,
        json={
            "nombre_completo": "Visitante bloqueado",
            "documento_identidad": "WALKIN-BLOCKED-01",
            "telefono": "+504 9999-8875",
        },
    ).status_code == 403
    roles = {
        usuario["rol"]
        for usuario in client.get("/usuarios/", headers=admin_headers).json()
    }
    assert roles == {"administrador", "recepcionista", "turista"}
    assert client.post(
        "/usuarios/empleados",
        headers=admin_headers,
        json={"nombre": "Rol inválido", "email": "rol-invalido@casona.hn", "rol": "turista"},
    ).status_code == 400

    habitaciones = client.get("/habitaciones/").json()
    habitacion = next(
        (item for item in habitaciones if item["estado"] == "DISPONIBLE"), None
    )
    disponibles_mostrador = client.get(
        "/habitaciones/disponibles?entrada=2099-11-01&salida=2099-11-02"
    ).json()
    if disponibles_mostrador:
        alta_body = {
            "nombre_completo": "Huésped de mostrador",
            "documento_identidad": "WALKIN-2099-01",
            "telefono": "+504 9999-8877",
            "email": "walkin-2099@hotel.example",
            "id_habitacion": disponibles_mostrador[0]["id_habitacion"],
            "fecha_checkin": "2099-11-01",
            "fecha_checkout": "2099-11-02",
            "cantidad_adultos": 1,
            "cantidad_ninos": 0,
        }
        assert client.post("/reservas/presencial", json=alta_body).status_code == 401
        assert client.post(
            "/reservas/presencial", headers=turista_headers, json=alta_body
        ).status_code == 403
        alta_presencial = client.post(
            "/reservas/presencial",
            headers=recepcion_headers,
            json=alta_body,
        )
        assert alta_presencial.status_code == 201, alta_presencial.text
        creada = alta_presencial.json()
        assert creada["reserva"]["estado"] == "CONFIRMADA"
        id_presencial = creada["reserva"]["id_reserva"]
        disponibles_edicion = client.get(
            f"/reservas/{id_presencial}/habitaciones-disponibles"
            "?entrada=2099-11-02&salida=2099-11-03",
            headers=recepcion_headers,
        )
        assert disponibles_edicion.status_code == 200
        assert any(
            room["id_habitacion"] == disponibles_mostrador[0]["id_habitacion"]
            for room in disponibles_edicion.json()
        )
        datos_operativos = {
            "id_habitacion": disponibles_mostrador[0]["id_habitacion"],
            "fecha_checkin": "2099-11-02",
            "fecha_checkout": "2099-11-03",
            "estado": "CONFIRMADA",
        }
        assert client.patch(
            f"/reservas/{id_presencial}/operativa",
            headers=admin_headers,
            json=datos_operativos,
        ).status_code == 403
        actualizada_operativa = client.patch(
            f"/reservas/{id_presencial}/operativa",
            headers=recepcion_headers,
            json=datos_operativos,
        )
        assert actualizada_operativa.status_code == 200, actualizada_operativa.text
        assert actualizada_operativa.json()["fecha_checkin"] == "2099-11-02"
        assert client.delete(
            f"/reservas/{id_presencial}", headers=recepcion_headers
        ).status_code == 403
        assert client.patch(
            f"/reservas/{id_presencial}/estado",
            headers=recepcion_headers,
            json={"estado": "PENDIENTE"},
        ).status_code == 403
        huesped = next(
            h for h in client.get("/huespedes/", headers=recepcion_headers).json()
            if h["documento_identidad"] == "WALKIN-2099-01"
        )
        assert huesped["tiene_cuenta"] is False
        pago_parcial = client.post(
            f"/pagos/reservas/{creada['reserva']['id_reserva']}",
            headers=recepcion_headers,
            json={"monto_total": 1, "metodo_pago": "EFECTIVO"},
        )
        assert pago_parcial.status_code == 400
        pago_completo = client.post(
            f"/pagos/reservas/{creada['reserva']['id_reserva']}",
            headers=recepcion_headers,
            json={"monto_total": creada["costo_estadia"], "metodo_pago": "EFECTIVO"},
        )
        assert pago_completo.status_code == 201

        reserva_web = client.post(
            "/reservas/",
            headers=admin_headers,
            json={
                "id_huesped": cliente_registrado.json()["id_huesped"],
                "id_habitacion": disponibles_mostrador[0]["id_habitacion"],
                "fecha_checkin": "2099-11-10",
                "fecha_checkout": "2099-11-11",
                "cantidad_adultos": 1,
                "cantidad_ninos": 0,
                "estado": "CONFIRMADA",
            },
        )
        assert reserva_web.status_code == 201, reserva_web.text
        traslape_edicion = client.patch(
            f"/reservas/{id_presencial}/operativa",
            headers=recepcion_headers,
            json={
                **datos_operativos,
                "fecha_checkin": "2099-11-10",
                "fecha_checkout": "2099-11-11",
            },
        )
        assert traslape_edicion.status_code == 400
        pago_web = client.post(
            f"/pagos/reservas/{reserva_web.json()['reserva']['id_reserva']}",
            headers=recepcion_headers,
            json={"monto_total": 1, "metodo_pago": "EFECTIVO"},
        )
        assert pago_web.status_code == 201, pago_web.text
        assert pago_web.json()["pago"]["origen"] == "WEB"
    if habitacion:
        reserva_publica = client.post(
            "/reservas/publicas",
            json={
                "nombre_completo": "Reserva sin cuenta",
                "telefono": "+504 9999-0001",
                "id_habitacion": habitacion["id_habitacion"],
                "fecha_checkin": "2099-12-20",
                "fecha_checkout": "2099-12-22",
                "cantidad_adultos": 1,
            },
        )
        assert reserva_publica.status_code == 401
        rechazo_turista = client.post(
            "/reservas/publicas",
            headers=turista_headers,
            json={
                "nombre_completo": "Turista de prueba",
                "telefono": "+504 9999-0000",
                "id_habitacion": habitacion["id_habitacion"],
                "fecha_checkin": "2099-12-20",
                "fecha_checkout": "2099-12-22",
                "cantidad_adultos": 1,
            },
        )
        assert rechazo_turista.status_code == 410
        assert "/reservas/mias/checkout" in rechazo_turista.json()["detail"]
        traslape_publico = client.post(
            "/reservas/publicas",
            json={
                "nombre_completo": "Segundo visitante",
                "telefono": "+504 9999-0002",
                "id_habitacion": habitacion["id_habitacion"],
                "fecha_checkin": "2099-12-21",
                "fecha_checkout": "2099-12-23",
                "cantidad_adultos": 1,
            },
        )
        assert traslape_publico.status_code == 401

        reserva = client.post(
            "/reservas/mias",
            headers=turista_headers,
            json={
                "id_habitacion": habitacion["id_habitacion"],
                "fecha_checkin": "2099-12-10",
                "fecha_checkout": "2099-12-12",
                "cantidad_adultos": 1,
                "cantidad_ninos": 0,
            },
        )
        assert reserva.status_code == 201
        id_reserva = reserva.json()["reserva"]["id_reserva"]
        assert client.post(
            f"/reservas/mias/{id_reserva}/cancelar", headers=turista_headers
        ).status_code == 200


def test_administrador_inicial_se_crea_solo_si_no_hay_usuarios(tmp_path, monkeypatch):
    database_test = tmp_path / "hotel_seed_test.db"
    shutil.copy2(database.RUTA_BD, database_test)
    monkeypatch.setattr(database, "RUTA_BD", database_test)
    database.inicializar_esquema_autenticacion()
    with database.obtener_conexion() as connection:
        connection.execute("DELETE FROM usuarios")

    repository = UsuarioRepository()
    first = repository.crear_administrador_inicial(
        "Administrador", "admin@hotelcomayagua.com",
        seguridad.hashear_password("Admin12345!"),
    )
    second = repository.crear_administrador_inicial(
        "Otro administrador", "otro@hotelcasona.com", "no-se-usa"
    )

    assert first["rol"] == "administrador"
    assert first["debe_cambiar_password"] == 1
    assert first["email"] == "admin@hotelcomayagua.com"
    assert seguridad.verificar_password("Admin12345!", first["password_hash"])
    assert second is None
    assert repository.total_usuarios() == 1


def test_recepcionista_inicial_se_crea_una_vez_y_exige_cambio_de_clave(tmp_path, monkeypatch):
    database_test = tmp_path / "hotel_recepcion_seed.db"
    shutil.copy2(database.RUTA_BD, database_test)
    monkeypatch.setattr(database, "RUTA_BD", database_test)
    database.inicializar_esquema_autenticacion()
    with database.obtener_conexion() as connection:
        connection.execute(
            "DELETE FROM usuarios WHERE lower(email) = lower(?)",
            ("recepcionista@hotelvalladolid.com.hn",),
        )

    repository = UsuarioRepository()
    hash_temporal = seguridad.hashear_password("Password.recepcionista")
    creado = repository.crear_recepcionista_inicial(
        "Recepcionista", "recepcionista@hotelvalladolid.com.hn", hash_temporal
    )
    assert creado["rol"] == "recepcionista"
    assert creado["estado"] == "ACTIVO"
    assert creado["debe_cambiar_password"] == 1
    assert seguridad.verificar_password("Password.recepcionista", creado["password_hash"])
    assert repository.crear_recepcionista_inicial(
        "Recepcionista", "recepcionista@hotelvalladolid.com.hn",
        seguridad.hashear_password("Otra-clave-temporal-123!"),
    ) is None
    assert repository.obtener_por_email("recepcionista@hotelvalladolid.com.hn")["password_hash"] == hash_temporal


def test_transporte_publico_conduce_a_reserva_autenticada(api_client):
    explorar = api_client.get("/explorar.html")
    assert explorar.status_code == 200
    assert (
        'href="/reservar.html?servicio=transporte&amp;destino=hotel"'
        in explorar.text
    )

    transporte = api_client.get("/transporte.html")
    assert transporte.status_code == 200
    assert 'id="transport-form"' not in transporte.text
    assert "Comprobante de transporte" not in transporte.text
    assert "/reservar.html?servicio=transporte&amp;destino=hotel" in transporte.text
