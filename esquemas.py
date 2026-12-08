"""ESQUEMA PYDANTIC: validación de los datos que entran y salen de la API.

- Los esquemas *Crear validan lo que el cliente envía (JSON del body).
- Los esquemas *Respuesta definen lo que la API devuelve.
- Pydantic rechaza automáticamente datos inválidos (tipos, rangos, fechas)
  y main.py convierte esos errores en respuestas HTTP 400 con mensajes claros.
"""
from datetime import date, time
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationInfo, field_validator, model_validator


# --------------------- CONSULTAS DE CONTACTO ---------------------

class ConsultaContactoCrear(BaseModel):
    """Consulta enviada desde el formulario público de contacto."""
    model_config = ConfigDict(str_strip_whitespace=True)

    nombre_completo: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=100)
    telefono: str = Field(min_length=7, max_length=20)
    motivo: Literal[
        "Habitaciones y tarifas",
        "Transporte",
        "Servicios adicionales",
        "Consulta general",
    ]
    mensaje: str = Field(min_length=5, max_length=2000)

    @field_validator("email")
    @classmethod
    def email_valido(cls, valor: str) -> str:
        valor = valor.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", valor):
            raise ValueError("Ingresa un correo electrónico válido.")
        return valor

    @field_validator("telefono")
    @classmethod
    def telefono_valido(cls, valor: str) -> str:
        if not re.fullmatch(r"[0-9+\-\s()]+", valor) or sum(
            caracter.isdigit() for caracter in valor
        ) < 7:
            raise ValueError("El teléfono debe contener al menos 7 dígitos.")
        return valor


class ConsultaContactoAtendida(BaseModel):
    estado: Literal["ATENDIDA"]


class ConsultaContactoRespuesta(BaseModel):
    id_consulta: int
    nombre_completo: str
    email: str
    telefono: str
    motivo: str
    mensaje: str
    estado: Literal["PENDIENTE", "ATENDIDA"]
    fecha_creacion: str
    fecha_atendida: str | None = None


# ------------------------- HABITACIONES -------------------------

class HabitacionCrear(BaseModel):
    """Datos necesarios para crear o actualizar una habitación."""
    model_config = ConfigDict(str_strip_whitespace=True)

    numero_habitacion: str = Field(min_length=1, max_length=10,
                                   examples=["104"])
    tipo: str = Field(min_length=1, max_length=50, examples=["Doble"])
    precio_noche: float = Field(gt=0, examples=[1500.00],
                                description="Debe ser mayor que cero")
    capacidad: int = Field(gt=0, le=10, examples=[4],
                           description="Personas máximas de la habitación")
    estado: Literal["DISPONIBLE", "OCUPADA", "MANTENIMIENTO"] = "DISPONIBLE"


class HabitacionRespuesta(HabitacionCrear):
    """Lo que la API devuelve: los datos más el id generado."""
    id_habitacion: int


# --------------------------- RESERVAS ---------------------------

class ReservaCrear(BaseModel):
    """Datos necesarios para crear o actualizar una reserva."""
    id_huesped: int = Field(gt=0, examples=[1])
    id_habitacion: int = Field(gt=0, examples=[1])
    fecha_checkin: date = Field(examples=["2026-11-10"])
    fecha_checkout: date = Field(examples=["2026-11-13"])
    cantidad_adultos: int = Field(ge=1, examples=[2],
                                  description="Al menos un adulto")
    cantidad_ninos: int = Field(ge=0, examples=[1])
    estado: Literal["PENDIENTE", "CONFIRMADA", "COMPLETADA", "CANCELADA"] = "PENDIENTE"

    @field_validator("fecha_checkout")
    @classmethod
    def checkout_debe_ser_posterior(cls, valor: date, info: ValidationInfo) -> date:
        """Regla de la ficha: la salida es posterior a la entrada."""
        checkin = info.data.get("fecha_checkin")
        if checkin and valor <= checkin:
            raise ValueError(
                "La fecha de checkout debe ser posterior a la fecha de checkin"
            )
        return valor


class ReservaRespuesta(BaseModel):
    """Lo que la API devuelve al consultar reservas."""
    id_reserva: int
    id_huesped: int
    id_habitacion: int
    fecha_reserva: date
    fecha_checkin: date
    fecha_checkout: date
    cantidad_adultos: int
    cantidad_ninos: int
    estado: str


