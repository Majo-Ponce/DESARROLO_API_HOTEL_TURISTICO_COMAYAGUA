"""Router de pagos: registrar abonos y consultar el historial de una reserva.

Regla de negocio: nunca se acepta un pago mayor al saldo pendiente de la
reserva (costo de hospedaje + servicios turísticos, menos lo ya pagado).

Códigos HTTP: 200 éxito, 201 creado, 400 regla violada, 404 no existe.
"""
from datetime import date
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query

from esquemas import (
    PagoCrear,
    PagoDetalleRespuesta,
    PagoEstadoActualizar,
    PagoMetodoCrear,
    PagoRespuesta,
)
from modelos.pago import Pago
from repositorios.pago_repository import PagoRepository
from repositorios.reserva_repository import ReservaRepository
from seguridad import administrador_actual, personal_actual, turista_actual, usuario_actual

router = APIRouter(prefix="/pagos", tags=["Pagos"])
repo = PagoRepository()
repo_reservas = ReservaRepository()


def _obtener_reserva_o_404(id_reserva: int) -> dict:
    reserva = repo_reservas.obtener_por_id(id_reserva)
    if reserva is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe la reserva con id {id_reserva}.",
        )
    return reserva


@router.get("/", response_model=list[PagoDetalleRespuesta],
            dependencies=[Depends(administrador_actual)])
def listar_pagos(
    metodo: str = Query(default="", max_length=50),
    estado: str = Query(default="", max_length=60),
    origen: str = Query(default="", pattern="^(|WEB|PRESENCIAL)$"),
    desde: date | None = None,
    hasta: date | None = None,
):
    if desde and hasta and desde > hasta:
        raise HTTPException(status_code=400, detail="La fecha inicial debe ser anterior a la final.")
    return repo.listar_general(
        metodo.strip().upper(), estado.strip().upper(), origen,
        desde.isoformat() if desde else "", hasta.isoformat() if hasta else "",
    )


@router.get("/saldos", dependencies=[Depends(administrador_actual)])
def listar_saldos_pendientes(
    origen: str = Query(default="", pattern="^(|WEB|PRESENCIAL)$"),
    q: str = Query(default="", max_length=100),
):
    return repo.listar_saldos(origen=origen, q=q.strip())


@router.post("/reservas/{id_reserva}", status_code=201)
def registrar_pago(id_reserva: int, datos: PagoCrear,
                   usuario: dict = Depends(usuario_actual)):
    """Registra un pago; rechaza montos que superen el saldo pendiente."""
    reserva = _obtener_reserva_o_404(id_reserva)
    if usuario["rol"] == "turista":
        if reserva["id_huesped"] != usuario["id_huesped"]:
            raise HTTPException(status_code=404, detail="No existe la reserva solicitada.")
        if reserva["estado"] not in {"CONFIRMADA", "COMPLETADA"}:
            raise HTTPException(status_code=400, detail="Solo puedes pagar reservas confirmadas o completadas.")
    if reserva["estado"] == "CANCELADA":
        raise HTTPException(status_code=400, detail="No se aceptan pagos para una reserva cancelada.")
    saldo_pendiente = repo.calcular_saldo_pendiente(id_reserva)
    if saldo_pendiente <= 0:
        raise HTTPException(
            status_code=400,
            detail="La reserva ya está completamente saldada.",
        )
    if datos.monto_total > saldo_pendiente:
        raise HTTPException(
            status_code=400,
            detail=f"El pago de {datos.monto_total:.2f} supera el saldo pendiente "
                   f"de {saldo_pendiente:.2f}.",
        )
    if (
        usuario["rol"] == "recepcionista"
        and repo.origen_reserva(id_reserva) == "PRESENCIAL"
        and abs(float(datos.monto_total) - float(saldo_pendiente)) > 0.01
    ):
        raise HTTPException(
            status_code=400,
            detail="En reservas presenciales, registra el saldo completo en un solo cobro.",
        )
    pago = Pago(id_reserva=id_reserva, **datos.model_dump())
    nuevo_id = repo.crear(pago)
    return {
        "mensaje": "Pago registrado correctamente.",
        "pago": repo.obtener_detalle(nuevo_id),
        "saldo_pendiente": repo.calcular_saldo_pendiente(id_reserva),
    }


@router.post("/reservas/{id_reserva}/pagar-total", status_code=201)
def registrar_pago_total(
    id_reserva: int,
    datos: PagoMetodoCrear,
    usuario: dict = Depends(turista_actual),
):
    """Registra en un único movimiento el saldo pendiente de una reserva propia."""
    pago = Pago(
        id_reserva=id_reserva,
        monto_total=0,
        referencia=f"RNV-{id_reserva}-{secrets.token_hex(4).upper()}",
        **datos.model_dump(),
    )
    try:
        nuevo_id = repo.registrar_pago_total(
            id_reserva, usuario["id_huesped"], pago
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {
        "mensaje": "Pago total registrado correctamente.",
        "pago": repo.obtener_detalle(nuevo_id),
        "saldo_pendiente": repo.calcular_saldo_pendiente(id_reserva),
    }


@router.patch("/{id_pago}/anular", dependencies=[Depends(administrador_actual)])
def anular_pago(id_pago: int, datos: PagoEstadoActualizar):
    pago = repo.obtener_por_id(id_pago)
    if pago is None:
        raise HTTPException(status_code=404, detail="No existe ese pago.")
    if not repo.actualizar_estado(id_pago, datos.estado):
        raise HTTPException(status_code=400, detail="El pago ya fue anulado.")
    return {
        "mensaje": "Abono anulado; el saldo pendiente fue recalculado.",
        "pago": repo.obtener_detalle(id_pago),
        "saldo_pendiente": repo.calcular_saldo_pendiente(pago["id_reserva"]),
    }


@router.get("/reservas/{id_reserva}", response_model=list[PagoRespuesta])
def listar_pagos_de_reserva(id_reserva: int, usuario: dict = Depends(usuario_actual)):
    """El personal ve cualquier reserva; el turista solo la suya."""
    reserva = _obtener_reserva_o_404(id_reserva)
    if (
        usuario["rol"] == "turista"
        and reserva["id_huesped"] != usuario["id_huesped"]
    ):
        raise HTTPException(status_code=404, detail="No existe la reserva solicitada.")
    return repo.listar_por_reserva(id_reserva)


@router.get("/reservas/{id_reserva}/saldo")
def consultar_saldo(id_reserva: int, usuario: dict = Depends(usuario_actual)):
    """Devuelve el desglose de costos, lo pagado y el saldo pendiente."""
    reserva = _obtener_reserva_o_404(id_reserva)
    if (
        usuario["rol"] == "turista"
        and reserva["id_huesped"] != usuario["id_huesped"]
    ):
        raise HTTPException(status_code=404, detail="No existe la reserva solicitada.")
    return {
        "id_reserva": id_reserva,
        "origen": repo.origen_reserva(id_reserva),
        "costo_hospedaje": repo.calcular_costo_hospedaje(id_reserva),
        "costo_servicios": repo.calcular_total_servicios(id_reserva),
        "costo_total": repo.calcular_costo_total(id_reserva),
        "total_pagado": repo.calcular_total_pagado(id_reserva),
        "saldo_pendiente": repo.calcular_saldo_pendiente(id_reserva),
    }
