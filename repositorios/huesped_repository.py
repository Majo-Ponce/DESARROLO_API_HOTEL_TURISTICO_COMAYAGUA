"""Repositorio de la tabla huespedes (patrón Repository).

Hereda listar(), obtener_por_id() y eliminar() de RepositorioBase y agrega
el alta, la edición y las consultas propias del negocio: búsqueda, unicidad
de documento y correo, y las relaciones con reservas y cuentas de acceso.
"""
from database import obtener_conexion
from modelos.huesped import Huesped
from repositorios.repositorio_base import RepositorioBase


class HuespedRepository(RepositorioBase):
    """Comunicación con la base de datos para la tabla huespedes."""

    def __init__(self):
        super().__init__(nombre_tabla="huespedes", columna_id="id_huesped")

    @staticmethod
    def _columnas(huesped: Huesped) -> dict:
        return {
            "nombre_completo": huesped.nombre_completo,
            "documento_identidad": huesped.documento_identidad,
            "nacionalidad": huesped.nacionalidad,
            "email": huesped.email,
            "telefono": huesped.telefono,
            "direccion": huesped.direccion,
        }

    def crear(self, huesped: Huesped) -> int:
        """Inserta un huésped y devuelve su id_huesped nuevo."""
        return self._insertar(self._columnas(huesped))

    def actualizar(self, id_huesped: int, huesped: Huesped) -> bool:
        """Actualiza todos los campos de un huésped existente."""
        return self._actualizar(id_huesped, self._columnas(huesped))

    # ---- Consultas propias del negocio ----

    def listar_detalle(self, texto: str = "") -> list[dict]:
        """Huéspedes con su número de reservas y si tienen cuenta de acceso.

        `texto` busca por nombre, documento, correo o teléfono.
        """
        sql = (
            "SELECT h.*, "
            "(SELECT COUNT(*) FROM reservas r WHERE r.id_huesped = h.id_huesped) AS total_reservas, "
            "(SELECT COUNT(*) FROM reservas r WHERE r.id_huesped = h.id_huesped "
            " AND r.estado IN ('PENDIENTE', 'CONFIRMADA')) AS reservas_activas, "
            "EXISTS (SELECT 1 FROM usuarios u WHERE u.id_huesped = h.id_huesped) AS tiene_cuenta "
            "FROM huespedes AS h"
        )
        parametros: list = []
        if texto:
            sql += (
                " WHERE h.nombre_completo LIKE ? OR h.documento_identidad LIKE ? "
                "OR h.email LIKE ? OR h.telefono LIKE ?"
            )
            parametros = [f"%{texto}%"] * 4
        sql += " ORDER BY h.nombre_completo COLLATE NOCASE"
        with obtener_conexion() as con:
            filas = con.execute(sql, parametros).fetchall()
        return [{**dict(f), "tiene_cuenta": bool(f["tiene_cuenta"])} for f in filas]

    def _existe(self, columna: str, valor: str, excluir_id: int | None) -> bool:
        sql = f"SELECT COUNT(*) AS total FROM huespedes WHERE lower(trim({columna})) = lower(trim(?))"
        parametros: list = [valor]
        if excluir_id is not None:
            sql += " AND id_huesped != ?"
            parametros.append(excluir_id)
        with obtener_conexion() as con:
            return con.execute(sql, parametros).fetchone()["total"] > 0

    def existe_documento(self, documento: str, excluir_id: int | None = None) -> bool:
        """True si otro huésped ya tiene ese documento de identidad."""
        return self._existe("documento_identidad", documento, excluir_id)

    def existe_email(self, email: str, excluir_id: int | None = None) -> bool:
        """True si otro huésped ya usa ese correo."""
        return self._existe("email", email, excluir_id)

    def tiene_reservas(self, id_huesped: int) -> bool:
        """True si el huésped tiene reservas (no se puede borrar)."""
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT COUNT(*) AS total FROM reservas WHERE id_huesped = ?",
                (id_huesped,),
            ).fetchone()
        return fila["total"] > 0

    def tiene_cuenta(self, id_huesped: int) -> bool:
        """True si hay una cuenta de acceso vinculada al huésped."""
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT COUNT(*) AS total FROM usuarios WHERE id_huesped = ?",
                (id_huesped,),
            ).fetchone()
        return fila["total"] > 0

    def historial_reservas(self, id_huesped: int) -> list[dict]:
        """Reservas del huésped con la habitación, de la más reciente a la más antigua."""
        with obtener_conexion() as con:
            filas = con.execute(
                "SELECT r.id_reserva, r.fecha_checkin, r.fecha_checkout, r.estado, "
                "ha.numero_habitacion, ha.tipo AS tipo_habitacion "
                "FROM reservas AS r LEFT JOIN habitaciones AS ha "
                "ON ha.id_habitacion = r.id_habitacion "
                "WHERE r.id_huesped = ? ORDER BY r.fecha_checkin DESC, r.id_reserva DESC",
                (id_huesped,),
            ).fetchall()
        return [dict(fila) for fila in filas]
