"""Repositorio de la tabla pagos (patrón Repository).

Hereda el CRUD genérico de RepositorioBase y agrega el cálculo del saldo
pendiente de una reserva: costo de hospedaje + servicios, menos lo ya pagado.
"""
import unicodedata

from database import obtener_conexion
from modelos.pago import Pago
from repositorios.repositorio_base import RepositorioBase


def _clave_filtro(valor: object) -> str:
    """Normaliza tildes, mayÃºsculas y separadores para comparar etiquetas."""
    descompuesto = unicodedata.normalize("NFKD", str(valor or "").casefold())
    return "".join(caracter for caracter in descompuesto
                   if caracter.isalnum() and not unicodedata.combining(caracter))


def _coincide_metodo(pago: dict, filtro: str) -> bool:
    clave = _clave_filtro(filtro)
    if not clave:
        return True
    metodo = _clave_filtro(pago.get("metodo_pago"))
    tipo = _clave_filtro(pago.get("tipo_tarjeta"))
    marca = _clave_filtro(pago.get("marca_tarjeta"))
    tarjeta = (metodo.startswith("tarjeta") or metodo in {"visa", "mastercard"}
               or tipo in {"credito", "debito"} or marca in {"visa", "mastercard"})
    if clave in {"tarjeta", "card"}:
        return tarjeta
    if clave in {"tarjetacredito", "tarjetadecredito", "creditcard", "credito"}:
        return tarjeta and ("credito" in metodo or tipo == "credito")
    if clave in {"tarjetadebito", "tarjetadedebito", "debitcard", "debito"}:
        return tarjeta and ("debito" in metodo or tipo == "debito")
    if clave == "efectivo":
        return metodo in {"efectivo", "cash"}
    if clave in {"transferencia", "transfer"}:
        return metodo in {"transferencia", "transfer", "banktransfer"}
    if clave in {"visa", "mastercard"}:
        return marca == clave or metodo == clave
    return metodo == clave


def _estado_visible(pago: dict) -> str:
    estado_pago = _clave_filtro(pago.get("estado"))
    estado_reserva = _clave_filtro(pago.get("estado_reserva"))
    if estado_pago in {"anulado", "anulada"}:
        return "ANULADO"
    if estado_reserva in {"pendiente", "pendientedeaprobacion"}:
        return "PENDIENTE"
    if estado_pago in {"pagado", "pagada", "paid"}:
        return "PAGADO"
    return str(pago.get("estado") or "").strip().upper()


def _coincide_estado(pago: dict, filtro: str) -> bool:
    clave = _clave_filtro(filtro)
    if not clave:
        return True
    estado = _clave_filtro(_estado_visible(pago))
    if clave in {"pendiente", "reservapendiente", "pendientedeaprobacion",
                 "reservapendientedeaprobacion"}:
        return estado == "pendiente"
    if clave in {"pagado", "pagada", "paid"}:
        return estado == "pagado"
    if clave in {"anulado", "anulada", "void"}:
        return estado == "anulado"
    return estado == clave


