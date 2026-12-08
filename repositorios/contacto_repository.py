"""Acceso SQLite a las consultas recibidas desde el sitio público."""
from database import obtener_conexion


class ContactoRepository:
    def crear(self, datos: dict) -> dict:
        with obtener_conexion() as conexion:
            cursor = conexion.execute(
                "INSERT INTO consultas_contacto "
                "(nombre_completo, email, telefono, motivo, mensaje) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    datos["nombre_completo"],
                    datos["email"],
                    datos["telefono"],
                    datos["motivo"],
                    datos["mensaje"],
                ),
            )
            fila = conexion.execute(
                "SELECT * FROM consultas_contacto WHERE id_consulta = ?",
                (cursor.lastrowid,),
            ).fetchone()
        return dict(fila)

    def listar(self, estado: str | None = None) -> list[dict]:
        consulta = "SELECT * FROM consultas_contacto"
        parametros = ()
        if estado:
            consulta += " WHERE estado = ?"
            parametros = (estado,)
        consulta += " ORDER BY fecha_creacion DESC, id_consulta DESC"
        with obtener_conexion() as conexion:
            filas = conexion.execute(consulta, parametros).fetchall()
        return [dict(fila) for fila in filas]

    def marcar_atendida(self, id_consulta: int) -> dict | None:
        with obtener_conexion() as conexion:
            cursor = conexion.execute(
                "UPDATE consultas_contacto "
                "SET estado = 'ATENDIDA', fecha_atendida = datetime('now') "
                "WHERE id_consulta = ? AND estado = 'PENDIENTE'",
                (id_consulta,),
            )
            if cursor.rowcount == 0:
                fila = conexion.execute(
                    "SELECT * FROM consultas_contacto WHERE id_consulta = ?",
                    (id_consulta,),
                ).fetchone()
                if fila is None:
                    return None
            else:
                fila = conexion.execute(
                    "SELECT * FROM consultas_contacto WHERE id_consulta = ?",
                    (id_consulta,),
                ).fetchone()
        return dict(fila)
