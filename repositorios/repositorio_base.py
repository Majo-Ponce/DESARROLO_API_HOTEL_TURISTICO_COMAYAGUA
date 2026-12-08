"""Clase base del patrón Repository.

RepositorioBase concentra las operaciones comunes a TODAS las tablas
(listar, buscar por id, eliminar, insertar y actualizar genéricos).
Cada repositorio concreto hereda de esta clase y solo agrega las
consultas especiales de su tabla. Así no se repite código (herencia).

Nota: el bloque `with obtener_conexion() as con:` hace COMMIT
automático al terminar sin errores, y ROLLBACK si algo falla.
"""
from database import obtener_conexion


class RepositorioBase:
    """CRUD genérico del que heredan todos los repositorios."""

    def __init__(self, nombre_tabla: str, columna_id: str):
        self.nombre_tabla = nombre_tabla
        self.columna_id = columna_id

    def listar(self) -> list[dict]:
        """Devuelve todos los registros de la tabla como diccionarios."""
        with obtener_conexion() as con:
            filas = con.execute(
                f"SELECT * FROM {self.nombre_tabla} ORDER BY {self.columna_id}"
            ).fetchall()
        return [dict(fila) for fila in filas]

    def obtener_por_id(self, id_registro: int) -> dict | None:
        """Devuelve un registro por su llave primaria, o None si no existe."""
        with obtener_conexion() as con:
            fila = con.execute(
                f"SELECT * FROM {self.nombre_tabla} WHERE {self.columna_id} = ?",
                (id_registro,),
            ).fetchone()
        return dict(fila) if fila else None

    def eliminar(self, id_registro: int) -> bool:
        """Elimina por llave primaria. True si borró algo, False si no existía."""
        with obtener_conexion() as con:
            cursor = con.execute(
                f"DELETE FROM {self.nombre_tabla} WHERE {self.columna_id} = ?",
                (id_registro,),
            )
        return cursor.rowcount > 0

    # ---- Métodos internos reutilizables por las clases hijas ----

    def _insertar(self, columnas: dict) -> int:
        """INSERT genérico a partir de {columna: valor}. Devuelve el id nuevo."""
        campos = ", ".join(columnas.keys())
        marcadores = ", ".join("?" for _ in columnas)
        with obtener_conexion() as con:
            cursor = con.execute(
                f"INSERT INTO {self.nombre_tabla} ({campos}) VALUES ({marcadores})",
                tuple(columnas.values()),
            )
            return cursor.lastrowid

    def _actualizar(self, id_registro: int, columnas: dict) -> bool:
        """UPDATE genérico por llave primaria. True si actualizó alguna fila."""
        asignaciones = ", ".join(f"{campo} = ?" for campo in columnas)
        with obtener_conexion() as con:
            cursor = con.execute(
                f"UPDATE {self.nombre_tabla} SET {asignaciones} "
                f"WHERE {self.columna_id} = ?",
                (*columnas.values(), id_registro),
            )
        return cursor.rowcount > 0
