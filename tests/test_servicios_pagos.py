"""Pruebas de los módulos nuevos: servicios turísticos, pagos, disponibilidad
y reportes (ocupación mensual y exportación CSV).
"""
from conftest import admin_headers, crear_turista
from database import obtener_conexion


def _crear_reserva_confirmada(client, headers_admin, dias_inicio=5, dias_fin=8):
    """Crea una habitación y una reserva CONFIRMADA; devuelve sus ids."""
    habitacion = client.post(
        "/habitaciones/",
        headers=headers_admin,
        json={
            "numero_habitacion": "900",
            "tipo": "Doble",
            "precio_noche": 1000.00,
            "capacidad": 2,
            "estado": "DISPONIBLE",
        },
    ).json()
    huesped_headers, usuario = crear_turista(client, "turista-pagos@casona.hn")
    reserva = client.post(
        "/reservas/mias",
        headers=huesped_headers,
        json={
            "id_habitacion": habitacion["id_habitacion"],
            "fecha_checkin": "2099-01-10",
            "fecha_checkout": "2099-01-13",
            "cantidad_adultos": 1,
            "cantidad_ninos": 0,
        },
    ).json()["reserva"]
    client.put(
        f"/reservas/{reserva['id_reserva']}",
        headers=headers_admin,
        json={
            "id_huesped": reserva["id_huesped"],
            "id_habitacion": habitacion["id_habitacion"],
            "fecha_checkin": "2099-01-10",
            "fecha_checkout": "2099-01-13",
            "cantidad_adultos": 1,
            "cantidad_ninos": 0,
            "estado": "CONFIRMADA",
        },
    )
    return habitacion, reserva, huesped_headers


def test_crud_servicios_y_categorias_personalizadas(api_client):
    client = api_client
    headers = admin_headers(client)

    publico = client.get("/servicios/")
    assert publico.status_code == 200

    creado = client.post(
        "/servicios/",
        headers=headers,
        json={
            "nombre_servicio": "Traslado al aeropuerto",
            "categoria": "TRANSPORTE",
            "descripcion": "Traslado privado ida y vuelta.",
            "precio": 300.0,
        },
    )
    assert creado.status_code == 201
    id_servicio = creado.json()["id_servicio"]

    categoria_personalizada = client.post(
        "/servicios/",
        headers=headers,
        json={"nombre_servicio": "Paseo a caballo", "categoria": "AVENTURA", "precio": 100.0},
    )
    assert categoria_personalizada.status_code == 201
    assert categoria_personalizada.json()["categoria"] == "AVENTURA"
    assert client.get("/servicios/?categoria=AVENTURA").json()[0]["nombre_servicio"] == "Paseo a caballo"

    categoria_no_permitida = client.post(
        "/servicios/", headers=headers,
        json={"nombre_servicio": "Tour especial", "categoria": "TOUR", "precio": 100.0},
    )
    assert categoria_no_permitida.status_code == 400

    duplicado = client.post(
        "/servicios/",
        headers=headers,
        json={"nombre_servicio": "Traslado al aeropuerto", "categoria": "TRANSPORTE", "precio": 50.0},
    )
    assert duplicado.status_code == 400

    actualizado = client.put(
        f"/servicios/{id_servicio}",
        headers=headers,
        json={
            "nombre_servicio": "Traslado al aeropuerto",
            "categoria": "TRANSPORTE",
            "descripcion": "Actualizado",
            "precio": 350.0,
        },
    )
    assert actualizado.status_code == 200
    assert actualizado.json()["precio"] == 350.0

    sin_permiso = client.post(
        "/servicios/",
        json={"nombre_servicio": "Sin permiso", "categoria": "TRANSPORTE", "precio": 10.0},
    )
    assert sin_permiso.status_code == 401

    eliminado = client.delete(f"/servicios/{id_servicio}", headers=headers)
    assert eliminado.status_code == 200


