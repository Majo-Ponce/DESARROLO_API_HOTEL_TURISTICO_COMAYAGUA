"""Persistencia del directorio central de empleados."""

from database import obtener_conexion


class PersonalRepository:
    def _seleccion(self) -> str:
        return """SELECT e.*, u.email AS email_sistema, u.rol AS rol_sistema
                  FROM empleados e LEFT JOIN usuarios u ON u.id_usuario = e.id_usuario"""

    def listar(self) -> list[dict]:
        with obtener_conexion() as con:
            filas = con.execute(self._seleccion() + " ORDER BY e.area, e.nombre").fetchall()
        return [dict(fila) for fila in filas]

    def obtener(self, id_empleado: int) -> dict | None:
        with obtener_conexion() as con:
            fila = con.execute(self._seleccion() + " WHERE e.id_empleado = ?", (id_empleado,)).fetchone()
        return dict(fila) if fila else None

    def crear(self, datos: dict, password_hash: str | None = None) -> int:
        """Crea empleado y cuenta opcional en una sola transacción."""
        with obtener_conexion() as con:
            id_usuario = None
            if datos["area"] == "RECEPCION":
                cursor = con.execute(
                    """INSERT INTO usuarios
                       (nombre, email, password_hash, rol, estado, debe_cambiar_password)
                       VALUES (?, ?, ?, 'recepcionista', 'ACTIVO', 1)""",
                    (datos["nombre"], datos["email_sistema"], password_hash),
                )
                id_usuario = cursor.lastrowid
            cursor = con.execute(
                """INSERT INTO empleados
                   (nombre, area, telefono, email_contacto, documento_identidad,
                    turno, estado, id_usuario)
                   VALUES (?, ?, ?, ?, ?, ?, 'ACTIVO', ?)""",
                (datos["nombre"], datos["area"], datos["telefono"],
                 datos["email_contacto"], datos["documento_identidad"],
                 datos["turno"], id_usuario),
            )
            return cursor.lastrowid

    def actualizar(self, id_empleado: int, datos: dict,
                   password_hash: str | None = None) -> None:
        """Actualiza ficha/cuenta y sincroniza baja o reactivación."""
        with obtener_conexion() as con:
            empleado = con.execute(
                "SELECT id_usuario FROM empleados WHERE id_empleado = ?", (id_empleado,)
            ).fetchone()
            if empleado is None:
                return
            id_usuario = empleado["id_usuario"]
            estado_acceso = datos["estado"] if datos["area"] == "RECEPCION" else "INACTIVO"
            if datos["area"] == "RECEPCION" and id_usuario is None:
                cursor = con.execute(
                    """INSERT INTO usuarios
                       (nombre, email, password_hash, rol, estado, debe_cambiar_password)
                       VALUES (?, ?, ?, 'recepcionista', ?, 1)""",
                    (datos["nombre"], datos["email_sistema"], password_hash, estado_acceso),
                )
                id_usuario = cursor.lastrowid
            elif id_usuario is not None:
                con.execute(
                    """UPDATE usuarios SET nombre = ?, email = ?, estado = ?
                       WHERE id_usuario = ? AND rol = 'recepcionista'""",
                    (datos["nombre"], datos["email_sistema"] or
                     con.execute("SELECT email FROM usuarios WHERE id_usuario = ?", (id_usuario,)).fetchone()["email"],
                     estado_acceso, id_usuario),
                )
                if password_hash:
                    con.execute(
                        "UPDATE usuarios SET password_hash = ?, debe_cambiar_password = 1 "
                        "WHERE id_usuario = ? AND rol = 'recepcionista'",
                        (password_hash, id_usuario),
                    )
            con.execute(
                """UPDATE empleados SET nombre = ?, area = ?, telefono = ?,
                   email_contacto = ?, documento_identidad = ?, turno = ?,
                   estado = ?, id_usuario = ? WHERE id_empleado = ?""",
                (datos["nombre"], datos["area"], datos["telefono"],
                 datos["email_contacto"], datos["documento_identidad"],
                 datos["turno"], datos["estado"], id_usuario, id_empleado),
            )
