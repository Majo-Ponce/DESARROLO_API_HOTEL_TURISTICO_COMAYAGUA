"""Consulta y edición de parámetros generales del hotel."""
from fastapi import APIRouter, Depends

from esquemas import ConfiguracionHotelActualizar
from repositorios.configuracion_repository import ConfiguracionRepository
from seguridad import administrador_actual

router = APIRouter(prefix="/configuracion", tags=["Configuración"])
repo = ConfiguracionRepository()


@router.get("/", dependencies=[Depends(administrador_actual)])
def obtener_configuracion():
    return repo.obtener()


@router.put("/", dependencies=[Depends(administrador_actual)])
def actualizar_configuracion(datos: ConfiguracionHotelActualizar):
    return repo.actualizar(datos.model_dump())