def test_filtrar_servicios_por_categoria_y_estado(api_client):
    client = api_client
    headers = admin_headers(client)

    client.post(
        "/servicios/", headers=headers,
        json={"nombre_servicio": "Campo de golf", "categoria": "RECREACION", "precio": 900.0},
    )
    client.post(
        "/servicios/", headers=headers,
        json={"nombre_servicio": "Transporte al aeropuerto", "categoria": "TRANSPORTE",
              "precio": 800.0, "estado": "INACTIVO"},
    )

    recreacion = client.get("/servicios/?categoria=RECREACION").json()
    assert all(item["categoria"] == "RECREACION" for item in recreacion)

    activos = client.get("/servicios/?solo_activos=true").json()
    assert all(item["estado"] == "ACTIVO" for item in activos)
    assert not any(item["nombre_servicio"] == "Transporte al aeropuerto" for item in activos)


def test_agregar_y_quitar_servicio_de_una_reserva(api_client):
    client = api_client
    headers = admin_headers(client)
    habitacion, reserva, huesped_headers = _crear_reserva_confirmada(client, headers)

    servicio = client.post(
        "/servicios/", headers=headers,
        json={"nombre_servicio": "Acceso a piscina", "categoria": "RECREACION", "precio": 150.0},
    ).json()

    agregado = client.post(
        f"/reservas/{reserva['id_reserva']}/servicios",
        headers=huesped_headers,
        json={"id_servicio": servicio["id_servicio"], "cantidad": 2},
    )
    assert agregado.status_code == 201
    assert agregado.json()["costo_total"] == 3000.0 + 300.0  # 3 noches x 1000 + 2x150

    listado = client.get(f"/reservas/{reserva['id_reserva']}/servicios", headers=huesped_headers)
    assert listado.status_code == 200
    assert len(listado.json()) == 1
    id_detalle = listado.json()[0]["id_reserva_servicio"]

    otro_turista_headers, _ = crear_turista(client, "intruso@casona.hn")
    intento_ajeno = client.get(f"/reservas/{reserva['id_reserva']}/servicios", headers=otro_turista_headers)
    assert intento_ajeno.status_code == 404

    quitado = client.delete(
        f"/reservas/{reserva['id_reserva']}/servicios/{id_detalle}",
        headers=huesped_headers,
    )
    assert quitado.status_code == 200
    assert quitado.json()["costo_total"] == 3000.0


