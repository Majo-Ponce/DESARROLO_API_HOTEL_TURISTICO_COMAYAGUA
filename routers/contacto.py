"""Recepción y seguimiento de consultas enviadas desde el sitio público."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from esquemas import (
    ConsultaContactoAtendida,
    ConsultaContactoCrear,
    ConsultaContactoRespuesta,
)
from repositorios.contacto_repository import ContactoRepository
from seguridad import personal_actual

router = APIRouter(prefix="/contacto/consultas", tags=["Consultas de contacto"])
repo = ContactoRepository()


@router.post("/", status_code=201, response_model=ConsultaContactoRespuesta)
def crear_consulta(datos: ConsultaContactoCrear):
    """Guarda una consulta pública después de validar sus campos."""
    return repo.crear(datos.model_dump())


@router.get(
    "/",
    response_model=list[ConsultaContactoRespuesta],
    dependencies=[Depends(personal_actual)],
)
def listar_consultas(
    estado: Literal["PENDIENTE", "ATENDIDA"] | None = None,
):
    """Permite a Recepción y Administración consultar y filtrar las consultas."""
    return repo.listar(estado)


@router.patch(
    "/{id_consulta}",
    response_model=ConsultaContactoRespuesta,
    dependencies=[Depends(personal_actual)],
)
def marcar_consulta_atendida(
    id_consulta: int,
    datos: ConsultaContactoAtendida,
):
    """Marca una consulta como atendida; no se ofrece borrado físico."""
    consulta = repo.marcar_atendida(id_consulta)
    if consulta is None:
        raise HTTPException(status_code=404, detail="La consulta no existe.")
    return consulta
