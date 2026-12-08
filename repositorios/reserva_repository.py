"""Repositorio de la tabla reservas (patrón Repository).

Hereda el CRUD genérico de RepositorioBase y agrega la consulta clave
del negocio: detectar reservas que se TRASLAPAN en fechas para la
misma habitación (el problema real del hotel: la sobreventa).
"""
from datetime import date
import json
import secrets

from modelos.reserva import Reserva
from repositorios.repositorio_base import RepositorioBase
from database import obtener_conexion


class ReservaRepository(RepositorioBase):
    """Comunicación con la base de datos para la tabla reservas."""

    def __init__(self):
        super().__init__(nombre_tabla="reservas", columna_id="id_reserva")

    def crear(self, reserva: Reserva) -> int:
        """Inserta una reserva y devuelve su id_reserva nuevo."""
        return self._insertar({
            "id_huesped": reserva.id_huesped,
            "id_habitacion": reserva.id_habitacion,
            "fecha_reserva": reserva.fecha_reserva,
            "fecha_checkin": reserva.fecha_checkin,
            "fecha_checkout": reserva.fecha_checkout,
            "cantidad_adultos": reserva.cantidad_adultos,
            "cantidad_ninos": reserva.cantidad_ninos,
            "estado": reserva.estado,
        })

    def actualizar(self, id_reserva: int, reserva: Reserva) -> bool:
        """Actualiza todos los campos de una reserva existente."""
        return self._actualizar(id_reserva, {
            "id_huesped": reserva.id_huesped,
            "id_habitacion": reserva.id_habitacion,
            "fecha_reserva": reserva.fecha_reserva,
            "fecha_checkin": reserva.fecha_checkin,
            "fecha_checkout": reserva.fecha_checkout,
            "cantidad_adultos": reserva.cantidad_adultos,
            "cantidad_ninos": reserva.cantidad_ninos,
            "estado": reserva.estado,
        })

    def listar_por_huesped(self, id_huesped: int) -> list[dict]:
        """Lista solo las reservas asociadas a un huésped autenticado."""
        with obtener_conexion() as con:
            filas = con.execute(
                "SELECT * FROM reservas WHERE id_huesped = ? "
                "ORDER BY fecha_checkin DESC, id_reserva DESC",
                (id_huesped,),
            ).fetchall()
        return [dict(fila) for fila in filas]

    def listar_detalle(self, texto: str = "", estado: str = "",
                       limite: int | None = None) -> list[dict]:
        """Reservas con nombre del huésped y datos de la habitación.

        `texto` busca por id, huésped, número o tipo de habitación;
        `estado` filtra por estado exacto. Lo más reciente va primero.
        """
        sql = (
            "SELECT r.*, hu.nombre_completo AS nombre_huesped, "
            "ha.numero_habitacion, ha.tipo AS tipo_habitacion, "
            "CAST(julianday(r.fecha_checkout) - julianday(r.fecha_checkin) AS INTEGER) AS noches, "
            "ROUND(CAST(julianday(r.fecha_checkout) - julianday(r.fecha_checkin) AS INTEGER) "
            "* COALESCE(ha.precio_noche, 0), 2) AS total_estadia "
            "FROM reservas AS r "
            "LEFT JOIN huespedes AS hu ON hu.id_huesped = r.id_huesped "
            "LEFT JOIN habitaciones AS ha ON ha.id_habitacion = r.id_habitacion "
            "WHERE 1 = 1"
        )
        parametros: list = []
        if texto:
            sql += (
                " AND (CAST(r.id_reserva AS TEXT) = ? OR hu.nombre_completo LIKE ? "
                "OR ha.numero_habitacion LIKE ? OR ha.tipo LIKE ?)"
            )
            comodin = f"%{texto}%"
            parametros += [texto, comodin, comodin, comodin]
        if estado:
            sql += " AND r.estado = ?"
            parametros.append(estado)
        sql += " ORDER BY r.id_reserva DESC"
        if limite:
            sql += " LIMIT ?"
            parametros.append(limite)
        with obtener_conexion() as con:
            filas = con.execute(sql, parametros).fetchall()
        return [dict(fila) for fila in filas]

    def movimientos_del_dia(self, dia: str) -> list[dict]:
        """Entradas y salidas programadas para una fecha (sin canceladas)."""
        with obtener_conexion() as con:
            filas = con.execute(
                "SELECT r.id_reserva, r.fecha_checkin, r.fecha_checkout, r.estado, "
                "hu.nombre_completo AS nombre_huesped, ha.numero_habitacion "
                "FROM reservas AS r "
                "LEFT JOIN huespedes AS hu ON hu.id_huesped = r.id_huesped "
                "LEFT JOIN habitaciones AS ha ON ha.id_habitacion = r.id_habitacion "
                "WHERE r.estado != 'CANCELADA' "
                "AND (r.fecha_checkin = ? OR r.fecha_checkout = ?) "
                "ORDER BY r.id_reserva",
                (dia, dia),
            ).fetchall()
        return [dict(fila) for fila in filas]

    def actualizar_estado(self, id_reserva: int, estado: str) -> bool:
        """Actualiza el estado de una reserva sin cambiar sus demás datos."""
        with obtener_conexion() as con:
            cursor = con.execute(
                "UPDATE reservas SET estado = ? WHERE id_reserva = ?",
                (estado, id_reserva),
            )
        return cursor.rowcount > 0

    def crear_checkout(self, id_huesped: int, datos: dict) -> dict:
        """Crea una reserva Web, servicios y pago total en una transacción."""
        entrada = datos["fecha_checkin"]
        salida = datos["fecha_checkout"]
        if entrada < date.today().isoformat():
            raise ValueError("La fecha de entrada no puede ser anterior a hoy.")

        with obtener_conexion() as con:
            con.execute("BEGIN IMMEDIATE")
            tipo = datos["tipo_habitacion"]
            ocupantes = datos["cantidad_adultos"] + datos["cantidad_ninos"]
            existe_tipo = con.execute(
                "SELECT 1 FROM habitaciones WHERE tipo = ? LIMIT 1",
                (tipo,),
            ).fetchone()
            if existe_tipo is None:
                raise LookupError(f"No existe el tipo de habitación '{tipo}'.")

            habitacion = con.execute(
                "SELECT ha.* FROM habitaciones AS ha "
                "WHERE ha.tipo = ? AND ha.estado = 'DISPONIBLE' "
                "AND ha.capacidad >= ? "
                "AND NOT EXISTS ("
                "SELECT 1 FROM reservas AS r "
                "WHERE r.id_habitacion = ha.id_habitacion "
                "AND r.estado NOT IN ('CANCELADA', 'COMPLETADA') "
                "AND r.fecha_checkin < ? AND r.fecha_checkout > ?"
                ") ORDER BY ha.precio_noche, ha.id_habitacion LIMIT 1",
                (tipo, ocupantes, salida, entrada),
            ).fetchone()
            if habitacion is None:
                raise ValueError(
                    f"No hay habitaciones tipo '{tipo}' disponibles para esas "
                    "fechas y cantidad de personas."
                )

            servicios_preparados = []
            for item in datos["servicios"]:
                servicio = con.execute(
                    "SELECT id_servicio, nombre_servicio, categoria, precio, estado "
                    "FROM servicios WHERE id_servicio = ?",
                    (item["id_servicio"],),
                ).fetchone()
                if servicio is None:
                    raise LookupError(
                        f"No existe el servicio con id {item['id_servicio']}."
                    )
                if servicio["estado"] != "ACTIVO":
                    raise ValueError(
                        f"El servicio {servicio['nombre_servicio']} no está disponible."
                    )

                transporte = item.get("transporte")
                es_transporte = servicio["categoria"].strip().upper() == "TRANSPORTE"
                if es_transporte and not transporte:
                    raise ValueError(
                        "Completa origen, fecha, hora y tipo para el transporte."
                    )
                if not es_transporte and transporte:
                    raise ValueError(
                        "Los detalles de traslado solo aplican a servicios de transporte."
                    )
                detalles = None
                if transporte:
                    detalles = {
                        **transporte,
                        "destino": "Hotel Real de Nueva Valladolid, Comayagua",
                    }
                costo = round(float(servicio["precio"]) * item["cantidad"], 2)
                servicios_preparados.append({
                    "id_servicio": servicio["id_servicio"],
                    "nombre_servicio": servicio["nombre_servicio"],
                    "categoria": servicio["categoria"],
                    "cantidad": item["cantidad"],
                    "costo_total": costo,
                    "transporte": detalles,
                })

            noches = (
                date.fromisoformat(salida) - date.fromisoformat(entrada)
            ).days
            costo_estadia = round(noches * float(habitacion["precio_noche"]), 2)
            costo_servicios = round(
                sum(item["costo_total"] for item in servicios_preparados), 2
            )
            reserva = con.execute(
                "INSERT INTO reservas "
                "(id_huesped, id_habitacion, fecha_reserva, fecha_checkin, "
                "fecha_checkout, cantidad_adultos, cantidad_ninos, estado) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'CONFIRMADA')",
                (
                    id_huesped,
                    habitacion["id_habitacion"],
                    date.today().isoformat(),
                    entrada,
                    salida,
                    datos["cantidad_adultos"],
                    datos["cantidad_ninos"],
                ),
            )
            id_reserva = reserva.lastrowid
            for item in servicios_preparados:
                con.execute(
                    "INSERT INTO reservas_servicios "
                    "(id_reserva, id_servicio, cantidad, fecha_solicitud, "
                    "costo_total, detalles) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        id_reserva,
                        item["id_servicio"],
                        item["cantidad"],
                        date.today().isoformat(),
                        item["costo_total"],
                        json.dumps(item["transporte"], ensure_ascii=False)
                        if item["transporte"] else "",
                    ),
                )

            costo_total = round(costo_estadia + costo_servicios, 2)
            referencia = f"RNV-{id_reserva}-{secrets.token_hex(4).upper()}"
            pago = datos["pago"]
            pago_cursor = con.execute(
                "INSERT INTO pagos "
                "(id_reserva, monto_total, metodo_pago, fecha_transaccion, estado, "
                "referencia, marca_tarjeta, tipo_tarjeta) "
                "VALUES (?, ?, 'TARJETA', ?, 'PAGADO', ?, ?, ?)",
                (
                    id_reserva,
                    costo_total,
                    date.today().isoformat(),
                    referencia,
                    pago["marca_tarjeta"],
                    pago["tipo_tarjeta"],
                ),
            )

        return {
            "id_reserva": id_reserva,
            "id_habitacion": habitacion["id_habitacion"],
            "tipo_habitacion": habitacion["tipo"],
            "noches": noches,
            "precio_noche": float(habitacion["precio_noche"]),
            "costo_estadia": costo_estadia,
            "servicios": servicios_preparados,
            "costo_servicios": costo_servicios,
            "costo_total": costo_total,
            "pago": {
                "id_pago": pago_cursor.lastrowid,
                "id_reserva": id_reserva,
                "monto_total": costo_total,
                "metodo_pago": "TARJETA",
                "fecha_transaccion": date.today().isoformat(),
                "estado": "PAGADO",
                "referencia": referencia,
                "marca_tarjeta": pago["marca_tarjeta"],
                "tipo_tarjeta": pago["tipo_tarjeta"],
            },
        }

    def crear_reserva_presencial_nuevo_huesped(self, datos: dict) -> tuple[int, float]:
        """Crea huésped sin cuenta y reserva confirmada en una transacción."""
        with obtener_conexion() as con:
            con.execute("BEGIN IMMEDIATE")
            habitacion = con.execute(
                "SELECT * FROM habitaciones WHERE id_habitacion = ?",
                (datos["id_habitacion"],),
            ).fetchone()
            if habitacion is None:
                raise LookupError("No existe la habitación solicitada.")
            if habitacion["estado"] != "DISPONIBLE":
                raise ValueError("La habitación no está habilitada para reservas.")
            if datos["cantidad_adultos"] + datos["cantidad_ninos"] > habitacion["capacidad"]:
                raise ValueError("La cantidad de huéspedes supera la capacidad.")
            entrada = datos["fecha_checkin"].isoformat()
            salida = datos["fecha_checkout"].isoformat()
            if entrada < date.today().isoformat():
                raise ValueError("La fecha de entrada no puede ser anterior a hoy.")
            conflicto = con.execute(
                "SELECT 1 FROM reservas WHERE id_habitacion = ? "
                "AND estado NOT IN ('CANCELADA', 'COMPLETADA') "
                "AND fecha_checkin < ? AND fecha_checkout > ? LIMIT 1",
                (datos["id_habitacion"], salida, entrada),
            ).fetchone()
            if conflicto:
                raise ValueError("La habitación ya está reservada en esas fechas.")
            documento = datos["documento_identidad"].strip()
            if con.execute(
                "SELECT 1 FROM huespedes WHERE lower(trim(documento_identidad)) = lower(trim(?)) LIMIT 1",
                (documento,),
            ).fetchone():
                raise ValueError("Ese documento ya pertenece a un huésped registrado.")
            correo = (datos.get("email") or "").strip().lower() or None
            if correo and con.execute(
                "SELECT 1 FROM huespedes WHERE lower(trim(email)) = lower(trim(?)) LIMIT 1",
                (correo,),
            ).fetchone():
                raise ValueError("Ese correo ya pertenece a un huésped registrado.")
            guest = con.execute(
                "INSERT INTO huespedes (nombre_completo, documento_identidad, nacionalidad, email, telefono, direccion) "
                "VALUES (?, ?, ?, ?, ?, '')",
                (datos["nombre_completo"], documento, datos.get("nacionalidad", "No especificada"), correo, datos["telefono"]),
            )
            reserva = con.execute(
                "INSERT INTO reservas (id_huesped, id_habitacion, fecha_reserva, fecha_checkin, fecha_checkout, cantidad_adultos, cantidad_ninos, estado) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'CONFIRMADA')",
                (guest.lastrowid, datos["id_habitacion"], date.today().isoformat(), entrada, salida,
                 datos["cantidad_adultos"], datos["cantidad_ninos"]),
            )
            return reserva.lastrowid, float(habitacion["precio_noche"])

    # ---- Consulta propia del negocio ----

    def hay_traslape(self, id_habitacion: int, fecha_checkin: str,
                     fecha_checkout: str, excluir_id: int = None) -> bool:
        """True si la habitación ya tiene una reserva activa que se
        traslapa con el rango [fecha_checkin, fecha_checkout).

        Dos rangos se traslapan cuando:
            checkin_existente < checkout_nuevo  Y  checkout_existente > checkin_nuevo

        Se ignoran las reservas CANCELADAS y COMPLETADAS porque ya no
        ocupan la habitación. `excluir_id` se usa al ACTUALIZAR una
        reserva, para no compararla consigo misma.
        """
        sql = (
            "SELECT COUNT(*) AS total FROM reservas "
            "WHERE id_habitacion = ? "
            "AND estado NOT IN ('CANCELADA', 'COMPLETADA') "
            "AND fecha_checkin < ? "
            "AND fecha_checkout > ?"
        )
        parametros: list = [id_habitacion, fecha_checkout, fecha_checkin]
        if excluir_id is not None:
            sql += " AND id_reserva != ?"
            parametros.append(excluir_id)
        with obtener_conexion() as con:
            fila = con.execute(sql, parametros).fetchone()
        return fila["total"] > 0
