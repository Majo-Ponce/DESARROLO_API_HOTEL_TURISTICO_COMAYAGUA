from datetime import date
import csv as csv_module
import io

from conftest import admin_headers, crear_turista


def _habitacion(client, headers, numero):
    return client.post("/habitaciones/", headers=headers, json={
        "numero_habitacion": numero, "tipo": "Doble", "precio_noche": 1000,
        "capacidad": 2, "estado": "DISPONIBLE",
    }).json()


def _reserva(client, headers, habitacion, id_huesped, estado="CONFIRMADA"):
    return client.post("/reservas/", headers=headers, json={
        "id_habitacion": habitacion["id_habitacion"], "id_huesped": id_huesped,
        "fecha_checkin": "2099-01-10", "fecha_checkout": "2099-01-12",
        "cantidad_adultos": 1, "cantidad_ninos": 0, "estado": estado,
    }).json()["reserva"]


def test_pagos_web_y_presenciales_saldo_filtros_y_anulacion(api_client):
    client = api_client
    admin = admin_headers(client)
    hoy = date.today().isoformat()
    reporte_inicial = client.get(f"/reportes/operativo?desde={hoy}&hasta={hoy}", headers=admin).json()
    inicial_por_origen = {fila["origen"]: fila for fila in reporte_inicial["origenes"]}
    web_inicial = inicial_por_origen.get("WEB", {}).get("cobrado", 0)
    presencial_inicial = inicial_por_origen.get("PRESENCIAL", {}).get("cobrado", 0)
    turista_headers, turista = crear_turista(client, "pago-web@casona.hn")
    room_web = _habitacion(client, admin, "941")
    reserva_web = _reserva(client, admin, room_web, turista["id_huesped"])

    sin_marca = client.post(f"/pagos/reservas/{reserva_web['id_reserva']}", headers=turista_headers, json={
        "monto_total": 500, "metodo_pago": "TARJETA", "tipo_tarjeta": "CREDITO",
    })
    assert sin_marca.status_code == 400
    pago_web = client.post(f"/pagos/reservas/{reserva_web['id_reserva']}", headers=turista_headers, json={
        "monto_total": 1200, "metodo_pago": "TARJETA", "tipo_tarjeta": "CREDITO",
        "marca_tarjeta": "VISA", "referencia": "SIM-WEB-1",
    })
    assert pago_web.status_code == 201, pago_web.text
    assert pago_web.json()["saldo_pendiente"] == 800
    assert pago_web.json()["pago"]["origen"] == "WEB"
    assert client.get(
        f"/pagos/reservas/{reserva_web['id_reserva']}/saldo",
        headers=turista_headers,
    ).json()["origen"] == "WEB"
    filtro_credito = client.get("/pagos/?metodo=TARJETA_CREDITO", headers=admin)
    assert filtro_credito.status_code == 200
    assert any(p["id_pago"] == pago_web.json()["pago"]["id_pago"] for p in filtro_credito.json())
    pago_debito = client.post(f"/pagos/reservas/{reserva_web['id_reserva']}", headers=admin, json={
        "monto_total": 100, "metodo_pago": "TARJETA", "tipo_tarjeta": "DEBITO",
        "marca_tarjeta": "MASTERCARD",
    })
    assert pago_debito.status_code == 201, pago_debito.text
    id_credito = pago_web.json()["pago"]["id_pago"]
    id_debito = pago_debito.json()["pago"]["id_pago"]
    for etiqueta in ("tarjeta de crédito", "TARJETA_CREDITO", "tarjeta de credito"):
        filas = client.get("/pagos/", params={"metodo": etiqueta}, headers=admin).json()
        assert any(p["id_pago"] == id_credito for p in filas)
    for etiqueta in ("Tarjeta de débito", "TARJETA_DEBITO", "tarjeta de debito"):
        filas = client.get("/pagos/", params={"metodo": etiqueta}, headers=admin).json()
        assert any(p["id_pago"] == id_debito for p in filas)
    filas_tarjeta = client.get("/pagos/", params={"metodo": "tarjeta"}, headers=admin).json()
    assert {id_credito, id_debito} <= {p["id_pago"] for p in filas_tarjeta}
    otro_turista, _ = crear_turista(client, "otro-pago-web@casona.hn")
    pago_ajeno = client.post(f"/pagos/reservas/{reserva_web['id_reserva']}", headers=otro_turista, json={
        "monto_total": 1, "metodo_pago": "EFECTIVO",
    })
    assert pago_ajeno.status_code == 404

    room_walkin = _habitacion(client, admin, "942")
    guest = client.post("/huespedes/", headers=admin, json={
        "nombre_completo": "Huesped Presencial", "documento_identidad": "PRES-942",
        "nacionalidad": "Hondureña", "email": None, "telefono": "+504 9999-2000",
        "direccion": "Comayagua",
    }).json()
    reserva_local = _reserva(client, admin, room_walkin, guest["id_huesped"])
    pago_local = client.post(f"/pagos/reservas/{reserva_local['id_reserva']}", headers=admin, json={
        "monto_total": 400, "metodo_pago": "EFECTIVO", "referencia": "CAJA-1",
    })
    assert pago_local.status_code == 201, pago_local.text
    assert pago_local.json()["pago"]["origen"] == "PRESENCIAL"
    assert client.get(
        f"/pagos/reservas/{reserva_local['id_reserva']}/saldo",
        headers=admin,
    ).json()["origen"] == "PRESENCIAL"
    for etiqueta in ("EFECTIVO", "Efectivo", "efectivo"):
        filas = client.get("/pagos/", params={"metodo": etiqueta}, headers=admin).json()
        assert any(p["id_pago"] == pago_local.json()["pago"]["id_pago"] for p in filas)
    pago_transferencia = client.post(f"/pagos/reservas/{reserva_local['id_reserva']}", headers=admin, json={
        "monto_total": 300, "metodo_pago": "TRANSFERENCIA",
    })
    assert pago_transferencia.status_code == 201, pago_transferencia.text
    for etiqueta in ("TRANSFERENCIA", "Transferencia", "transferencia"):
        filas = client.get("/pagos/", params={"metodo": etiqueta}, headers=admin).json()
        assert any(p["id_pago"] == pago_transferencia.json()["pago"]["id_pago"] for p in filas)
    assert any(p["id_pago"] == pago_local.json()["pago"]["id_pago"]
               for p in client.get("/pagos/", params={"estado": "pAgAdO"}, headers=admin).json())

    lista_web = client.get("/pagos/?origen=WEB", headers=admin)
    lista_local = client.get("/pagos/?origen=PRESENCIAL&metodo=EFECTIVO", headers=admin)
    assert lista_web.status_code == 200 and all(p["origen"] == "WEB" for p in lista_web.json())
    assert any(p["id_pago"] == pago_local.json()["pago"]["id_pago"]
               and p["origen"] == "PRESENCIAL" for p in lista_local.json())
    assert any(s["id_reserva"] == reserva_local["id_reserva"]
               for s in client.get("/pagos/saldos?origen=PRESENCIAL", headers=admin).json())

    anulado = client.patch(f"/pagos/{pago_web.json()['pago']['id_pago']}/anular",
                          headers=admin, json={"estado": "ANULADO"})
    assert anulado.status_code == 200
    anulado_debito = client.patch(f"/pagos/{id_debito}/anular", headers=admin,
                                  json={"estado": "ANULADO"})
    assert anulado_debito.status_code == 200
    anulados = client.get("/pagos/", params={"estado": "anulado"}, headers=admin).json()
    assert {id_credito, id_debito} <= {p["id_pago"] for p in anulados}
    assert anulado_debito.json()["saldo_pendiente"] == 2000
    assert client.get(f"/pagos/reservas/{reserva_web['id_reserva']}/saldo",
                      headers=turista_headers).json()["total_pagado"] == 0
    comparativa = client.get(f"/reportes/operativo?desde={hoy}&hasta={hoy}", headers=admin).json()
    por_origen = {fila["origen"]: fila for fila in comparativa["origenes"]}
    assert por_origen["PRESENCIAL"]["cobrado"] == presencial_inicial + 700
    assert por_origen["WEB"]["cobrado"] == web_inicial


