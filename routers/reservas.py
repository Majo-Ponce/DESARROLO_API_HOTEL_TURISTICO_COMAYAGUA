"""Router de reservas: endpoints del CRUD (capa de controladores).

Aquí se validan las REGLAS DE NEGOCIO de la ficha del proyecto:
  1. La salida (checkout) es posterior a la entrada (checkin) -> esquemas.py
  2. Dos reservas de la misma habitación no se traslapan en fechas.
  3. El número de personas no supera la capacidad de la habitación.

Códigos HTTP: 200 éxito, 201 creado, 400 regla violada, 404 no existe.
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query

from esquemas import (
    ReservaClienteCrear,
    ReservaCheckoutCrear,
    ReservaCrear,
    ReservaDetalleRespuesta,
    ReservaEstadoActualizar,
    ReservaHabitacionActualizar,
    ReservaPresencialCrear,
    ReservaOperativaActualizar,
    ReservaRespuesta,
    ServicioReservaCrear,
    ServicioReservaRespuesta,
)
from modelos.reserva import Reserva
from repositorios.reserva_repository import ReservaRepository
from repositorios.habitacion_repository import HabitacionRepository
from repositorios.huesped_repository import HuespedRepository
from repositorios.pago_repository import PagoRepository
from repositorios.servicio_repository import ServicioRepository
from seguridad import administrador_actual, personal_actual, requiere_roles, turista_actual, usuario_actual

router = APIRouter(prefix="/reservas", tags=["Reservas"])
repo = ReservaRepository()
repo_habitaciones = HabitacionRepository()
repo_huespedes = HuespedRepository()
repo_servicios = ServicioRepository()
repo_pagos = PagoRepository()


def _reserva_propia_o_404(id_reserva: int, usuario: dict) -> dict:
    """Devuelve la reserva si el personal puede verla o el turista es dueño."""
    reserva = repo.obtener_por_id(id_reserva)
    if reserva is None or (
        usuario["rol"] == "turista"
        and reserva["id_huesped"] != usuario["id_huesped"]
    ):
        raise HTTPException(status_code=404, detail="No existe la reserva solicitada.")
    return reserva


ESTADOS_ACTIVOS = ("PENDIENTE", "CONFIRMADA")
TRANSICIONES_RECEPCION = {
    "PENDIENTE": {"CONFIRMADA", "CANCELADA"},
    "CONFIRMADA": {"COMPLETADA"},
}


def _validar_transicion_recepcion(estado_actual: str, estado_nuevo: str) -> None:
    if estado_nuevo != estado_actual and estado_nuevo not in TRANSICIONES_RECEPCION.get(estado_actual, set()):
        raise HTTPException(
            status_code=403,
            detail="Ese cambio de estado requiere acceso administrativo.",
        )


def _validar_reglas_de_negocio(datos: ReservaCrear,
                               excluir_reserva: int = None,
                               exigir_fecha_futura: bool = False) -> dict:
    """Valida huésped, habitación, capacidad y traslape de fechas.

    Devuelve la habitación (para conocer su precio) o lanza el error HTTP
    correspondiente. Se usa tanto en POST como en PUT.
    `exigir_fecha_futura` (solo alta administrativa) rechaza entradas pasadas
    en reservas que van a ocupar la habitación.
    """
    if repo_huespedes.obtener_por_id(datos.id_huesped) is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe el huésped con id {datos.id_huesped}.",
        )
    habitacion = repo_habitaciones.obtener_por_id(datos.id_habitacion)
    if habitacion is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe la habitación con id {datos.id_habitacion}.",
        )
    if datos.estado not in ESTADOS_ACTIVOS:
        # Una reserva cancelada o completada ya no ocupa la habitación.
        return habitacion
    if exigir_fecha_futura and datos.fecha_checkin < date.today():
        raise HTTPException(
            status_code=400,
            detail="La fecha de entrada no puede ser anterior a hoy.",
        )
    if habitacion["estado"] != "DISPONIBLE":
        situacion = (
            "está en mantenimiento"
            if habitacion["estado"] == "MANTENIMIENTO"
            else "no está disponible"
        )
        raise HTTPException(
            status_code=400,
            detail=f"La habitación {habitacion['numero_habitacion']} {situacion} "
                   "y no admite reservas.",
        )
    total_personas = datos.cantidad_adultos + datos.cantidad_ninos
    if total_personas > habitacion["capacidad"]:
        raise HTTPException(
            status_code=400,
            detail=f"La habitación {habitacion['numero_habitacion']} tiene "
                   f"capacidad para {habitacion['capacidad']} persona(s) y la "
                   f"reserva es para {total_personas}.",
        )
    if repo.hay_traslape(datos.id_habitacion, datos.fecha_checkin.isoformat(),
                         datos.fecha_checkout.isoformat(),
                         excluir_id=excluir_reserva):
        raise HTTPException(
            status_code=400,
            detail=f"La habitación {habitacion['numero_habitacion']} ya tiene "
                   f"una reserva entre {datos.fecha_checkin} y "
                   f"{datos.fecha_checkout}.",
        )
    return habitacion


@router.get("/", response_model=list[ReservaRespuesta],
            dependencies=[Depends(personal_actual)])
def listar_reservas():
    """Lista todas las reservas para administración y recepción."""
    return repo.listar()


@router.get("/detalle", response_model=list[ReservaDetalleRespuesta],
            dependencies=[Depends(personal_actual)])
def listar_reservas_con_detalle(
    q: str = Query(default="", max_length=100),
    estado: str = Query(default="", max_length=20),
):
    """Reservas con huésped y habitación; admite búsqueda `q` y filtro `estado`."""
    return repo.listar_detalle(q.strip(), estado.strip().upper())


@router.get("/{id_reserva}/habitaciones-disponibles")
def listar_habitaciones_disponibles_para_reserva(
    id_reserva: int,
    entrada: date,
    salida: date,
    usuario: dict = Depends(requiere_roles("recepcionista")),
):
    """Consulta habitaciones libres para editar una reserva sin contarla a sí misma."""
    actual = repo.obtener_por_id(id_reserva)
    if actual is None:
        raise HTTPException(status_code=404, detail="No existe esa reserva.")
    if actual["estado"] not in ESTADOS_ACTIVOS:
        raise HTTPException(status_code=400, detail="Solo se pueden editar reservas activas.")
    if salida <= entrada:
        raise HTTPException(
            status_code=400,
            detail="La fecha de salida debe ser posterior a la fecha de entrada.",
        )
    return [
        habitacion for habitacion in repo_habitaciones.listar()
        if habitacion["estado"] == "DISPONIBLE"
        and not repo.hay_traslape(
            habitacion["id_habitacion"], entrada.isoformat(), salida.isoformat(),
            excluir_id=id_reserva,
        )
    ]


@router.get("/mias", response_model=list[ReservaRespuesta])
def listar_mis_reservas(usuario: dict = Depends(turista_actual)):
    """Devuelve exclusivamente las reservas del usuario autenticado."""
    if usuario["id_huesped"] is None:
        return []
    return repo.listar_por_huesped(usuario["id_huesped"])


def _guardar_reserva(datos: ReservaCrear, exigir_fecha_futura: bool = False) -> dict:
    habitacion = _validar_reglas_de_negocio(
        datos, exigir_fecha_futura=exigir_fecha_futura
    )
    reserva = Reserva(**datos.model_dump(mode="json"))
    nuevo_id = repo.crear(reserva)
    return {
        "mensaje": "Reserva creada correctamente.",
        "reserva": repo.obtener_por_id(nuevo_id),
        "noches": reserva.calcular_noches(),
        "costo_estadia": reserva.calcular_costo_estadia(habitacion["precio_noche"]),
    }


@router.post("/publicas", status_code=410, deprecated=True)
def crear_reserva_publica(_: dict = Depends(turista_actual)):
    """Rechaza el flujo legado: las reservas Web deben tener cuenta y checkout."""
    raise HTTPException(
        status_code=410,
        detail="Las reservas Web requieren cuenta. Usa /reservas/mias/checkout.",
    )


@router.post("/presencial", status_code=201)
def crear_reserva_presencial(
    datos: ReservaPresencialCrear,
    usuario: dict = Depends(personal_actual),
):
    """Alta de mostrador para huésped nuevo, sin generar cuenta de acceso."""
    try:
        id_reserva, precio_noche = repo.crear_reserva_presencial_nuevo_huesped(
            datos.model_dump()
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    reserva = repo.obtener_por_id(id_reserva)
    entidad = Reserva(**reserva)
    return {
        "mensaje": "Reserva presencial confirmada.",
        "reserva": reserva,
        "noches": entidad.calcular_noches(),
        "costo_estadia": entidad.calcular_costo_estadia(precio_noche),
    }


@router.post("/mias", status_code=201)
def crear_mi_reserva(datos: ReservaClienteCrear,
                     usuario: dict = Depends(turista_actual)):
    """Crea una reserva vinculada al huésped de la sesión, nunca al body."""
    if usuario["id_huesped"] is None:
        raise HTTPException(status_code=400, detail="La cuenta no tiene perfil de huésped.")
    datos_completos = ReservaCrear(
        id_huesped=usuario["id_huesped"], **datos.model_dump()
    )
    return _guardar_reserva(datos_completos)


@router.post("/mias/checkout", status_code=201)
def crear_checkout_reserva(
    datos: ReservaCheckoutCrear,
    usuario: dict = Depends(turista_actual),
):
    """Crea una reserva Web y sus cargos adicionales en una sola transacción."""
    if usuario["id_huesped"] is None:
        raise HTTPException(status_code=400, detail="La cuenta no tiene perfil de huésped.")
    try:
        datos_checkout = datos.model_dump(mode="json", exclude={"pago"})
        datos_checkout["pago"] = {
            "marca_tarjeta": datos.pago.marca_tarjeta,
            "tipo_tarjeta": datos.pago.tipo_tarjeta,
        }
        checkout = repo.crear_checkout(
            usuario["id_huesped"], datos_checkout
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {
        "mensaje": "Reserva confirmada y pago total registrado.",
        "reserva": repo.obtener_por_id(checkout["id_reserva"]),
        "noches": checkout["noches"],
        "tipo_habitacion": checkout["tipo_habitacion"],
        "precio_noche": checkout["precio_noche"],
        "costo_estadia": checkout["costo_estadia"],
        "servicios": checkout["servicios"],
        "costo_servicios": checkout["costo_servicios"],
        "costo_total": checkout["costo_total"],
        "pago": checkout["pago"],
    }


@router.post("/mias/{id_reserva}/cancelar")
def cancelar_mi_reserva(
    id_reserva: int, usuario: dict = Depends(turista_actual)
):
    """Cancela una reserva propia sin permitir modificar la de otro turista."""
    reserva = repo.obtener_por_id(id_reserva)
    if reserva is None or reserva["id_huesped"] != usuario["id_huesped"]:
        raise HTTPException(status_code=404, detail="No existe esa reserva.")
    if reserva["estado"] in {"COMPLETADA", "CANCELADA"}:
        raise HTTPException(
            status_code=400,
            detail="La reserva ya está completada o cancelada.",
        )
    repo.actualizar_estado(id_reserva, "CANCELADA")
    return {"mensaje": "Reserva cancelada.", "id_reserva": id_reserva}


@router.get("/{id_reserva}", response_model=ReservaRespuesta)
def obtener_reserva(id_reserva: int, usuario: dict = Depends(usuario_actual)):
    """El administrador o el huésped propietario pueden consultar la reserva."""
    reserva = repo.obtener_por_id(id_reserva)
    if reserva is None or (
        usuario["rol"] == "turista"
        and reserva["id_huesped"] != usuario["id_huesped"]
    ):
        raise HTTPException(
            status_code=404,
            detail="No existe la reserva solicitada.",
        )
    return reserva


@router.post("/", status_code=201,
             dependencies=[Depends(personal_actual)])
def crear_reserva(
    datos: ReservaCrear,
    usuario: dict = Depends(personal_actual),
):
    """Crea una reserva validando TODAS las reglas de negocio.

    La respuesta incluye las noches y el costo de la estadía, calculados
    con los métodos de negocio de la clase Reserva.
    """
    if usuario["rol"] == "recepcionista" and datos.estado not in {"PENDIENTE", "CONFIRMADA"}:
        raise HTTPException(
            status_code=403,
            detail="Recepcion solo puede abrir reservas pendientes o confirmadas.",
        )
    return _guardar_reserva(datos, exigir_fecha_futura=True)


@router.patch("/{id_reserva}/estado", response_model=ReservaRespuesta,
              dependencies=[Depends(personal_actual)])
def cambiar_estado_reserva(
    id_reserva: int,
    datos: ReservaEstadoActualizar,
    usuario: dict = Depends(personal_actual),
):
    """Confirma, cancela o completa una reserva sin reenviar todos sus datos."""
    actual = repo.obtener_por_id(id_reserva)
    if actual is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe la reserva con id {id_reserva}.",
        )
    if usuario["rol"] == "recepcionista":
        _validar_transicion_recepcion(actual["estado"], datos.estado)
    if actual["estado"] == "COMPLETADA" and datos.estado == "CANCELADA":
        raise HTTPException(
            status_code=400,
            detail="No se puede cancelar una reserva ya completada.",
        )
    if datos.estado in ESTADOS_ACTIVOS and actual["estado"] not in ESTADOS_ACTIVOS:
        # Al reactivar una reserva se vuelven a comprobar las reglas.
        _validar_reglas_de_negocio(
            ReservaCrear(**{**actual, "estado": datos.estado}),
            excluir_reserva=id_reserva,
        )
    repo.actualizar_estado(id_reserva, datos.estado)
    return repo.obtener_por_id(id_reserva)


@router.patch("/{id_reserva}/operativa", response_model=ReservaRespuesta)
def actualizar_reserva_operativa(
    id_reserva: int,
    datos: ReservaOperativaActualizar,
    usuario: dict = Depends(requiere_roles("recepcionista")),
):
    """Actualiza habitación, fechas y estado usando las reglas de Recepción."""
    actual = repo.obtener_por_id(id_reserva)
    if actual is None:
        raise HTTPException(status_code=404, detail="No existe esa reserva.")
    if actual["estado"] not in ESTADOS_ACTIVOS:
        raise HTTPException(status_code=400, detail="Solo se pueden editar reservas activas.")
    _validar_transicion_recepcion(actual["estado"], datos.estado)

    datos_reserva = ReservaCrear(
        id_huesped=actual["id_huesped"],
        id_habitacion=datos.id_habitacion,
        fecha_checkin=datos.fecha_checkin,
        fecha_checkout=datos.fecha_checkout,
        cantidad_adultos=actual["cantidad_adultos"],
        cantidad_ninos=actual["cantidad_ninos"],
        estado=datos.estado,
    )
    _validar_reglas_de_negocio(datos_reserva, excluir_reserva=id_reserva)
    reserva = Reserva(
        **datos_reserva.model_dump(mode="json"),
        fecha_reserva=actual["fecha_reserva"],
    )
    repo.actualizar(id_reserva, reserva)
    return repo.obtener_por_id(id_reserva)


@router.patch("/{id_reserva}/habitacion", response_model=ReservaRespuesta,
             dependencies=[Depends(personal_actual)])
def asignar_habitacion_reserva(
    id_reserva: int, datos: ReservaHabitacionActualizar
):
    """Permite a recepción cambiar solo la habitación asignada."""
    actual = repo.obtener_por_id(id_reserva)
    if actual is None:
        raise HTTPException(status_code=404, detail="No existe esa reserva.")
    if actual["estado"] not in ESTADOS_ACTIVOS:
        raise HTTPException(status_code=400, detail="Solo se pueden reasignar reservas activas.")
    datos_reserva = ReservaCrear(
        id_huesped=actual["id_huesped"],
        id_habitacion=datos.id_habitacion,
        fecha_checkin=actual["fecha_checkin"],
        fecha_checkout=actual["fecha_checkout"],
        cantidad_adultos=actual["cantidad_adultos"],
        cantidad_ninos=actual["cantidad_ninos"],
        estado=actual["estado"],
    )
    _validar_reglas_de_negocio(datos_reserva, excluir_reserva=id_reserva)
    reserva = Reserva(
        **datos_reserva.model_dump(mode="json"),
        fecha_reserva=actual["fecha_reserva"],
    )
    repo.actualizar(id_reserva, reserva)
    return repo.obtener_por_id(id_reserva)


@router.put("/{id_reserva}", response_model=ReservaRespuesta,
            dependencies=[Depends(administrador_actual)])
def actualizar_reserva(id_reserva: int, datos: ReservaCrear):
    """Actualiza una reserva validando las mismas reglas de negocio."""
    reserva_actual = repo.obtener_por_id(id_reserva)
    if reserva_actual is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe la reserva con id {id_reserva}.",
        )
    _validar_reglas_de_negocio(datos, excluir_reserva=id_reserva)
    reserva = Reserva(**datos.model_dump(mode="json"),
                      fecha_reserva=reserva_actual["fecha_reserva"])
    repo.actualizar(id_reserva, reserva)
    return repo.obtener_por_id(id_reserva)


@router.delete("/{id_reserva}", dependencies=[Depends(administrador_actual)])
def eliminar_reserva(id_reserva: int):
    """Elimina una reserva. 404 si no existe."""
    if repo.obtener_por_id(id_reserva) is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe la reserva con id {id_reserva}.",
        )
    repo.eliminar(id_reserva)
    return {"mensaje": f"Reserva {id_reserva} eliminada correctamente."}


# ---- Servicios turísticos agregados a una reserva ----

@router.get("/{id_reserva}/servicios", response_model=list[ServicioReservaRespuesta])
def listar_servicios_de_reserva(id_reserva: int, usuario: dict = Depends(usuario_actual)):
    """El personal ve cualquier reserva; el turista solo la suya."""
    _reserva_propia_o_404(id_reserva, usuario)
    return repo_servicios.listar_servicios_de_reserva(id_reserva)


@router.post("/{id_reserva}/servicios", status_code=201)
def agregar_servicio_a_reserva(
    id_reserva: int, datos: ServicioReservaCrear,
    usuario: dict = Depends(usuario_actual),
):
    """Agrega un servicio turístico a la reserva y recalcula el costo total."""
    _reserva_propia_o_404(id_reserva, usuario)
    servicio = repo_servicios.obtener_por_id(datos.id_servicio)
    if servicio is None:
        raise HTTPException(
            status_code=404, detail=f"No existe el servicio con id {datos.id_servicio}."
        )
    es_transporte = servicio["categoria"].strip().upper() == "TRANSPORTE"
    if es_transporte and usuario["rol"] == "turista" and datos.transporte is None:
        raise HTTPException(
            status_code=400,
            detail="Completa origen, fecha, hora y tipo para agregar transporte.",
        )
    if not es_transporte and datos.transporte is not None:
        raise HTTPException(
            status_code=400,
            detail="Los detalles de traslado solo aplican a servicios de transporte.",
        )
    try:
        repo_servicios.agregar_a_reserva(
            id_reserva,
            datos.id_servicio,
            datos.cantidad,
            datos.transporte.model_dump(mode="json") if datos.transporte else None,
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {
        "mensaje": "Servicio agregado a la reserva.",
        "servicios": repo_servicios.listar_servicios_de_reserva(id_reserva),
        "costo_total": repo_pagos.calcular_costo_total(id_reserva),
    }


@router.delete("/{id_reserva}/servicios/{id_reserva_servicio}")
def quitar_servicio_de_reserva(
    id_reserva: int, id_reserva_servicio: int,
    usuario: dict = Depends(usuario_actual),
):
    """Quita un servicio agregado a la reserva y recalcula el costo total."""
    if usuario["rol"] == "recepcionista":
        raise HTTPException(
            status_code=403,
            detail="Recepción puede agregar servicios, pero no eliminar cargos registrados.",
        )
    _reserva_propia_o_404(id_reserva, usuario)
    eliminado = repo_servicios.quitar_de_reserva(id_reserva, id_reserva_servicio)
    if not eliminado:
        raise HTTPException(
            status_code=404,
            detail="Ese servicio no está agregado a la reserva indicada.",
        )
    return {
        "mensaje": "Servicio quitado de la reserva.",
        "costo_total": repo_pagos.calcular_costo_total(id_reserva),
    }


@router.get("/{id_reserva}/total")
def obtener_costo_total(id_reserva: int, usuario: dict = Depends(usuario_actual)):
    """Desglosa el costo de hospedaje, servicios y el total de la reserva."""
    _reserva_propia_o_404(id_reserva, usuario)
    return {
        "id_reserva": id_reserva,
        "costo_hospedaje": repo_pagos.calcular_costo_hospedaje(id_reserva),
        "costo_servicios": repo_pagos.calcular_total_servicios(id_reserva),
        "costo_total": repo_pagos.calcular_costo_total(id_reserva),
    }