class ReservaEstadoActualizar(BaseModel):
    """Cambio rápido de estado (confirmar, cancelar, completar)."""
    estado: Literal["PENDIENTE", "CONFIRMADA", "COMPLETADA", "CANCELADA"]


class ReservaHabitacionActualizar(BaseModel):
    """AsignaciÃ³n operativa de habitaciÃ³n sin editar otros datos."""
    id_habitacion: int = Field(gt=0)


class ReservaOperativaActualizar(BaseModel):
    """Campos que Recepción puede ajustar durante la operación."""
    id_habitacion: int = Field(gt=0)
    fecha_checkin: date
    fecha_checkout: date
    estado: Literal["PENDIENTE", "CONFIRMADA", "COMPLETADA"]

    @model_validator(mode="after")
    def checkout_debe_ser_posterior(self):
        if self.fecha_checkout <= self.fecha_checkin:
            raise ValueError("La fecha de checkout debe ser posterior al checkin.")
        return self


class ReservaDetalleRespuesta(ReservaRespuesta):
    """Reserva con los datos del huésped y la habitación ya unidos."""
    nombre_huesped: str | None = None
    numero_habitacion: str | None = None
    tipo_habitacion: str | None = None
    noches: int
    total_estadia: float


# ---------------------------- HUÉSPEDES ----------------------------

class HuespedCrear(BaseModel):
    """Datos necesarios para crear o actualizar un huésped."""
    model_config = ConfigDict(str_strip_whitespace=True)

    nombre_completo: str = Field(min_length=2, max_length=150, examples=["María José Pineda"])
    documento_identidad: str = Field(min_length=3, max_length=50, examples=["0801-1990-00011"])
    nacionalidad: str = Field(default="Hondureña", min_length=2, max_length=50)
    email: str | None = Field(default=None, max_length=100)
    telefono: str = Field(min_length=7, max_length=20, examples=["+504 9988-0011"])
    direccion: str = Field(default="", max_length=500)

    @field_validator("email")
    @classmethod
    def email_valido(cls, valor: str | None) -> str | None:
        """El correo es opcional; si se escribe debe tener formato válido."""
        if valor is None or not valor.strip():
            return None
        valor = valor.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", valor):
            raise ValueError("Ingresa un correo electrónico válido.")
        return valor

    @field_validator("telefono")
    @classmethod
    def telefono_valido(cls, valor: str) -> str:
        """Solo dígitos, espacios, +, - y paréntesis, con al menos 7 dígitos."""
        if not re.fullmatch(r"[0-9+\-\s()]+", valor) or sum(c.isdigit() for c in valor) < 7:
            raise ValueError("El teléfono debe tener al menos 7 dígitos (se permiten + - y paréntesis).")
        return valor


class HuespedRespuesta(BaseModel):
    """Huésped tal como se guarda en la base de datos."""
    id_huesped: int
    nombre_completo: str
    documento_identidad: str
    nacionalidad: str | None = None
    email: str | None = None
    telefono: str | None = None
    direccion: str | None = None


class HuespedDetalleRespuesta(HuespedRespuesta):
    """Huésped con sus totales de reservas y si tiene cuenta de acceso."""
    total_reservas: int
    reservas_activas: int
    tiene_cuenta: bool


class RegistroHuesped(BaseModel):
    """Datos para crear una cuenta de huésped y su perfil."""
    nombre_completo: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=100)
    password: str = Field(min_length=10, max_length=128)
    documento_identidad: str = Field(min_length=3, max_length=50)
    nacionalidad: str = Field(default="Hondureña", max_length=50)
    telefono: str = Field(min_length=7, max_length=20)
    direccion: str = Field(default="", max_length=500)

    @field_validator("email")
    @classmethod
    def email_valido(cls, valor: str) -> str:
        valor = valor.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", valor):
            raise ValueError("Ingresa un correo electrónico válido.")
        return valor


class CredencialesUsuario(BaseModel):
    """Credenciales para iniciar sesión."""
    email: str = Field(min_length=5, max_length=100)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalizar_email(cls, valor: str) -> str:
        return valor.strip().lower()


