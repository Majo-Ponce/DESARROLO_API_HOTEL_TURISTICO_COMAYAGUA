"""Repositorio de la tabla habitaciones (patrón Repository).

Hereda el CRUD genérico de RepositorioBase y agrega las consultas
propias del negocio: número único y relación con reservas.
"""
from database import obtener_conexion
from modelos.habitacion import Habitacion
from repositorios.repositorio_base import RepositorioBase


class HabitacionRepository(RepositorioBase):
    """Comunicación con la base de datos para la tabla habitaciones."""

    def __init__(self):
        super().__init__(nombre_tabla="habitaciones", columna_id="id_habitacion")

    def crear(self, habitacion: Habitacion) -> int:
        """Inserta una habitación y devuelve su id_habitacion nuevo."""
        return self._insertar({
            "numero_habitacion": habitacion.numero_habitacion,
            "tipo": habitacion.tipo,
            "precio_noche": habitacion.precio_noche,
            "capacidad": habitacion.capacidad,
            "estado": habitacion.estado,
        })

    def actualizar(self, id_habitacion: int, habitacion: Habitacion) -> bool:
        """Actualiza todos los campos de una habitación existente."""
        return self._actualizar(id_habitacion, {
            "numero_habitacion": habitacion.numero_habitacion,
            "tipo": habitacion.tipo,
            "precio_noche": habitacion.precio_noche,
            "capacidad": habitacion.capacidad,
            "estado": habitacion.estado,
        })

    # ---- Consultas propias del negocio ----

    def existe_numero(self, numero_habitacion: str, excluir_id: int = None) -> bool:
        """True si el número de habitación ya está registrado.

        `excluir_id` se usa al ACTUALIZAR, para no comparar la habitación
        consigo misma.
        """
        sql = "SELECT COUNT(*) AS total FROM habitaciones WHERE numero_habitacion = ?"
        parametros: list = [numero_habitacion]
        if excluir_id is not None:
            sql += " AND id_habitacion != ?"
            parametros.append(excluir_id)
        with obtener_conexion() as con:
            fila = con.execute(sql, parametros).fetchone()
        return fila["total"] > 0

    def resumen_por_tipo(self) -> list[dict]:
        """Agrupa las habitaciones por tipo: cantidad, disponibles y tarifas."""
        with obtener_conexion() as con:
            filas = con.execute(
                "SELECT tipo, COUNT(*) AS total, "
                "SUM(CASE WHEN estado = 'DISPONIBLE' THEN 1 ELSE 0 END) AS disponibles, "
                "SUM(CASE WHEN estado = 'OCUPADA' THEN 1 ELSE 0 END) AS ocupadas, "
                "SUM(CASE WHEN estado = 'MANTENIMIENTO' THEN 1 ELSE 0 END) AS mantenimiento, "
                "MIN(precio_noche) AS precio_minimo, MAX(precio_noche) AS precio_maximo, "
                "MAX(capacidad) AS capacidad_maxima "
                "FROM habitaciones GROUP BY tipo ORDER BY MIN(precio_noche)"
            ).fetchall()
        return [dict(fila) for fila in filas]

    def mayor_ocupacion_activa(self, id_habitacion: int) -> int:
        """Mayor número de personas en una reserva activa de la habitación."""
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT COALESCE(MAX(cantidad_adultos + cantidad_ninos), 0) AS maximo "
                "FROM reservas WHERE id_habitacion = ? "
                "AND estado IN ('PENDIENTE', 'CONFIRMADA')",
                (id_habitacion,),
            ).fetchone()
        return fila["maximo"]

    def tiene_reservas(self, id_habitacion: int) -> bool:
        """True si la habitación tiene reservas asociadas (no se puede borrar)."""
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT COUNT(*) AS total FROM reservas WHERE id_habitacion = ?",
                (id_habitacion,),
            ).fetchone()
        return fila["total"] > 0
