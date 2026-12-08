"""Repositorio de cuentas y perfiles de huéspedes."""
from database import obtener_conexion


class UsuarioRepository:
    """Acceso a cuentas; las contraseñas se reciben siempre como hash."""

    def obtener_por_id(self, id_usuario: int) -> dict | None:
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT * FROM usuarios WHERE id_usuario = ?", (id_usuario,)
            ).fetchone()
        return dict(fila) if fila else None

    def obtener_por_email(self, email: str) -> dict | None:
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT * FROM usuarios WHERE lower(email) = lower(?)", (email,)
            ).fetchone()
        return dict(fila) if fila else None

    def registrar_cliente(self, datos: dict, password_hash: str) -> dict:
        """Registra perfil y cuenta turista en una única transacción."""
        with obtener_conexion() as con:
            cursor = con.execute(
                "INSERT INTO huespedes "
                "(nombre_completo, documento_identidad, nacionalidad, email, "
                "telefono, direccion) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    datos["nombre_completo"], datos["documento_identidad"],
                    datos["nacionalidad"], datos["email"], datos["telefono"],
                    datos["direccion"],
                ),
            )
            id_huesped = cursor.lastrowid
            cursor = con.execute(
                "INSERT INTO usuarios "
                "(nombre, email, password_hash, rol, estado, id_huesped, "
                "debe_cambiar_password) VALUES (?, ?, ?, 'turista', 'ACTIVO', ?, 0)",
                (datos["nombre_completo"], datos["email"], password_hash, id_huesped),
            )
            id_usuario = cursor.lastrowid
        return self.obtener_por_id(id_usuario)

    def crear_empleado(
        self, nombre: str, email: str, password_hash: str, rol: str
    ) -> dict:
        """Crea una cuenta interna que debe cambiar la clave temporal."""
        with obtener_conexion() as con:
            cursor = con.execute(
                "INSERT INTO usuarios "
                "(nombre, email, password_hash, rol, estado, debe_cambiar_password) "
                "VALUES (?, ?, ?, ?, 'ACTIVO', 1)",
                (nombre, email, password_hash, rol),
            )
            id_usuario = cursor.lastrowid
        return self.obtener_por_id(id_usuario)

    def listar_publico(self) -> list[dict]:
        """Lista cuentas sin incluir hashes de contraseña."""
        with obtener_conexion() as con:
            filas = con.execute(
                "SELECT id_usuario, nombre, email, rol, estado, id_huesped, "
                "debe_cambiar_password FROM usuarios ORDER BY id_usuario"
            ).fetchall()
        return [dict(fila) for fila in filas]

    def total_usuarios(self) -> int:
        with obtener_conexion() as con:
            fila = con.execute("SELECT COUNT(*) AS total FROM usuarios").fetchone()
        return fila["total"]

    def crear_administrador_inicial(
        self, nombre: str, email: str, password_hash: str
    ) -> dict | None:
        """Crea el primer administrador solo cuando la tabla está vacía."""
        with obtener_conexion() as con:
            total = con.execute(
                "SELECT COUNT(*) AS total FROM usuarios"
            ).fetchone()["total"]
            if total:
                return None
            cursor = con.execute(
                "INSERT INTO usuarios "
                "(nombre, email, password_hash, rol, estado, debe_cambiar_password) "
                "VALUES (?, ?, ?, 'administrador', 'ACTIVO', 1)",
                (nombre, email, password_hash),
            )
            id_usuario = cursor.lastrowid
        return self.obtener_por_id(id_usuario)

    def crear_recepcionista_inicial(
        self, nombre: str, email: str, password_hash: str
    ) -> dict | None:
        """Crea la cuenta de recepción inicial una sola vez, sin resetear claves."""
        email = email.strip().lower()
        with obtener_conexion() as con:
            existente = con.execute(
                "SELECT id_usuario, rol FROM usuarios WHERE lower(email) = ?",
                (email,),
            ).fetchone()
            if existente:
                if existente["rol"] != "recepcionista":
                    raise ValueError("El correo inicial de recepción ya pertenece a otro rol.")
                return None
            cursor = con.execute(
                "INSERT INTO usuarios "
                "(nombre, email, password_hash, rol, estado, debe_cambiar_password) "
                "VALUES (?, ?, ?, 'recepcionista', 'ACTIVO', 1)",
                (nombre, email, password_hash),
            )
            id_usuario = cursor.lastrowid
        return self.obtener_por_id(id_usuario)

    def actualizar_password(self, id_usuario: int, password_hash: str) -> bool:
        with obtener_conexion() as con:
            cursor = con.execute(
                "UPDATE usuarios SET password_hash = ?, debe_cambiar_password = 0 "
                "WHERE id_usuario = ? AND debe_cambiar_password = 1",
                (password_hash, id_usuario),
            )
        return cursor.rowcount > 0

    def restablecer_hashes_marcador_admin(self, password_hash: str) -> int:
        """Reemplaza hashes ficticios heredados, nunca hashes de usuarios válidos."""
        with obtener_conexion() as con:
            hay_marcadores = con.execute(
                "SELECT 1 FROM usuarios "
                "WHERE rol = 'administrador' "
                "AND password_hash LIKE 'hash_simulado_%' LIMIT 1"
            ).fetchone()
            if hay_marcadores is None:
                return 0
            cursor = con.execute(
                "UPDATE usuarios SET password_hash = ?, debe_cambiar_password = 1 "
                "WHERE rol = 'administrador' AND password_hash LIKE 'hash_simulado_%'",
                (password_hash,),
            )
        return cursor.rowcount

    def actualizar_rol_estado(
        self, id_usuario: int, rol: str, estado: str
    ) -> bool:
        with obtener_conexion() as con:
            cursor = con.execute(
                "UPDATE usuarios SET rol = ?, estado = ? WHERE id_usuario = ?",
                (rol, estado, id_usuario),
            )
        return cursor.rowcount > 0

    def eliminar(self, id_usuario: int) -> bool:
        with obtener_conexion() as con:
            cursor = con.execute(
                "DELETE FROM usuarios WHERE id_usuario = ?", (id_usuario,)
            )
        return cursor.rowcount > 0

    def administradores_activos(self) -> int:
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT COUNT(*) AS total FROM usuarios "
                "WHERE rol = 'administrador' AND estado = 'ACTIVO'"
            ).fetchone()
        return fila["total"]

    def configurar_administrador(self, email: str, password_hash: str) -> None:
        """Actualiza una clave heredada solo para la cuenta admin configurada."""
        with obtener_conexion() as con:
            usuario = con.execute(
                "SELECT id_usuario, rol, password_hash FROM usuarios "
                "WHERE lower(email) = lower(?)", (email,),
            ).fetchone()
            if usuario is None:
                con.execute(
                    "INSERT INTO usuarios "
                    "(nombre, email, password_hash, rol, estado, debe_cambiar_password) "
                    "VALUES ('Administrador', ?, ?, 'administrador', 'ACTIVO', 1)",
                    (email, password_hash),
                )
            elif usuario["rol"] != "administrador":
                raise ValueError("El correo configurado ya pertenece a otro rol.")
            elif not usuario["password_hash"].startswith("pbkdf2_sha256$"):
                con.execute(
                    "UPDATE usuarios SET password_hash = ?, estado = 'ACTIVO', "
                    "debe_cambiar_password = 1 WHERE id_usuario = ?",
                    (password_hash, usuario["id_usuario"]),
                )