def test_pagos_filtro_pendiente_es_estado_de_revision_de_reserva(api_client):
    client = api_client
    admin = admin_headers(client)
    headers, turista = crear_turista(client, "pago-reserva-pendiente@casona.hn")
    room = _habitacion(client, admin, "943")
    reserva = _reserva(client, admin, room, turista["id_huesped"], estado="PENDIENTE")
    pago = client.post(f"/pagos/reservas/{reserva['id_reserva']}", headers=admin, json={
        "monto_total": 250, "metodo_pago": "EFECTIVO",
    })
    assert pago.status_code == 201, pago.text
    fila = client.get("/pagos/?estado=PENDIENTE", headers=admin).json()
    assert any(p["id_pago"] == pago.json()["pago"]["id_pago"]
               and p["estado_visual"] == "PENDIENTE" for p in fila)
    fila_alias = client.get("/pagos/", params={"estado": "Reserva pendiente de aprobación"},
                            headers=admin).json()
    assert any(p["id_pago"] == pago.json()["pago"]["id_pago"] for p in fila_alias)
    assert all(p["estado_visual"] == "PENDIENTE" for p in fila_alias)
    reservas_pendientes = client.get("/reservas/detalle?estado=PENDIENTE", headers=admin).json()
    assert reservas_pendientes and all(r["estado"] == "PENDIENTE" for r in reservas_pendientes)


