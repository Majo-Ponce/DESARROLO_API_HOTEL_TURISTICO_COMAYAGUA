"""Clase de dominio Habitacion.

Corresponde a la tabla `habitaciones` y a la clase Habitacion
del Módulo de Habitaciones en el diagrama UML de la entrega de Diseño.
"""


class Habitacion:
    """Entidad del negocio: una habitación física del hotel."""

    # Estados que el negocio permite (coinciden con la columna `estado`)
    ESTADOS_VALIDOS = ("DISPONIBLE", "OCUPADA", "MANTENIMIENTO")

    def __init__(self, id_habitacion: int = None, numero_habitacion: str = "",
                 tipo: str = "", precio_noche: float = 0.0,
                 capacidad: int = 1, estado: str = "DISPONIBLE"):
        self.id_habitacion = id_habitacion
        self.numero_habitacion = numero_habitacion
        self.tipo = tipo
        self.precio_noche = precio_noche
        self.capacidad = capacidad
        self.estado = estado

    # ---- Métodos con lógica de negocio (los del diagrama UML) ----

    def cambiar_estado(self, nuevo_estado: str) -> None:
        """Cambia el estado validando que sea uno permitido por el hotel."""
        if nuevo_estado not in self.ESTADOS_VALIDOS:
            raise ValueError(
                f"Estado '{nuevo_estado}' inválido. "
                f"Use: {', '.join(self.ESTADOS_VALIDOS)}"
            )
        self.estado = nuevo_estado

    def verificar_disponibilidad(self) -> bool:
        """Regla de negocio: solo se puede reservar si está DISPONIBLE."""
        return self.estado == "DISPONIBLE"

    def to_dict(self) -> dict:
        """Convierte el objeto a diccionario (útil para pruebas y depuración)."""
        return {
            "id_habitacion": self.id_habitacion,
            "numero_habitacion": self.numero_habitacion,
            "tipo": self.tipo,
            "precio_noche": self.precio_noche,
            "capacidad": self.capacidad,
            "estado": self.estado,
        }