def test_checkout_web_con_transporte_y_pago_total_atomico(api_client):
    client = api_client
    headers_admin = admin_headers(client)
    headers_turista, turista = crear_turista(client, "checkout@casona.hn")
    habitacion = client.post(
        "/habitaciones/",
        headers=headers_admin,
        json={
            "numero_habitacion": "988",
            "tipo": "Doble",
            "precio_noche": 1000.0,
            "capacidad": 3,
            "estado": "DISPONIBLE",
        },
    ).json()
    client.post(
        "/habitaciones/",
        headers=headers_admin,
        json={
            "numero_habitacion": "989",
            "tipo": "Doble",
            "precio_noche": 1200.0,
            "capacidad": 3,
            "estado": "DISPONIBLE",
        },
    )
    servicio = client.post(
        "/servicios/",
        headers=headers_admin,
        json={
            "nombre_servicio": "Transporte checkout",
            "categoria": "TRANSPORTE",
            "descripcion": "Traslado cotizado por persona.",
            "precio": 275.0,
        },
    ).json()
    datos = {
        "tipo_habitacion": "Doble",
        "fecha_checkin": "2099-01-10",
        "fecha_checkout": "2099-01-13",
        "cantidad_adultos": 2,
        "cantidad_ninos": 0,
        "pago": {
            "numero_tarjeta": "4111111111111111",
            "fecha_vencimiento": "2099-12",
            "cvv": "123",
            "marca_tarjeta": "VISA",
            "tipo_tarjeta": "CREDITO",
        },
        "servicios": [{
            "id_servicio": servicio["id_servicio"],
            "cantidad": 2,
            "transporte": {
                "origen": "Aeropuerto de Palmerola",
                "fecha_servicio": "2099-01-10",
                "hora_servicio": "14:30",
                "tipo_traslado": "IDA_Y_REGRESO",
                "notas": "Dos maletas",
            },
        }],
    }

    assert client.post("/reservas/mias/checkout", json=datos).status_code == 401
    assert client.post(
        "/reservas/mias/checkout", headers=headers_admin, json=datos
    ).status_code == 403
    disponible_tipo = client.get(
        "/habitaciones/tipos-disponibles",
        params={
            "entrada": "2099-01-10",
            "salida": "2099-01-13",
            "adultos": 2,
            "ninos": 0,
        },
    )
    assert disponible_tipo.status_code == 200
    detalle_tipo = next(item for item in disponible_tipo.json() if item["tipo"] == "Doble")
    assert detalle_tipo["disponibles"] >= 2
    assert detalle_tipo["precio_minimo"] <= 1000.0
    assert "numero_habitacion" not in detalle_tipo
    assert "id_habitacion" not in detalle_tipo
    solicitud_publica_con_servicios = client.post(
        "/reservas/publicas",
        json={
            **datos,
            "nombre_completo": "Reserva sin cuenta",
            "telefono": "+504 9999-0000",
        },
    )
    assert solicitud_publica_con_servicios.status_code == 401
    tarjeta_invalida = client.post(
        "/reservas/mias/checkout",
        headers=headers_turista,
        json={
            **datos,
            "pago": {**datos["pago"], "numero_tarjeta": "4111111111111112"},
        },
    )
    assert tarjeta_invalida.status_code == 400
    assert "4111111111111112" not in tarjeta_invalida.text
    tarjeta_vencida = client.post(
        "/reservas/mias/checkout",
        headers=headers_turista,
        json={
            **datos,
            "pago": {**datos["pago"], "fecha_vencimiento": "2020-01"},
        },
    )
    assert tarjeta_vencida.status_code == 400
    cvv_invalido = client.post(
        "/reservas/mias/checkout",
        headers=headers_turista,
        json={
            **datos,
            "pago": {**datos["pago"], "cvv": "12"},
        },
    )
    assert cvv_invalido.status_code == 400
    checkout = client.post(
        "/reservas/mias/checkout", headers=headers_turista, json=datos
    )
    assert checkout.status_code == 201, checkout.text
    resultado = checkout.json()
    id_reserva = resultado["reserva"]["id_reserva"]
    assert resultado["reserva"]["estado"] == "CONFIRMADA"
    assert resultado["reserva"]["id_habitacion"] == habitacion["id_habitacion"]
    assert resultado["tipo_habitacion"] == "Doble"
    assert resultado["precio_noche"] == 1000.0
    assert resultado["costo_estadia"] == 3000.0
    assert resultado["costo_servicios"] == 550.0
    assert resultado["costo_total"] == 3550.0
    assert resultado["pago"]["estado"] == "PAGADO"
    assert resultado["pago"]["monto_total"] == 3550.0
    assert resultado["pago"]["referencia"].startswith(f"RNV-{id_reserva}-")
    assert "numero_tarjeta" not in resultado["pago"]
    assert "cvv" not in resultado["pago"]

    servicios_reserva = client.get(
        f"/reservas/{id_reserva}/servicios", headers=headers_turista
    )
    assert servicios_reserva.status_code == 200
    assert servicios_reserva.json()[0]["transporte"]["origen"] == "Aeropuerto de Palmerola"
    assert servicios_reserva.json()[0]["transporte"]["destino"] == (
        "Hotel Real de Nueva Valladolid, Comayagua"
    )
    saldo = client.get(
        f"/pagos/reservas/{id_reserva}/saldo", headers=headers_turista
    ).json()
    assert saldo["costo_total"] == 3550.0
    assert saldo["saldo_pendiente"] == 0.0
    pagos_reserva = client.get(
        f"/pagos/reservas/{id_reserva}", headers=headers_turista
    )
    assert pagos_reserva.status_code == 200
    assert pagos_reserva.json()[0]["referencia"] == resultado["pago"]["referencia"]
    with obtener_conexion() as connection:
        pago_guardado = connection.execute(
            "SELECT * FROM pagos WHERE id_pago = ?",
            (resultado["pago"]["id_pago"],),
        ).fetchone()
        columnas_pago = {row["name"] for row in connection.execute("PRAGMA table_info(pagos)")}
    assert "numero_tarjeta" not in columnas_pago
    assert "cvv" not in columnas_pago
    assert "4111111111111111" not in str(dict(pago_guardado))

    sin_detalles = client.post(
        "/reservas/mias/checkout",
        headers=headers_turista,
        json={
            **datos,
            "fecha_checkin": "2099-01-20",
            "fecha_checkout": "2099-01-21",
            "servicios": [{
                "id_servicio": servicio["id_servicio"],
                "cantidad": 1,
            }],
        },
    )
    assert sin_detalles.status_code == 400
    assert len(client.get("/reservas/mias", headers=headers_turista).json()) == 1

    datos_pago = {
        "metodo_pago": "TARJETA",
        "marca_tarjeta": "VISA",
        "tipo_tarjeta": "CREDITO",
    }
    datos_sensibles = {
        **datos_pago,
        "numero_tarjeta": "4111111111111111",
        "cvv": "123",
    }
    assert client.post(
        f"/pagos/reservas/{id_reserva}/pagar-total",
        headers=headers_turista,
        json=datos_sensibles,
    ).status_code == 400
    pago = client.post(
        f"/pagos/reservas/{id_reserva}/pagar-total",
        headers=headers_turista,
        json=datos_pago,
    )
    assert pago.status_code == 400
    assert client.post(
        f"/pagos/reservas/{id_reserva}/pagar-total",
        headers=headers_turista,
        json=datos_pago,
    ).status_code == 400
    assert client.post(
        f"/pagos/reservas/{id_reserva}/pagar-total",
        headers=headers_admin,
        json=datos_pago,
    ).status_code == 403


