"""Pruebas de los módulos de administración: panel, habitaciones y reservas."""
from datetime import date, timedelta

from tests.conftest import admin_headers


def _fecha(dias: int) -> str:
    return (date.today() + timedelta(days=dias)).isoformat()


def _habitacion_nueva(client, headers, numero="901", capacidad=2, estado="DISPONIBLE"):
    respuesta = client.post("/habitaciones/", headers=headers, json={
        "numero_habitacion": numero, "tipo": "Prueba", "precio_noche": 1000,
        "capacidad": capacidad, "estado": estado,
    })
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def _reserva(habitacion, entrada, salida, adultos=1, ninos=0, estado="PENDIENTE"):
    return {
        "id_huesped": 1, "id_habitacion": habitacion["id_habitacion"],
        "fecha_checkin": _fecha(entrada), "fecha_checkout": _fecha(salida),
        "cantidad_adultos": adultos, "cantidad_ninos": ninos, "estado": estado,
    }


def test_panel_y_detalle_requieren_y_entregan_datos(api_client):
    assert api_client.get("/reportes/panel").status_code == 401
    headers = admin_headers(api_client)
    panel = api_client.get("/reportes/panel", headers=headers).json()
    for clave in ("ocupacion_porcentaje", "llegadas_hoy", "reservas_pendientes",
                  "ingresos_estimados", "reservas_recientes", "actividad_hoy"):
        assert clave in panel
    detalle = api_client.get("/reservas/detalle", headers=headers).json()
    assert detalle and "nombre_huesped" in detalle[0] and "total_estadia" in detalle[0]
    filtradas = api_client.get("/reservas/detalle?estado=CANCELADA", headers=headers).json()
    assert all(r["estado"] == "CANCELADA" for r in filtradas)


def test_crud_habitaciones_y_tipos(api_client):
    headers = admin_headers(api_client)
    habitacion = _habitacion_nueva(api_client, headers)
    duplicada = api_client.post("/habitaciones/", headers=headers, json={
        "numero_habitacion": "901", "tipo": "X", "precio_noche": 10, "capacidad": 1,
    })
    assert duplicada.status_code == 400
    invalida = api_client.post("/habitaciones/", headers=headers, json={
        "numero_habitacion": "902", "tipo": "X", "precio_noche": 0, "capacidad": 1,
    })
    assert invalida.status_code == 400
    tipos = api_client.get("/habitaciones/tipos").json()
    assert any(t["tipo"] == "Prueba" and t["total"] == 1 for t in tipos)
    editada = api_client.put(f"/habitaciones/{habitacion['id_habitacion']}", headers=headers, json={
        "numero_habitacion": "901", "tipo": "Prueba", "precio_noche": 1200,
        "capacidad": 3, "estado": "MANTENIMIENTO",
    })
    assert editada.status_code == 200 and editada.json()["precio_noche"] == 1200
    assert api_client.delete(f"/habitaciones/{habitacion['id_habitacion']}", headers=headers).status_code == 200
    assert api_client.get(f"/habitaciones/{habitacion['id_habitacion']}").status_code == 404


