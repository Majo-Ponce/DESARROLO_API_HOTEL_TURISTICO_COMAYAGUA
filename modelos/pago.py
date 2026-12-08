"""Clase de dominio Pago.

Corresponde a la tabla `pagos`: abonos que un huésped realiza sobre el
costo total (hospedaje + servicios) de una reserva. La tabla ya existía
con las columnas id_pago, id_reserva, monto_total, fecha_transaccion,
metodo_pago y estado; solo se agregó `referencia` con ALTER TABLE.
"""
from datetime import date


class Pago:
    """Entidad del negocio: un pago aplicado a una reserva."""

    def __init__(self, id_pago: int = None, id_reserva: int = None,
                 monto_total: float = 0.0, metodo_pago: str = "EFECTIVO",
                 fecha_transaccion: str = None, estado: str = "PAGADO",
                 referencia: str = "", marca_tarjeta: str = None,
                 tipo_tarjeta: str = None):
        self.id_pago = id_pago
        self.id_reserva = id_reserva
        self.monto_total = monto_total
        self.metodo_pago = metodo_pago
        self.fecha_transaccion = fecha_transaccion or date.today().isoformat()
        self.estado = estado
        self.referencia = referencia
        self.marca_tarjeta = marca_tarjeta
        self.tipo_tarjeta = tipo_tarjeta

    def to_dict(self) -> dict:
        return {
            "id_pago": self.id_pago,
            "id_reserva": self.id_reserva,
            "monto_total": self.monto_total,
            "metodo_pago": self.metodo_pago,
            "fecha_transaccion": self.fecha_transaccion,
            "estado": self.estado,
            "referencia": self.referencia,
            "marca_tarjeta": self.marca_tarjeta,
            "tipo_tarjeta": self.tipo_tarjeta,
        }
