"""Clase de dominio Huesped.

Corresponde a la tabla `huespedes` y a la clase Huesped del
Módulo de Huéspedes en el diagrama UML. El administrador la gestiona con
el CRUD completo de routers/huespedes.py.
"""


class Huesped:
    """Entidad del negocio: persona que se hospeda en el hotel."""

    def __init__(self, id_huesped: int = None, nombre_completo: str = "",
                 documento_identidad: str = "", nacionalidad: str = "",
                 email: str | None = None, telefono: str = "", direccion: str = ""):
        self.id_huesped = id_huesped
        self.nombre_completo = nombre_completo
        self.documento_identidad = documento_identidad
        self.nacionalidad = nacionalidad
        self.email = email
        self.telefono = telefono
        self.direccion = direccion

    def to_dict(self) -> dict:
        return {
            "id_huesped": self.id_huesped,
            "nombre_completo": self.nombre_completo,
            "documento_identidad": self.documento_identidad,
            "nacionalidad": self.nacionalidad,
            "email": self.email,
            "telefono": self.telefono,
            "direccion": self.direccion,
        }
