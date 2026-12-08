"""Directorio y gestiÃ³n del personal del hotel (solo administraciÃ³n)."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from esquemas import PersonalActualizar, PersonalCrear, PersonalRespuesta
from repositorios.personal_repository import PersonalRepository
from seguridad import administrador_actual, hashear_password

router = APIRouter(prefix="/personal", tags=["Personal"])
repo = PersonalRepository()


@router.get("/", response_model=list[PersonalRespuesta],
            dependencies=[Depends(administrador_actual)])
def listar_personal():
    return repo.listar()


@router.post("/", status_code=201, response_model=PersonalRespuesta,
             dependencies=[Depends(administrador_actual)])
def crear_personal(datos: PersonalCrear):
    password_temporal = datos.password_temporal
    try:
        id_empleado = repo.crear(
            datos.model_dump(),
            hashear_password(password_temporal) if password_temporal else None,
        )
    except sqlite3.IntegrityError as error:
        raise HTTPException(
            status_code=400,
            detail="El correo de ingreso o documento ya está registrado.",
        ) from error
    resultado = repo.obtener(id_empleado)
    resultado["password_temporal"] = password_temporal
    return resultado


@router.put("/{id_empleado}", response_model=PersonalRespuesta,
            dependencies=[Depends(administrador_actual)])
def actualizar_personal(id_empleado: int, datos: PersonalActualizar):
    actual = repo.obtener(id_empleado)
    if actual is None:
        raise HTTPException(status_code=404, detail="No existe ese empleado.")
    if datos.area == "RECEPCION" and actual["id_usuario"] is None and not datos.password_temporal:
        raise HTTPException(status_code=400, detail="Define una contraseña inicial de al menos 12 caracteres para crear el acceso.")
    password_temporal = datos.password_temporal
    try:
        repo.actualizar(
            id_empleado, datos.model_dump(),
            hashear_password(password_temporal) if password_temporal else None,
        )
    except sqlite3.IntegrityError as error:
        raise HTTPException(
            status_code=400,
            detail="El correo de ingreso o documento ya está registrado.",
        ) from error
    resultado = repo.obtener(id_empleado)
    resultado["password_temporal"] = password_temporal
    return resultado
