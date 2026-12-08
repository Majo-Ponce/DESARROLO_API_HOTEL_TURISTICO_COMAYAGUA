"""Persistencia de los datos generales del hotel (fila única)."""
from database import obtener_conexion


class ConfiguracionRepository:
    def obtener(self) -> dict:
        with obtener_conexion() as con:
            fila = con.execute(
                "SELECT hotel_nombre, ubicacion, telefono, email, hora_checkin, "
                "hora_checkout, impuesto_porcentaje FROM configuracion_hotel "
                "WHERE id_configuracion = 1"
            ).fetchone()
        return dict(fila)

    def actualizar(self, datos: dict) -> dict:
        with obtener_conexion() as con:
            con.execute(
                """UPDATE configuracion_hotel SET hotel_nombre = ?, ubicacion = ?,
                   telefono = ?, email = ?, hora_checkin = ?, hora_checkout = ?,
                   impuesto_porcentaje = ? WHERE id_configuracion = 1""",
                (datos["hotel_nombre"], datos["ubicacion"], datos["telefono"],
                 datos["email"], datos["hora_checkin"], datos["hora_checkout"],
                 datos["impuesto_porcentaje"]),
            )
        return self.obtener()
