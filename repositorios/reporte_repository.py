"""Consultas agregadas para supervisión y reportes administrativos."""
import calendar
from datetime import date, timedelta

from database import obtener_conexion


def _restar_meses(fecha: date, cantidad: int) -> date:
    """Devuelve el primer día del mes que está `cantidad` meses antes."""
    mes_total = fecha.month - 1 - cantidad
    anio = fecha.year + mes_total // 12
    mes = mes_total % 12 + 1
    return date(anio, mes, 1)


class ReporteRepository:
    """Resume inventario, huéspedes, estados e ingresos estimados."""

    def ocupacion_mensual(self, meses: int = 12) -> list[dict]:
        """Porcentaje de ocupación por mes de los últimos `meses` meses.

        Ocupación = noches reservadas (estado distinto de CANCELADA) entre
        noches-habitación disponibles ese mes (total habitaciones x días).
        """
        with obtener_conexion() as con:
            total_habitaciones = con.execute(
                "SELECT COUNT(*) AS total FROM habitaciones"
            ).fetchone()["total"]
            reservas = con.execute(
                "SELECT fecha_checkin, fecha_checkout FROM reservas "
                "WHERE estado != 'CANCELADA'"
            ).fetchall()

        hoy = date.today()
        primer_mes_actual = date(hoy.year, hoy.month, 1)
        meses_ordenados = [
            _restar_meses(primer_mes_actual, offset)
            for offset in range(meses - 1, -1, -1)
        ]
        noches_por_mes = {(mes.year, mes.month): 0 for mes in meses_ordenados}

        for reserva in reservas:
            dia = date.fromisoformat(reserva["fecha_checkin"])
            salida = date.fromisoformat(reserva["fecha_checkout"])
            limite = 0
            while dia < salida and limite < 730:
                clave = (dia.year, dia.month)
                if clave in noches_por_mes:
                    noches_por_mes[clave] += 1
                dia += timedelta(days=1)
                limite += 1

        resultado = []
        for mes in meses_ordenados:
            dias_en_mes = calendar.monthrange(mes.year, mes.month)[1]
            disponibles = total_habitaciones * dias_en_mes
            reservadas = noches_por_mes[(mes.year, mes.month)]
            porcentaje = round((reservadas / disponibles) * 100, 2) if disponibles else 0.0
            resultado.append({
                "anio": mes.year,
                "mes": mes.month,
                "etiqueta": mes.strftime("%Y-%m"),
                "noches_reservadas": reservadas,
                "noches_disponibles": disponibles,
                "ocupacion_porcentaje": porcentaje,
            })
        return resultado

    def indicadores_del_dia(self, hoy: str) -> dict:
        """Cifras de la portada del panel para la fecha `hoy` (AAAA-MM-DD)."""
        with obtener_conexion() as con:
            total = con.execute("SELECT COUNT(*) AS n FROM habitaciones").fetchone()["n"]
            ocupadas = con.execute(
                "SELECT COUNT(*) AS n FROM habitaciones AS h "
                "WHERE h.estado = 'OCUPADA' OR EXISTS ("
                "  SELECT 1 FROM reservas AS r WHERE r.id_habitacion = h.id_habitacion "
                "  AND r.estado = 'CONFIRMADA' "
                "  AND r.fecha_checkin <= ? AND r.fecha_checkout > ?)",
                (hoy, hoy),
            ).fetchone()["n"]
            llegadas = con.execute(
                "SELECT COUNT(*) AS n FROM reservas WHERE fecha_checkin = ? "
                "AND estado IN ('PENDIENTE', 'CONFIRMADA')",
                (hoy,),
            ).fetchone()["n"]
            pendientes = con.execute(
                "SELECT COUNT(*) AS n FROM reservas WHERE estado = 'PENDIENTE'"
            ).fetchone()["n"]
        return {
            "total_habitaciones": total,
            "habitaciones_ocupadas": ocupadas,
            "ocupacion_porcentaje": round(ocupadas / total * 100) if total else 0,
            "llegadas_hoy": llegadas,
            "reservas_pendientes": pendientes,
        }

    def resumen(self) -> dict:
        with obtener_conexion() as con:
            habitaciones = con.execute(
                "SELECT COUNT(*) AS total FROM habitaciones"
            ).fetchone()["total"]
            huespedes = con.execute(
                "SELECT COUNT(*) AS total FROM huespedes"
            ).fetchone()["total"]
            estados = con.execute(
                "SELECT estado, COUNT(*) AS total FROM reservas GROUP BY estado"
            ).fetchall()
            ingresos = con.execute(
                """SELECT COALESCE(SUM(
                       (julianday(r.fecha_checkout) - julianday(r.fecha_checkin))
                       * h.precio_noche
                   ), 0) AS total
                   FROM reservas AS r
                   JOIN habitaciones AS h ON h.id_habitacion = r.id_habitacion
                   WHERE r.estado IN ('CONFIRMADA', 'COMPLETADA')"""
            ).fetchone()["total"]
        return {
            "total_habitaciones": habitaciones,
            "total_huespedes": huespedes,
            "reservas_por_estado": {fila["estado"]: fila["total"] for fila in estados},
            "ingresos_confirmados_estimados": round(ingresos, 2),
        }

    def reporte_operativo(self, desde: str, hasta: str) -> dict:
        """Agregados de ocupación, consumos, estados y pagos para un rango."""
        hasta_exclusivo = (date.fromisoformat(hasta) + timedelta(days=1)).isoformat()
        origen_sql = "CASE WHEN u.id_usuario IS NOT NULL OR hu.documento_identidad LIKE 'WEB-%' THEN 'WEB' ELSE 'PRESENCIAL' END"
        with obtener_conexion() as con:
            noches = con.execute(
                """SELECT COALESCE(SUM(julianday(MIN(r.fecha_checkout, ?)) -
                                      julianday(MAX(r.fecha_checkin, ?))), 0) AS total
                   FROM reservas r WHERE r.estado != 'CANCELADA'
                     AND r.fecha_checkin < ? AND r.fecha_checkout > ?""",
                (hasta_exclusivo, desde, hasta_exclusivo, desde),
            ).fetchone()["total"]
            habitaciones = con.execute(
                "SELECT COUNT(*) AS total FROM habitaciones WHERE estado != 'MANTENIMIENTO'"
            ).fetchone()["total"]
            dias = (date.fromisoformat(hasta) - date.fromisoformat(desde)).days + 1
            ingresos_habitacion = con.execute(
                """SELECT ha.numero_habitacion, ha.tipo,
                          ROUND(SUM((julianday(MIN(r.fecha_checkout, ?)) -
                                     julianday(MAX(r.fecha_checkin, ?))) * ha.precio_noche), 2) AS ingreso_estimado
                   FROM reservas r JOIN habitaciones ha ON ha.id_habitacion = r.id_habitacion
                   WHERE r.estado != 'CANCELADA' AND r.fecha_checkin < ? AND r.fecha_checkout > ?
                   GROUP BY ha.id_habitacion ORDER BY ingreso_estimado DESC, ha.id_habitacion""",
                (hasta_exclusivo, desde, hasta_exclusivo, desde),
            ).fetchall()
            ingresos_servicio = con.execute(
                """SELECT s.nombre_servicio, s.categoria, ROUND(SUM(rs.costo_total), 2) AS ingreso
                   FROM reservas_servicios rs JOIN servicios s ON s.id_servicio = rs.id_servicio
                   WHERE rs.fecha_solicitud >= ? AND rs.fecha_solicitud < ?
                   GROUP BY s.id_servicio ORDER BY ingreso DESC, s.id_servicio""",
                (desde, hasta_exclusivo),
            ).fetchall()
            por_metodo = con.execute(
                """SELECT p.metodo_pago, p.tipo_tarjeta, p.marca_tarjeta, p.estado,
                          COUNT(*) AS cantidad, ROUND(SUM(p.monto_total), 2) AS monto
                   FROM pagos p WHERE p.fecha_transaccion >= ? AND p.fecha_transaccion < ?
                   GROUP BY p.metodo_pago, p.tipo_tarjeta, p.marca_tarjeta, p.estado
                   ORDER BY p.metodo_pago, p.tipo_tarjeta, p.marca_tarjeta, p.estado""",
                (desde, hasta_exclusivo),
            ).fetchall()
            por_origen = con.execute(
                """SELECT """ + origen_sql + """ AS origen, COUNT(DISTINCT p.id_pago) AS abonos,
                          COUNT(DISTINCT r.id_reserva) AS reservas,
                          ROUND(SUM(CASE WHEN p.estado = 'PAGADO' THEN p.monto_total ELSE 0 END), 2) AS cobrado
                   FROM reservas r JOIN huespedes hu ON hu.id_huesped = r.id_huesped
                   LEFT JOIN usuarios u ON u.id_huesped = hu.id_huesped
                   LEFT JOIN pagos p ON p.id_reserva = r.id_reserva
                       AND p.fecha_transaccion >= ? AND p.fecha_transaccion < ?
                   WHERE r.fecha_reserva >= ? AND r.fecha_reserva < ?
                      OR p.id_pago IS NOT NULL
                   GROUP BY origen ORDER BY origen""",
                (desde, hasta_exclusivo, desde, hasta_exclusivo),
            ).fetchall()
            estados = con.execute(
                """SELECT estado, COUNT(*) AS cantidad FROM reservas
                   WHERE fecha_reserva >= ? AND fecha_reserva < ? GROUP BY estado ORDER BY estado""",
                (desde, hasta_exclusivo),
            ).fetchall()
        disponibles = habitaciones * dias
        return {
            "desde": desde, "hasta": hasta,
            "ocupacion": {
                "noches_ocupadas": round(noches, 2), "noches_disponibles": disponibles,
                "porcentaje": round(noches / disponibles * 100, 2) if disponibles else 0,
            },
            "habitaciones": [dict(fila) for fila in ingresos_habitacion],
            "servicios": [dict(fila) for fila in ingresos_servicio],
            "metodos_pago": [dict(fila) for fila in por_metodo],
            "origenes": [dict(fila) for fila in por_origen],
            "estados_reserva": [dict(fila) for fila in estados],
        }