def test_reportes_por_rango_exportacion_y_configuracion(api_client):
    client = api_client
    admin = admin_headers(client)
    for pagina in ("/admin_pagos.html", "/admin_reportes.html", "/admin_configuracion.html"):
        respuesta_pagina = client.get(pagina)
        assert respuesta_pagina.status_code == 200
        assert "no-store" in respuesta_pagina.headers["cache-control"]
    desde = date.today().isoformat()
    hasta = desde
    pagina = client.get("/admin_reportes.html")
    assert pagina.status_code == 200 and "no-store" in pagina.headers["cache-control"]

    reporte = client.get(f"/reportes/operativo?desde={desde}&hasta={hasta}", headers=admin)
    assert reporte.status_code == 200, reporte.text
    cuerpo = reporte.json()
    assert cuerpo["desde"] == desde and "ocupacion" in cuerpo
    assert "metodos_pago" in cuerpo and "origenes" in cuerpo and "estados_reserva" in cuerpo
    csv = client.get(f"/reportes/operativo/csv?desde={desde}&hasta={hasta}", headers=admin)
    assert csv.status_code == 200 and "text/csv" in csv.headers["content-type"]
    assert "Hospedaje estimado por habitación" in csv.text
    assert csv.text.startswith("\ufeffsep=;\r\n")
    filas_csv = list(csv_module.reader(io.StringIO(csv.text.lstrip("\ufeff")), delimiter=";"))
    assert ["numero_habitacion", "tipo", "ingreso_estimado"] in filas_csv
    assert client.get("/reportes/operativo?desde=2026-12-02&hasta=2026-12-01",
                      headers=admin).status_code == 400

    config = client.get("/configuracion/", headers=admin)
    assert config.status_code == 200 and config.json()["hotel_nombre"] == "Hotel Real de Nueva Valladolid"
    actualizada = client.put("/configuracion/", headers=admin, json={
        "hotel_nombre": "Hotel Real de Nueva Valladolid", "ubicacion": "Comayagua, Honduras",
        "telefono": "+504 2772-0000", "email": "info@hotelreal.hn",
        "hora_checkin": "15:00", "hora_checkout": "11:00", "impuesto_porcentaje": 0,
    })
    assert actualizada.status_code == 200 and actualizada.json()["hora_checkin"] == "15:00"
    invalida = client.put("/configuracion/", headers=admin, json={
        "hotel_nombre": "Hotel", "ubicacion": "Comayagua", "email": "correo-invalido",
        "hora_checkin": "25:90", "hora_checkout": "11:00", "impuesto_porcentaje": 40,
    })
    assert invalida.status_code == 400
    assert client.get("/configuracion/").status_code == 401
