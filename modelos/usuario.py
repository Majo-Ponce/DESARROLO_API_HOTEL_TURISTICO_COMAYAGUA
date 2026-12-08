"""Entidad Usuario con rol explícito y cambio inicial de contraseña."""


class Usuario:
    """Cuenta del sistema; usuarios nuevos requieren clave elegida por sí mismos."""

    ROLES_VALIDOS = ("administrador", "recepcionista", "turista")

    def __init__(
        self,
        id_usuario: int | None = None,
        nombre: str = "",
        email: str = "",
        rol: str = "turista",
        debe_cambiar_password: bool = True,
        estado: str = "ACTIVO",
    ):
        if rol not in self.ROLES_VALIDOS:
            raise ValueError(f"Rol inválido: {rol}")
        self.id_usuario = id_usuario
        self.nombre = nombre
        self.email = email
        self.rol = rol
        self.debe_cambiar_password = bool(debe_cambiar_password)
        self.estado = estado