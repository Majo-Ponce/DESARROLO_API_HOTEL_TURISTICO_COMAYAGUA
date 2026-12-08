"""Clase de dominio Reserva.

Corresponde a la tabla `reservas` y a la clase Reserva del
Módulo de Reservas (Core) en el diagrama UML.

Las fechas se guardan como texto ISO "AAAA-MM-DD", que es como
SQLite las almacena en las columnas DATE.
"""
from datetime import date


class Reserva:
    """Entidad del negocio: la reserva de una habitación por un huésped."""

    ESTADOS_VALIDOS = ("PENDIENTE", "CONFIRMADA", "COMPLETADA", "CANCELADA")

    def __init__(self, id_reserva: int = None, id_huesped: int = None,
                 id_habitacion: int = None, fecha_reserva: str = None,
                 fecha_checkin: str = "", fecha_checkout: str = "",
                 cantidad_adultos: int = 1, cantidad_ninos: int = 0,
                 estado: str = "PENDIENTE"):
        self.id_reserva = id_reserva
        self.id_huesped = id_huesped
        self.id_habitacion = id_habitacion
        # Si no se indica, la reserva se registra con la fecha de hoy
        self.fecha_reserva = fecha_reserva or date.today().isoformat()
        self.fecha_checkin = fecha_checkin
        self.fecha_checkout = fecha_checkout
        self.cantidad_adultos = cantidad_adultos
        self.cantidad_ninos = cantidad_ninos
        self.estado = estado

    # ---- Métodos con lógica de negocio propia ----

    def calcular_noches(self) -> int:
        """Noches de la estadía = días entre checkin y checkout."""
        entrada = date.fromisoformat(self.fecha_checkin)
        salida = date.fromisoformat(self.fecha_checkout)
        return (salida - entrada).days

    def calcular_costo_estadia(self, precio_noche: float) -> float:
        """Costo de la estadía = noches x precio por noche de la habitación."""
        return round(self.calcular_noches() * precio_noche, 2)

    def cancelar_reserva(self) -> None:
        """Regla de negocio: no se cancela una reserva ya completada."""
        if self.estado == "COMPLETADA":
            raise ValueError("No se puede cancelar una reserva ya completada.")
        self.estado = "CANCELADA"

    def to_dict(self) -> dict:
        return {
            "id_reserva": self.id_reserva,
            "id_huesped": self.id_huesped,
            "id_habitacion": self.id_habitacion,
            "fecha_reserva": self.fecha_reserva,
            "fecha_checkin": self.fecha_checkin,
            "fecha_checkout": self.fecha_checkout,
            "cantidad_adultos": self.cantidad_adultos,
            "cantidad_ninos": self.cantidad_ninos,
            "estado": self.estado,
        }