class PagoRepository(RepositorioBase):
    """Comunicación con la base de datos para la tabla pagos."""

    def __init__(self):
        super().__init__(nombre_tabla="pagos", columna_id="id_pago")

    def origen_reserva(self, id_reserva: int) -> str | None:
        """Clasifica Web frente a mostrador usando el vínculo de cuenta/perfil."""
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT CASE WHEN u.id_usuario IS NOT NULL "
                "OR h.documento_identidad LIKE 'WEB-%' THEN 'WEB' "
                "ELSE 'PRESENCIAL' END AS origen "
                "FROM reservas r JOIN huespedes h ON h.id_huesped = r.id_huesped "
                "LEFT JOIN usuarios u ON u.id_huesped = h.id_huesped "
                "WHERE r.id_reserva = ?",
                (id_reserva,),
            ).fetchone()
        return fila["origen"] if fila else None

    def crear(self, pago: Pago) -> int:
        """Inserta un pago y devuelve su id_pago nuevo."""
        return self._insertar({
            "id_reserva": pago.id_reserva,
            "monto_total": pago.monto_total,
            "metodo_pago": pago.metodo_pago,
            "fecha_transaccion": pago.fecha_transaccion,
            "estado": pago.estado,
            "referencia": pago.referencia,
            "marca_tarjeta": pago.marca_tarjeta,
            "tipo_tarjeta": pago.tipo_tarjeta,
        })

    def listar_general(self, metodo: str = "", estado: str = "", origen: str = "",
                       desde: str = "", hasta: str = "") -> list[dict]:
        sql = """SELECT p.*, r.estado AS estado_reserva,
                        hu.nombre_completo AS nombre_huesped,
                        ha.numero_habitacion,
                        CASE WHEN u.id_usuario IS NOT NULL OR hu.documento_identidad LIKE 'WEB-%'
                             THEN 'WEB' ELSE 'PRESENCIAL' END AS origen
                 FROM pagos p JOIN reservas r ON r.id_reserva = p.id_reserva
                 JOIN huespedes hu ON hu.id_huesped = r.id_huesped
                 LEFT JOIN habitaciones ha ON ha.id_habitacion = r.id_habitacion
                 LEFT JOIN usuarios u ON u.id_huesped = hu.id_huesped
                 WHERE 1 = 1"""
        parametros: list = []
        if origen:
            sql += " AND (CASE WHEN u.id_usuario IS NOT NULL OR hu.documento_identidad LIKE 'WEB-%' THEN 'WEB' ELSE 'PRESENCIAL' END) = ?"
            parametros.append(origen)
        if desde:
            sql += " AND p.fecha_transaccion >= ?"
            parametros.append(desde)
        if hasta:
            sql += " AND p.fecha_transaccion <= ?"
            parametros.append(hasta)
        sql += " ORDER BY p.fecha_transaccion DESC, p.id_pago DESC"
        with obtener_conexion() as con:
            filas = con.execute(sql, parametros).fetchall()
        resultados = [dict(fila) for fila in filas]
        for fila in resultados:
            fila["estado_visual"] = _estado_visible(fila)
        return [fila for fila in resultados
                if _coincide_metodo(fila, metodo) and _coincide_estado(fila, estado)]

    def listar_saldos(self, origen: str = "", q: str = "") -> list[dict]:
        sql = """SELECT base.*, ROUND(base.total - base.pagado, 2) AS saldo_pendiente
                 FROM (
                   SELECT r.id_reserva, r.estado AS estado_reserva, r.fecha_checkin,
                          r.fecha_checkout, hu.nombre_completo AS nombre_huesped,
                          ha.numero_habitacion,
                          ROUND((julianday(r.fecha_checkout) - julianday(r.fecha_checkin))
                                * ha.precio_noche, 2) AS costo_hospedaje,
                          COALESCE((SELECT SUM(rs.costo_total) FROM reservas_servicios rs
                                    WHERE rs.id_reserva = r.id_reserva), 0) AS costo_servicios,
                          ROUND((julianday(r.fecha_checkout) - julianday(r.fecha_checkin))
                                * ha.precio_noche, 2)
                            + COALESCE((SELECT SUM(rs.costo_total) FROM reservas_servicios rs
                                        WHERE rs.id_reserva = r.id_reserva), 0) AS total,
                          COALESCE((SELECT SUM(p.monto_total) FROM pagos p
                                    WHERE p.id_reserva = r.id_reserva AND p.estado = 'PAGADO'), 0) AS pagado,
                          CASE WHEN u.id_usuario IS NOT NULL OR hu.documento_identidad LIKE 'WEB-%'
                               THEN 'WEB' ELSE 'PRESENCIAL' END AS origen
                   FROM reservas r JOIN huespedes hu ON hu.id_huesped = r.id_huesped
                   JOIN habitaciones ha ON ha.id_habitacion = r.id_habitacion
                   LEFT JOIN usuarios u ON u.id_huesped = hu.id_huesped
                   WHERE r.estado != 'CANCELADA'
                 ) base WHERE base.total > base.pagado"""
        parametros: list = []
        if origen:
            sql += " AND base.origen = ?"
            parametros.append(origen)
        if q:
            sql += " AND (CAST(base.id_reserva AS TEXT) LIKE ? OR base.nombre_huesped LIKE ? OR base.numero_habitacion LIKE ?)"
            parametros.extend([f"%{q}%"] * 3)
        sql += " ORDER BY base.fecha_checkin, base.id_reserva"
        with obtener_conexion() as con:
            filas = con.execute(sql, parametros).fetchall()
        return [dict(fila) for fila in filas]

    def obtener_detalle(self, id_pago: int) -> dict | None:
        with obtener_conexion() as con:
            fila = con.execute(
                """SELECT p.*, r.estado AS estado_reserva, hu.nombre_completo AS nombre_huesped,
                          ha.numero_habitacion,
                          CASE WHEN u.id_usuario IS NOT NULL OR hu.documento_identidad LIKE 'WEB-%'
                               THEN 'WEB' ELSE 'PRESENCIAL' END AS origen
                   FROM pagos p JOIN reservas r ON r.id_reserva = p.id_reserva
                   JOIN huespedes hu ON hu.id_huesped = r.id_huesped
                   LEFT JOIN habitaciones ha ON ha.id_habitacion = r.id_habitacion
                   LEFT JOIN usuarios u ON u.id_huesped = hu.id_huesped
                   WHERE p.id_pago = ? LIMIT 1""",
                (id_pago,),
            ).fetchone()
        return dict(fila) if fila else None

    def actualizar_estado(self, id_pago: int, estado: str) -> bool:
        with obtener_conexion() as con:
            cursor = con.execute(
                "UPDATE pagos SET estado = ? WHERE id_pago = ? AND estado = 'PAGADO'",
                (estado, id_pago),
            )
        return cursor.rowcount > 0

    def registrar_pago_total(
        self, id_reserva: int, id_huesped: int, pago: Pago
    ) -> int:
        """Cobra de forma atómica el saldo web completo de una reserva propia."""
        with obtener_conexion() as con:
            con.execute("BEGIN IMMEDIATE")
            reserva = con.execute(
                "SELECT id_huesped, estado FROM reservas WHERE id_reserva = ?",
                (id_reserva,),
            ).fetchone()
            if reserva is None or reserva["id_huesped"] != id_huesped:
                raise LookupError("No existe la reserva solicitada.")
            if reserva["estado"] not in {"CONFIRMADA", "COMPLETADA"}:
                raise ValueError(
                    "Solo puedes pagar reservas confirmadas o completadas."
                )

            costos = con.execute(
                """SELECT
                       ROUND((julianday(r.fecha_checkout) - julianday(r.fecha_checkin))
                             * h.precio_noche, 2)
                         + COALESCE((SELECT SUM(rs.costo_total)
                                     FROM reservas_servicios rs
                                     WHERE rs.id_reserva = r.id_reserva), 0)
                         - COALESCE((SELECT SUM(p.monto_total) FROM pagos p
                                     WHERE p.id_reserva = r.id_reserva
                                       AND p.estado = 'PAGADO'), 0) AS saldo
                   FROM reservas r
                   JOIN habitaciones h ON h.id_habitacion = r.id_habitacion
                   WHERE r.id_reserva = ?""",
                (id_reserva,),
            ).fetchone()
            saldo = round(float(costos["saldo"] or 0), 2)
            if saldo <= 0:
                raise ValueError("La reserva ya está completamente saldada.")

            cursor = con.execute(
                "INSERT INTO pagos "
                "(id_reserva, monto_total, metodo_pago, fecha_transaccion, estado, "
                "referencia, marca_tarjeta, tipo_tarjeta) "
                "VALUES (?, ?, ?, ?, 'PAGADO', ?, ?, ?)",
                (
                    id_reserva,
                    saldo,
                    pago.metodo_pago,
                    pago.fecha_transaccion,
                    pago.referencia,
                    pago.marca_tarjeta,
                    pago.tipo_tarjeta,
                ),
            )
            return cursor.lastrowid

    def listar_por_reserva(self, id_reserva: int) -> list[dict]:
        """Lista los pagos registrados para una reserva, del más reciente al más antiguo."""
        with obtener_conexion() as con:
            filas = con.execute(
                "SELECT * FROM pagos WHERE id_reserva = ? "
                "ORDER BY id_pago DESC",
                (id_reserva,),
            ).fetchall()
        return [dict(fila) for fila in filas]

    # ---- Cálculo del saldo pendiente ----

    def calcular_costo_hospedaje(self, id_reserva: int) -> float:
        """Costo de la estadía = noches x precio por noche de la habitación."""
        with obtener_conexion() as con:
            fila = con.execute(
                """SELECT COALESCE(
                       (julianday(r.fecha_checkout) - julianday(r.fecha_checkin))
                       * h.precio_noche, 0
                   ) AS total
                   FROM reservas AS r
                   JOIN habitaciones AS h ON h.id_habitacion = r.id_habitacion
                   WHERE r.id_reserva = ?""",
                (id_reserva,),
            ).fetchone()
        return round(fila["total"], 2) if fila else 0.0

    def calcular_total_servicios(self, id_reserva: int) -> float:
        """Suma el costo de los servicios turísticos agregados a la reserva."""
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT COALESCE(SUM(costo_total), 0) AS total "
                "FROM reservas_servicios WHERE id_reserva = ?",
                (id_reserva,),
            ).fetchone()
        return round(fila["total"], 2)

    def calcular_total_pagado(self, id_reserva: int) -> float:
        """Suma de todos los pagos ya registrados para la reserva."""
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT COALESCE(SUM(monto_total), 0) AS total FROM pagos "
                "WHERE id_reserva = ? AND estado = 'PAGADO'",
                (id_reserva,),
            ).fetchone()
        return round(fila["total"], 2)

    def calcular_costo_total(self, id_reserva: int) -> float:
        """Costo total de la reserva: hospedaje + servicios adicionales."""
        return round(
            self.calcular_costo_hospedaje(id_reserva)
            + self.calcular_total_servicios(id_reserva),
            2,
        )

    def calcular_saldo_pendiente(self, id_reserva: int) -> float:
        """Saldo que falta por pagar = costo total - pagos ya registrados."""
        return round(
            self.calcular_costo_total(id_reserva)
            - self.calcular_total_pagado(id_reserva),
            2,
        )