def test_registrar_pago_y_no_exceder_saldo_pendiente(api_client):
    client = api_client
    headers = admin_headers(client)
    _, reserva, huesped_headers = _crear_reserva_confirmada(client, headers)

    saldo_inicial = client.get(
        f"/pagos/reservas/{reserva['id_reserva']}/saldo", headers=huesped_headers
    ).json()
    assert saldo_inicial["costo_total"] == 3000.0
    assert saldo_inicial["saldo_pendiente"] == 3000.0

    pago_excesivo = client.post(
        f"/pagos/reservas/{reserva['id_reserva']}",
        headers=headers,
        json={"monto_total": 5000.0, "metodo_pago": "EFECTIVO"},
    )
    assert pago_excesivo.status_code == 400

    primer_pago = client.post(
        f"/pagos/reservas/{reserva['id_reserva']}",
        headers=headers,
        json={"monto_total": 2000.0, "metodo_pago": "TARJETA", "referencia": "AUT-01"},
    )
    assert primer_pago.status_code == 201
    assert primer_pago.json()["saldo_pendiente"] == 1000.0

    segundo_pago_excesivo = client.post(
        f"/pagos/reservas/{reserva['id_reserva']}",
        headers=headers,
        json={"monto_total": 1500.0, "metodo_pago": "EFECTIVO"},
    )
    assert segundo_pago_excesivo.status_code == 400

    pago_final = client.post(
        f"/pagos/reservas/{reserva['id_reserva']}",
        headers=headers,
        json={"monto_total": 1000.0, "metodo_pago": "EFECTIVO"},
    )
    assert pago_final.status_code == 201
    assert pago_final.json()["saldo_pendiente"] == 0.0

    pago_sobre_saldada = client.post(
        f"/pagos/reservas/{reserva['id_reserva']}",
        headers=headers,
        json={"monto_total": 1.0, "metodo_pago": "EFECTIVO"},
    )
    assert pago_sobre_saldada.status_code == 400

    pagos = client.get(f"/pagos/reservas/{reserva['id_reserva']}", headers=huesped_headers)
    assert pagos.status_code == 200
    assert len(pagos.json()) == 2