class ReservaClienteCrear(BaseModel):
    """Datos de reserva; la identidad del huésped se toma del JWT."""
    id_habitacion: int = Field(gt=0)
    fecha_checkin: date
    fecha_checkout: date
    cantidad_adultos: int = Field(ge=1)
    cantidad_ninos: int = Field(ge=0, default=0)

    @field_validator("fecha_checkout")
    @classmethod
    def checkout_posterior(cls, valor: date, info: ValidationInfo) -> date:
        checkin = info.data.get("fecha_checkin")
        if checkin and valor <= checkin:
            raise ValueError("La fecha de salida debe ser posterior a la entrada.")
        return valor


class DetalleTransporteReserva(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    origen: str = Field(min_length=3, max_length=120)
    destino: str = Field(
        default="Hotel Real de Nueva Valladolid, Comayagua",
        max_length=150,
    )
    fecha_servicio: date
    hora_servicio: time
    tipo_traslado: Literal["IDA", "IDA_Y_REGRESO"]
    notas: str = Field(default="", max_length=300)

    @field_validator("fecha_servicio")
    @classmethod
    def fecha_transporte_no_pasada(cls, valor: date) -> date:
        if valor < date.today():
            raise ValueError("La fecha del transporte no puede ser anterior a hoy.")
        return valor


class ServicioReservaCheckout(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_servicio: int = Field(gt=0)
    cantidad: int = Field(gt=0, le=50, default=1)
    transporte: DetalleTransporteReserva | None = None


class PagoTarjetaCheckout(BaseModel):
    """Datos de tarjeta validados solo en memoria; nunca se persisten."""
    model_config = ConfigDict(extra="forbid")

    numero_tarjeta: SecretStr
    fecha_vencimiento: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    cvv: SecretStr
    marca_tarjeta: Literal["VISA", "MASTERCARD"]
    tipo_tarjeta: Literal["CREDITO", "DEBITO"]

    @field_validator("numero_tarjeta")
    @classmethod
    def numero_tarjeta_valido(cls, valor: SecretStr) -> SecretStr:
        numero = valor.get_secret_value()
        if not numero.isascii() or not numero.isdigit() or not 13 <= len(numero) <= 19:
            raise ValueError("El número de tarjeta no es válido.")
        suma = 0
        paridad = len(numero) % 2
        for indice, digito in enumerate(numero):
            numero_digito = int(digito)
            if indice % 2 == paridad:
                numero_digito *= 2
                if numero_digito > 9:
                    numero_digito -= 9
            suma += numero_digito
        if suma % 10:
            raise ValueError("El número de tarjeta no supera la validación.")
        return valor

    @field_validator("cvv")
    @classmethod
    def cvv_valido(cls, valor: SecretStr) -> SecretStr:
        cvv = valor.get_secret_value()
        if not cvv.isascii() or not cvv.isdigit() or len(cvv) != 3:
            raise ValueError("El código de seguridad debe tener 3 dígitos.")
        return valor

    @field_validator("fecha_vencimiento")
    @classmethod
    def tarjeta_no_vencida(cls, valor: str) -> str:
        anio, mes = map(int, valor.split("-"))
        hoy = date.today()
        if (anio, mes) < (hoy.year, hoy.month):
            raise ValueError("La tarjeta está vencida.")
        return valor

    @model_validator(mode="after")
    def marca_coincide_con_numero(self):
        numero = self.numero_tarjeta.get_secret_value()
        mastercard = (
            51 <= int(numero[:2]) <= 55
            or 2221 <= int(numero[:4]) <= 2720
        )
        if self.marca_tarjeta == "VISA" and not numero.startswith("4"):
            raise ValueError("El número no corresponde a una tarjeta Visa.")
        if self.marca_tarjeta == "MASTERCARD" and not mastercard:
            raise ValueError("El número no corresponde a una tarjeta Mastercard.")
        return self


class ReservaCheckoutCrear(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    tipo_habitacion: str = Field(min_length=1, max_length=30)
    fecha_checkin: date
    fecha_checkout: date
    cantidad_adultos: int = Field(ge=1)
    cantidad_ninos: int = Field(ge=0, default=0)
    servicios: list[ServicioReservaCheckout] = Field(default_factory=list, max_length=30)
    pago: PagoTarjetaCheckout

    @field_validator("fecha_checkin")
    @classmethod
    def entrada_no_pasada(cls, valor: date) -> date:
        if valor < date.today():
            raise ValueError("La fecha de entrada no puede ser anterior a hoy.")
        return valor

    @field_validator("tipo_habitacion")
    @classmethod
    def tipo_habitacion_valido(cls, valor: str) -> str:
        if not valor:
            raise ValueError("Selecciona un tipo de habitación.")
        return valor

    @field_validator("fecha_checkout")
    @classmethod
    def checkout_posterior(cls, valor: date, info: ValidationInfo) -> date:
        checkin = info.data.get("fecha_checkin")
        if checkin and valor <= checkin:
            raise ValueError("La fecha de salida debe ser posterior a la entrada.")
        return valor

    @model_validator(mode="after")
    def servicios_sin_duplicar(self):
        ids = [servicio.id_servicio for servicio in self.servicios]
        if len(ids) != len(set(ids)):
            raise ValueError("No agregues el mismo servicio más de una vez.")
        return self


class ReservaDatosHuespedCrear(BaseModel):
    """Datos de huésped compartidos por las reservas presenciales."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    nombre_completo: str = Field(min_length=2, max_length=150)
    telefono: str = Field(min_length=7, max_length=20)
    email: str | None = Field(default=None, max_length=100)
    id_habitacion: int = Field(gt=0)
    fecha_checkin: date
    fecha_checkout: date
    cantidad_adultos: int = Field(ge=1, default=1)
    cantidad_ninos: int = Field(ge=0, default=0)

    @field_validator("email")
    @classmethod
    def validar_email_opcional(cls, valor: str | None) -> str | None:
        if valor is None or not valor.strip():
            return None
        valor = valor.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", valor):
            raise ValueError("Ingresa un correo electrónico válido.")
        return valor

    @field_validator("telefono")
    @classmethod
    def telefono_valido(cls, valor: str) -> str:
        if not re.fullmatch(r"[0-9+\-\s()]+", valor) or sum(c.isdigit() for c in valor) < 7:
            raise ValueError("El teléfono debe tener al menos 7 dígitos.")
        return valor

    @field_validator("fecha_checkout")
    @classmethod
    def checkout_posterior(cls, valor: date, info: ValidationInfo) -> date:
        checkin = info.data.get("fecha_checkin")
        if checkin and valor <= checkin:
            raise ValueError("La fecha de salida debe ser posterior a la entrada.")
        return valor


class ReservaPresencialCrear(ReservaDatosHuespedCrear):
    """Reserva de mostrador para huésped nuevo, sin crearle cuenta de acceso."""
    documento_identidad: str = Field(min_length=3, max_length=50)
    nacionalidad: str = Field(default="No especificada", max_length=50)

    @field_validator("documento_identidad")
    @classmethod
    def documento_presencial_valido(cls, valor: str) -> str:
        valor = valor.strip()
        if len(valor) < 3:
            raise ValueError("Ingresa un documento de identidad válido.")
        return valor


RolUsuario = Literal["administrador", "recepcionista", "turista"]

DOMINIO_CORPORATIVO = "@hotelrealnuevavalladolid.com"


def generar_correo_corporativo(nombre: str) -> str:
    """Genera el correo institucional del empleado a partir de su nombre.

    Ej.: "María José Pineda" -> "maria.jose.pineda@hotelrealnuevavalladolid.com"
    """
    sin_acentos = unicodedata.normalize("NFKD", nombre)
    sin_acentos = "".join(c for c in sin_acentos if not unicodedata.combining(c))
    slug = re.sub(r"[^a-zA-Z0-9]+", ".", sin_acentos.strip()).strip(".").lower()
    return f"{slug}{DOMINIO_CORPORATIVO}"


class EmpleadoCrear(BaseModel):
    """Datos básicos del empleado.

    El correo se genera automáticamente a partir del nombre y la contraseña
    temporal se asigna según el rol.
    """
    nombre: str = Field(min_length=2, max_length=150)
    rol: Literal["administrador", "recepcionista"]
    email: str | None = Field(default=None, min_length=5, max_length=100)

    @field_validator("email")
    @classmethod
    def correo_empleado_valido(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        valor = valor.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", valor):
            raise ValueError("Ingresa un correo de empleado válido.")
        return valor


class UsuarioActualizar(BaseModel):
    """Campos administrativos permitidos para cambiar rol o estado."""
    rol: RolUsuario
    estado: Literal["ACTIVO", "INACTIVO"] = "ACTIVO"


class UsuarioRespuesta(BaseModel):
    """Datos públicos de una cuenta, sin exponer el hash de contraseña."""
    id_usuario: int
    nombre: str
    email: str
    rol: RolUsuario
    estado: str
    id_huesped: int | None = None
    debe_cambiar_password: bool


class EmpleadoCreadoRespuesta(UsuarioRespuesta):
    """Respuesta de alta con la clave temporal para entrega segura al empleado."""
    password_temporal: str


class PersonalDatosBase(BaseModel):
    """Datos del directorio; solo Recepcion puede tener cuenta web."""
    model_config = ConfigDict(str_strip_whitespace=True)
    nombre: str = Field(min_length=2, max_length=150)
    area: Literal["RECEPCION", "LIMPIEZA", "RESTAURANTE", "SPA", "TRANSPORTE"]
    telefono: str = Field(min_length=7, max_length=20)
    email_contacto: str | None = Field(default="", max_length=100)
    documento_identidad: str = Field(min_length=3, max_length=50)
    turno: Literal["MATUTINO", "VESPERTINO", "NOCTURNO", "ROTATIVO"]
    email_sistema: str | None = Field(default=None, max_length=100)
    password_temporal: str | None = Field(default=None, min_length=12, max_length=128)

    @field_validator("email_contacto", "email_sistema")
    @classmethod
    def correo_valido(cls, valor: str | None) -> str | None:
        if valor is None or not valor.strip():
            return ""
        valor = valor.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", valor):
            raise ValueError("Ingresa un correo electronico valido.")
        return valor

    @field_validator("telefono")
    @classmethod
    def telefono_valido(cls, valor: str) -> str:
        if not re.fullmatch(r"[0-9+\-\s()]+", valor) or sum(c.isdigit() for c in valor) < 7:
            raise ValueError("El telefono debe tener al menos 7 digitos.")
        return valor

    @field_validator("documento_identidad")
    @classmethod
    def documento_valido(cls, valor: str) -> str:
        valor = valor.strip()
        if len(valor) < 3:
            raise ValueError("El documento debe tener al menos 3 caracteres.")
        return valor

    @model_validator(mode="after")
    def acceso_segun_area(self):
        if self.area == "RECEPCION" and not self.email_sistema:
            raise ValueError("El correo de ingreso es obligatorio para Recepcion.")
        if self.area != "RECEPCION" and (self.email_sistema or self.password_temporal):
            raise ValueError("Solo Recepcion puede tener credenciales de acceso.")
        return self


class PersonalCrear(PersonalDatosBase):
    turno: Literal["MATUTINO", "VESPERTINO", "NOCTURNO", "ROTATIVO"] = "ROTATIVO"

    @model_validator(mode="after")
    def clave_temporal_recepcion(self):
        if self.area == "RECEPCION" and not self.password_temporal:
            raise ValueError("Define una contrasena temporal de al menos 12 caracteres.")
        return self


class PersonalActualizar(PersonalDatosBase):
    estado: Literal["ACTIVO", "INACTIVO"]


class PersonalRespuesta(BaseModel):
    id_empleado: int
    nombre: str
    area: str
    telefono: str
    email_contacto: str
    documento_identidad: str
    turno: str
    estado: str
    id_usuario: int | None = None
    email_sistema: str | None = None
    rol_sistema: str | None = None
    password_temporal: str | None = None

class CambioPassword(BaseModel):
    """Nueva contraseña para completar el primer acceso temporal."""
    password_nueva: str = Field(min_length=12, max_length=128)
    confirmar_password: str = Field(min_length=12, max_length=128)

    @field_validator("confirmar_password")
    @classmethod
    def contrasenas_coinciden(cls, valor: str, info: ValidationInfo) -> str:
        password_nueva = info.data.get("password_nueva")
        if password_nueva and valor != password_nueva:
            raise ValueError("Las contraseñas no coinciden.")
        return valor


# --------------------------- SERVICIOS TURÍSTICOS ---------------------------

CategoriaServicio = str


class ServicioCrear(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    """Datos necesarios para crear o actualizar un servicio turístico."""
    nombre_servicio: str = Field(min_length=2, max_length=150,
                                   examples=["Transporte al aeropuerto"])
    categoria: CategoriaServicio = Field(min_length=2, max_length=50,
                                         examples=["TRANSPORTE"])
    descripcion: str = Field(default="", max_length=500)
    precio: float = Field(gt=0, examples=[350.00])
    estado: Literal["ACTIVO", "INACTIVO"] = "ACTIVO"


class ServicioRespuesta(ServicioCrear):
    """Lo que la API devuelve: los datos más el id generado."""
    id_servicio: int


class ServicioReservaCrear(BaseModel):
    """Solicitud para agregar un servicio turístico a una reserva existente."""
    id_servicio: int = Field(gt=0)
    cantidad: int = Field(gt=0, le=50, default=1)
    transporte: DetalleTransporteReserva | None = None


class ServicioReservaRespuesta(BaseModel):
    """Detalle de un servicio ya agregado a una reserva."""
    id_reserva_servicio: int
    id_reserva: int
    id_servicio: int
    nombre_servicio: str
    categoria: str
    cantidad: int
    costo_total: float
    fecha_solicitud: date
    transporte: DetalleTransporteReserva | None = None


# ------------------------------- PAGOS -------------------------------------

class PagoCrear(BaseModel):
    """Datos necesarios para registrar un pago sobre una reserva."""
    model_config = ConfigDict(extra="forbid")

    monto_total: float = Field(gt=0, examples=[1500.00])
    metodo_pago: Literal["EFECTIVO", "TARJETA", "TRANSFERENCIA"]
    referencia: str = Field(default="", max_length=100)
    marca_tarjeta: Literal["VISA", "MASTERCARD"] | None = None
    tipo_tarjeta: Literal["CREDITO", "DEBITO"] | None = None

    @model_validator(mode="after")
    def validar_marca_tarjeta(self):
        es_tarjeta = self.metodo_pago == "TARJETA"
        if es_tarjeta and bool(self.marca_tarjeta) != bool(self.tipo_tarjeta):
            raise ValueError("Selecciona el tipo y la marca para pagos con tarjeta.")
        if not es_tarjeta and (self.marca_tarjeta or self.tipo_tarjeta):
            raise ValueError("El tipo y la marca solo aplican a pagos con tarjeta.")
        return self


class PagoMetodoCrear(BaseModel):
    """Método para liquidar el saldo completo, sin recibir datos de tarjeta."""
    model_config = ConfigDict(extra="forbid")

    metodo_pago: Literal["EFECTIVO", "TARJETA", "TRANSFERENCIA"]
    marca_tarjeta: Literal["VISA", "MASTERCARD"] | None = None
    tipo_tarjeta: Literal["CREDITO", "DEBITO"] | None = None

    @model_validator(mode="after")
    def validar_marca_tarjeta(self):
        es_tarjeta = self.metodo_pago == "TARJETA"
        if es_tarjeta and bool(self.marca_tarjeta) != bool(self.tipo_tarjeta):
            raise ValueError("Selecciona el tipo y la marca para pagos con tarjeta.")
        if not es_tarjeta and (self.marca_tarjeta or self.tipo_tarjeta):
            raise ValueError("El tipo y la marca solo aplican a pagos con tarjeta.")
        return self


class PagoRespuesta(BaseModel):
    """Lo que la API devuelve al consultar pagos."""
    id_pago: int
    id_reserva: int
    monto_total: float
    metodo_pago: str
    fecha_transaccion: date
    estado: str
    referencia: str
    marca_tarjeta: str | None = None
    tipo_tarjeta: str | None = None


class PagoDetalleRespuesta(PagoRespuesta):
    nombre_huesped: str | None = None
    numero_habitacion: str | None = None
    origen: Literal["WEB", "PRESENCIAL"]
    estado_visual: str | None = None


class PagoEstadoActualizar(BaseModel):
    estado: Literal["ANULADO"]


class ConfiguracionHotelActualizar(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    hotel_nombre: str = Field(min_length=3, max_length=150)
    ubicacion: str = Field(min_length=3, max_length=200)
    telefono: str = Field(default="", max_length=30)
    email: str = Field(default="", max_length=100)
    hora_checkin: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    hora_checkout: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    impuesto_porcentaje: float = Field(ge=0, le=30)

    @field_validator("email")
    @classmethod
    def correo_configuracion_valido(cls, valor: str) -> str:
        valor = valor.strip().lower()
        if valor and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", valor):
            raise ValueError("Ingresa un correo electrónico válido.")
        return valor