def test_reservas_reglas_de_negocio(api_client):
    headers = admin_headers(api_client)
    habitacion = _habitacion_nueva(api_client, headers, numero="902", capacidad=2)

    creada = api_client.post("/reservas/", headers=headers, json=_reserva(habitacion, 400, 403))
    assert creada.status_code == 201, creada.text

    # Capacidad excedida
    exceso = api_client.post("/reservas/", headers=headers, json=_reserva(habitacion, 410, 412, adultos=2, ninos=1))
    assert exceso.status_code == 400 and "capacidad" in exceso.json()["detail"]

    # Traslape en la misma habitación
    traslape = api_client.post("/reservas/", headers=headers, json=_reserva(habitacion, 402, 405))
    assert traslape.status_code == 400 and "ya tiene una reserva" in traslape.json()["detail"]

    # Salida el mismo día que otra entrada NO es traslape
    contigua = api_client.post("/reservas/", headers=headers, json=_reserva(habitacion, 403, 405))
    assert contigua.status_code == 201

    # Fechas inválidas y entrada pasada
    assert api_client.post("/reservas/", headers=headers, json=_reserva(habitacion, 420, 419)).status_code == 400
    pasada = api_client.post("/reservas/", headers=headers, json=_reserva(habitacion, -5, -3))
    assert pasada.status_code == 400 and "anterior a hoy" in pasada.json()["detail"]

    # Huésped o habitación inexistentes
    sin_huesped = {**_reserva(habitacion, 430, 432), "id_huesped": 99999}
    assert api_client.post("/reservas/", headers=headers, json=sin_huesped).status_code == 404

    # Cancelar libera la habitación; reactivar vuelve a validar el traslape
    id_reserva = creada.json()["reserva"]["id_reserva"]
    cancelada = api_client.patch(f"/reservas/{id_reserva}/estado", headers=headers, json={"estado": "CANCELADA"})
    assert cancelada.status_code == 200 and cancelada.json()["estado"] == "CANCELADA"
    nueva = api_client.post("/reservas/", headers=headers, json=_reserva(habitacion, 400, 402))
    assert nueva.status_code == 201
    reactivar = api_client.patch(f"/reservas/{id_reserva}/estado", headers=headers, json={"estado": "CONFIRMADA"})
    assert reactivar.status_code == 400

    # Habitación en mantenimiento no admite reservas
    mantenimiento = _habitacion_nueva(api_client, headers, numero="903", estado="MANTENIMIENTO")
    assert api_client.post("/reservas/", headers=headers, json=_reserva(mantenimiento, 400, 402)).status_code == 400
    ocupada = _habitacion_nueva(api_client, headers, numero="904", estado="OCUPADA")
    assert api_client.post(
        "/reservas/", headers=headers, json=_reserva(ocupada, 400, 402)
    ).status_code == 400

    # No se reduce la capacidad por debajo de una reserva activa
    dos_personas = api_client.post("/reservas/", headers=headers, json=_reserva(habitacion, 450, 452, adultos=2))
    assert dos_personas.status_code == 201
    reducir = api_client.put(f"/habitaciones/{habitacion['id_habitacion']}", headers=headers, json={
        "numero_habitacion": "902", "tipo": "Prueba", "precio_noche": 1000, "capacidad": 1,
        "estado": "DISPONIBLE",
    })
    assert reducir.status_code == 400 and "capacidad" in reducir.json()["detail"]

    # Eliminar
    assert api_client.delete(f"/reservas/{nueva.json()['reserva']['id_reserva']}", headers=headers).status_code == 200
    assert api_client.delete("/reservas/99999", headers=headers).status_code == 404


def test_disponibilidad_por_fecha(api_client):
    headers = admin_headers(api_client)
    habitacion = _habitacion_nueva(api_client, headers, numero="905")
    api_client.post("/reservas/", headers=headers, json=_reserva(habitacion, 500, 503))
    dentro = api_client.get(f"/habitaciones/disponibilidad?fecha={_fecha(501)}").json()
    fuera = api_client.get(f"/habitaciones/disponibilidad?fecha={_fecha(503)}").json()
    situacion = lambda lista: next(
        h["situacion"] for h in lista if h["id_habitacion"] == habitacion["id_habitacion"]
    )
    assert situacion(dentro) == "RESERVADA"
    assert situacion(fuera) == "DISPONIBLE"  # el día de salida la habitación queda libre


def test_no_existe_categoria_tour(api_client):
    headers = admin_headers(api_client)
    rechazado = api_client.post("/servicios/", headers=headers, json={
        "nombre_servicio": "Tour de prueba", "categoria": "TOUR", "precio": 100,
    })
    assert rechazado.status_code == 400
    assert not any(
        "tour" in s["nombre_servicio"].lower() or s["categoria"] == "TOUR"
        for s in api_client.get("/servicios/").json()
    )


def test_migracion_elimina_tours_de_una_base_antigua(tmp_path, monkeypatch):
    import sqlite3
    import database

    ruta = tmp_path / "antigua.db"
    con = sqlite3.connect(ruta)
    con.executescript("""
        CREATE TABLE servicios (id_servicio INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_servicio VARCHAR(100) NOT NULL, descripcion TEXT, precio DECIMAL(10,2) NOT NULL,
            categoria TEXT NOT NULL DEFAULT 'TOUR' CHECK (categoria IN ('HOSPEDAJE','TOUR','TRANSPORTE','RECREACION')),
            estado TEXT NOT NULL DEFAULT 'ACTIVO');
        CREATE TABLE reservas_servicios (id_reserva_servicio INTEGER PRIMARY KEY AUTOINCREMENT,
            id_reserva INTEGER, id_servicio INTEGER REFERENCES servicios(id_servicio),
            cantidad INTEGER, fecha_solicitud TEXT, costo_total DECIMAL(10,2));
        INSERT INTO servicios (nombre_servicio, descripcion, precio, categoria) VALUES
            ('Tour Centro', 'x', 300, 'TOUR'), ('Taller de cocina', 'x', 400, 'TOUR'),
            ('Desayuno', 'x', 150, 'HOSPEDAJE');
        INSERT INTO reservas_servicios (id_reserva, id_servicio, cantidad, costo_total) VALUES
            (1, 1, 2, 600), (1, 3, 1, 150);
    """)
    con.commit()
    con.close()
    monkeypatch.setattr(database, "RUTA_BD", ruta)

    database.eliminar_servicios_tour()

    con = sqlite3.connect(ruta)
    assert [f[0] for f in con.execute("SELECT nombre_servicio FROM servicios ORDER BY 1")] == ["Desayuno", "Taller de cocina"]
    assert con.execute("SELECT categoria FROM servicios WHERE nombre_servicio = 'Taller de cocina'").fetchone()[0] == "RECREACION"
    assert con.execute("SELECT COUNT(*) FROM reservas_servicios").fetchone()[0] == 1
    assert "'TOUR'" not in con.execute("SELECT sql FROM sqlite_master WHERE name = 'servicios'").fetchone()[0]
    con.close()