def test_consultar_disponibilidad_de_habitaciones_por_fecha(api_client):
    client = api_client
    headers = admin_headers(client)
    habitacion = client.post(
        "/habitaciones/", headers=headers,
        json={"numero_habitacion": "777", "tipo": "Suite", "precio_noche": 2500.0,
              "capacidad": 3, "estado": "DISPONIBLE"},
    ).json()

    disponibles_antes = client.get(
        "/habitaciones/disponibles?entrada=2099-06-01&salida=2099-06-05"
    )
    assert disponibles_antes.status_code == 200
    assert any(h["id_habitacion"] == habitacion["id_habitacion"] for h in disponibles_antes.json())

    huesped_headers, _ = crear_turista(client, "turista-disponibilidad@casona.hn")
    client.post(
        "/reservas/mias",
        headers=huesped_headers,
        json={
            "id_habitacion": habitacion["id_habitacion"],
            "fecha_checkin": "2099-06-01",
            "fecha_checkout": "2099-06-05",
            "cantidad_adultos": 1,
            "cantidad_ninos": 0,
        },
    )

    disponibles_despues = client.get(
        "/habitaciones/disponibles?entrada=2099-06-02&salida=2099-06-04"
    ).json()
    assert not any(h["id_habitacion"] == habitacion["id_habitacion"] for h in disponibles_despues)

    fechas_invalidas = client.get(
        "/habitaciones/disponibles?entrada=2099-06-05&salida=2099-06-01"
    )
    assert fechas_invalidas.status_code == 400


def test_reportes_ocupacion_mensual_y_resumen_csv(api_client):
    client = api_client
    headers = admin_headers(client)
    _crear_reserva_confirmada(client, headers)

    ocupacion = client.get("/reportes/ocupacion-mensual", headers=headers)
    assert ocupacion.status_code == 200
    cuerpo = ocupacion.json()
    assert len(cuerpo) == 12
    assert all("ocupacion_porcentaje" in mes for mes in cuerpo)

    sin_permiso = client.get("/reportes/ocupacion-mensual")
    assert sin_permiso.status_code == 401

    csv_resp = client.get("/reportes/resumen/csv", headers=headers)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "Reporte general del hotel" in csv_resp.text

    respaldo = client.post("/reportes/respaldo", headers=headers)
    assert respaldo.status_code == 200
    assert respaldo.json()["mensaje"].startswith("Respaldo")


def test_empleado_requiere_correo_corporativo(api_client):
    client = api_client
    headers = admin_headers(client)

    correo_no_corporativo = client.post(
        "/usuarios/empleados",
        headers=headers,
        json={"nombre": "Prueba", "email": "prueba@gmail.com", "rol": "recepcionista"},
    )
    assert correo_no_corporativo.status_code == 400

    correo_corporativo = client.post(
        "/usuarios/empleados",
        headers=headers,
        json={
            "nombre": "Recepción Nueva",
            "email": "recepcion.nueva@hotelrealnuevavalladolid.com",
            "rol": "recepcionista",
        },
    )
    assert correo_corporativo.status_code == 201


def test_listar_huespedes_para_personal(api_client):
    client = api_client
    headers = admin_headers(client)
    crear_turista(client, "huesped-listado@casona.hn")

    listado = client.get("/huespedes/", headers=headers)
    assert listado.status_code == 200
    assert any(h["email"] == "huesped-listado@casona.hn" for h in listado.json())

    sin_permiso = client.get("/huespedes/")
    assert sin_permiso.status_code == 401
