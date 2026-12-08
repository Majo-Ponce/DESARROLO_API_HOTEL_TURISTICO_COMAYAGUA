"""Clase de dominio Servicio.

Corresponde a la tabla `servicios`: catálogo de servicios turísticos que el
hotel ofrece además del hospedaje (transporte, recreación, etc.).
La tabla ya existía en la base de datos con las columnas id_servicio,
nombre_servicio, descripcion y precio; categoria y estado se agregaron
con ALTER TABLE (ver database.py::inicializar_esquema_turismo).
"""


class Servicio:
    """Entidad del negocio: un servicio turístico vendible por el hotel."""

    ESTADOS_VALIDOS = ("ACTIVO", "INACTIVO")

    def __init__(self, id_servicio: int = None, nombre_servicio: str = "",
                 categoria: str = "RECREACION", descripcion: str = "",
                 precio: float = 0.0, estado: str = "ACTIVO"):
        self.id_servicio = id_servicio
        self.nombre_servicio = nombre_servicio
        self.categoria = categoria.strip()
        self.descripcion = descripcion
        self.precio = precio
        self.estado = estado

    def to_dict(self) -> dict:
        return {
            "id_servicio": self.id_servicio,
            "nombre_servicio": self.nombre_servicio,
            "categoria": self.categoria,
            "descripcion": self.descripcion,
            "precio": self.precio,
            "estado": self.estado,
        }