def _huesped(**cambios):
    datos = {
        "nombre_completo": "Pedro Prueba", "documento_identidad": "TEST-0001",
        "nacionalidad": "Hondureña", "email": "pedro.prueba@correo.hn",
        "telefono": "+504 9999-0001", "direccion": "Comayagua",
    }
    return {**datos, **cambios}


def test_crud_huespedes_y_validaciones(api_client):
    headers = admin_headers(api_client)
    assert api_client.get("/huespedes/").status_code == 401
    assert api_client.post("/huespedes/", json=_huesped()).status_code == 401

    creado = api_client.post("/huespedes/", headers=headers, json=_huesped())
    assert creado.status_code == 201, creado.text
    id_huesped = creado.json()["id_huesped"]

    # Unicidad de documento (sin distinguir mayúsculas) y de correo
    assert api_client.post("/huespedes/", headers=headers, json=_huesped(documento_identidad="test-0001", email=None)).status_code == 400
    assert api_client.post("/huespedes/", headers=headers, json=_huesped(documento_identidad="TEST-0002")).status_code == 400

    # Formato: correo, teléfono y obligatorios
    assert api_client.post("/huespedes/", headers=headers, json=_huesped(documento_identidad="T3", email="sin-arroba")).status_code == 400
    assert api_client.post("/huespedes/", headers=headers, json=_huesped(documento_identidad="TEST-0003", email=None, telefono="abc")).status_code == 400
    assert api_client.post("/huespedes/", headers=headers, json={"nombre_completo": "X"}).status_code == 400

    # El correo es opcional
    sin_correo = api_client.post("/huespedes/", headers=headers, json=_huesped(documento_identidad="TEST-0004", email=None))
    assert sin_correo.status_code == 201 and sin_correo.json()["email"] is None

    # Búsqueda y edición (puede conservar su propio documento)
    encontrados = api_client.get("/huespedes/?q=Pedro", headers=headers).json()
    assert any(h["id_huesped"] == id_huesped and h["total_reservas"] == 0 for h in encontrados)
    editado = api_client.put(f"/huespedes/{id_huesped}", headers=headers, json=_huesped(nombre_completo="Pedro Editado"))
    assert editado.status_code == 200 and editado.json()["nombre_completo"] == "Pedro Editado"
    assert api_client.put("/huespedes/99999", headers=headers, json=_huesped()).status_code == 404
    choque = api_client.put(f"/huespedes/{id_huesped}", headers=headers, json=_huesped(documento_identidad="TEST-0004", email=None))
    assert choque.status_code == 400

    # Historial, baja bloqueada con reservas y baja correcta sin ellas
    habitacion = _habitacion_nueva(api_client, headers, numero="906")
    reserva = {**_reserva(habitacion, 600, 602), "id_huesped": id_huesped}
    assert api_client.post("/reservas/", headers=headers, json=reserva).status_code == 201
    assert len(api_client.get(f"/huespedes/{id_huesped}/reservas", headers=headers).json()) == 1
    bloqueado = api_client.delete(f"/huespedes/{id_huesped}", headers=headers)
    assert bloqueado.status_code == 400 and "reservas" in bloqueado.json()["detail"]
    libre = sin_correo.json()["id_huesped"]
    assert api_client.delete(f"/huespedes/{libre}", headers=headers).status_code == 200
    assert api_client.get(f"/huespedes/{libre}", headers=headers).status_code == 404
    assert api_client.delete(f"/huespedes/{libre}", headers=headers).status_code == 404
