"""Repositorio de la tabla servicios (patrón Repository).

Hereda el CRUD genérico de RepositorioBase y agrega el detalle de
servicios turísticos aplicados a una reserva (tabla reservas_servicios).
"""
from datetime import date
import json

from database import obtener_conexion
from modelos.servicio import Servicio
from repositorios.repositorio_base import RepositorioBase


class ServicioRepository(RepositorioBase):
    """Comunicación con la base de datos para servicios y su detalle."""

    def __init__(self):
        super().__init__(nombre_tabla="servicios", columna_id="id_servicio")

    def crear(self, servicio: Servicio) -> int:
        """Inserta un servicio turístico y devuelve su id nuevo."""
        return self._insertar({
            "nombre_servicio": servicio.nombre_servicio,
            "categoria": servicio.categoria,
            "descripcion": servicio.descripcion,
            "precio": servicio.precio,
            "estado": servicio.estado,
        })

    def actualizar(self, id_servicio: int, servicio: Servicio) -> bool:
        """Actualiza todos los campos de un servicio existente."""
        return self._actualizar(id_servicio, {
            "nombre_servicio": servicio.nombre_servicio,
            "categoria": servicio.categoria,
            "descripcion": servicio.descripcion,
            "precio": servicio.precio,
            "estado": servicio.estado,
        })

    # ---- Consultas propias del negocio ----

    def listar_por_categoria(self, categoria: str | None = None,
                             solo_activos: bool = False) -> list[dict]:
        """Lista servicios, opcionalmente filtrados por categoría/estado."""
        sql = "SELECT * FROM servicios WHERE 1 = 1"
        parametros: list = []
        if categoria is not None:
            sql += " AND categoria = ?"
            parametros.append(categoria)
        if solo_activos:
            sql += " AND estado = 'ACTIVO'"
        sql += " ORDER BY categoria, nombre_servicio"
        with obtener_conexion() as con:
            filas = con.execute(sql, parametros).fetchall()
        return [dict(fila) for fila in filas]

    def existe_nombre(self, nombre_servicio: str, excluir_id: int = None) -> bool:
        """True si ya existe un servicio con ese nombre (sin distinguir mayúsculas)."""
        sql = ("SELECT COUNT(*) AS total FROM servicios "
               "WHERE lower(nombre_servicio) = lower(?)")
        parametros: list = [nombre_servicio]
        if excluir_id is not None:
            sql += " AND id_servicio != ?"
            parametros.append(excluir_id)
        with obtener_conexion() as con:
            fila = con.execute(sql, parametros).fetchone()
        return fila["total"] > 0

    def tiene_uso_en_reservas(self, id_servicio: int) -> bool:
        """True si el servicio ya fue agregado a alguna reserva."""
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT COUNT(*) AS total FROM reservas_servicios "
                "WHERE id_servicio = ?",
                (id_servicio,),
            ).fetchone()
        return fila["total"] > 0

    # ---- Detalle de servicios por reserva ----

    def agregar_a_reserva(self, id_reserva: int, id_servicio: int,
                          cantidad: int = 1, transporte: dict = None) -> int:
        """Agrega un servicio a una reserva usando el precio vigente."""
        servicio = self.obtener_por_id(id_servicio)
        if servicio is None:
            raise LookupError(f"No existe el servicio con id {id_servicio}.")
        if servicio["estado"] != "ACTIVO":
            raise ValueError("El servicio no está disponible actualmente.")
        costo_total = round(cantidad * servicio["precio"], 2)
        detalles = None
        if transporte:
            detalles = {
                **transporte,
                "destino": "Hotel Real de Nueva Valladolid, Comayagua",
            }
        with obtener_conexion() as con:
            cursor = con.execute(
                "INSERT INTO reservas_servicios "
                "(id_reserva, id_servicio, cantidad, fecha_solicitud, costo_total, detalles) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (id_reserva, id_servicio, cantidad,
                 date.today().isoformat(), costo_total,
                 json.dumps(detalles, ensure_ascii=False) if detalles else ""),
            )
            return cursor.lastrowid

    def quitar_de_reserva(self, id_reserva: int, id_reserva_servicio: int) -> bool:
        """Quita un servicio agregado a una reserva en particular."""
        with obtener_conexion() as con:
            cursor = con.execute(
                "DELETE FROM reservas_servicios "
                "WHERE id_reserva_servicio = ? AND id_reserva = ?",
                (id_reserva_servicio, id_reserva),
            )
        return cursor.rowcount > 0

    def listar_servicios_de_reserva(self, id_reserva: int) -> list[dict]:
        """Lista el detalle de servicios agregados a una reserva."""
        with obtener_conexion() as con:
            filas = con.execute(
                """SELECT rs.id_reserva_servicio, rs.id_reserva, rs.id_servicio,
                          rs.cantidad, rs.costo_total, rs.fecha_solicitud,
                          rs.detalles, s.nombre_servicio, s.categoria
                   FROM reservas_servicios AS rs
                   JOIN servicios AS s ON s.id_servicio = rs.id_servicio
                   WHERE rs.id_reserva = ?
                   ORDER BY rs.id_reserva_servicio""",
                (id_reserva,),
            ).fetchall()
        servicios = []
        for fila in filas:
            servicio = dict(fila)
            detalles = servicio.pop("detalles")
            servicio["transporte"] = json.loads(detalles) if detalles else None
            servicios.append(servicio)
        return servicios

    def calcular_total_servicios(self, id_reserva: int) -> float:
        """Suma el costo de todos los servicios agregados a la reserva."""
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT COALESCE(SUM(costo_total), 0) AS total "
                "FROM reservas_servicios WHERE id_reserva = ?",
                (id_reserva,),
            ).fetchone()
        return round(fila["total"], 2)
