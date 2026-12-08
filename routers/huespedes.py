"""Router de huéspedes: CRUD completo (capa de controladores).

Lectura: administración y recepción. Alta, edición y baja: solo administrador.

Códigos HTTP usados:
  200 - consulta, actualización o eliminación exitosa
  201 - creación exitosa
  400 - datos inválidos, documento/correo repetido o huésped con vínculos
  404 - el huésped no existe
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from esquemas import HuespedCrear, HuespedDetalleRespuesta, HuespedRespuesta
from modelos.huesped import Huesped
from repositorios.huesped_repository import HuespedRepository
from seguridad import administrador_actual, personal_actual

router = APIRouter(prefix="/huespedes", tags=["Huéspedes"])
repo = HuespedRepository()


def _huesped_o_404(id_huesped: int) -> dict:
    huesped = repo.obtener_por_id(id_huesped)
    if huesped is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe el huésped con id {id_huesped}.",
        )
    return huesped


def _validar_unicidad(datos: HuespedCrear, excluir_id: int | None = None) -> None:
    """Rechaza (400) un documento o correo que ya pertenece a otro huésped."""
    if repo.existe_documento(datos.documento_identidad, excluir_id):
        raise HTTPException(
            status_code=400,
            detail=f"Ya existe un huésped con el documento '{datos.documento_identidad}'.",
        )
    if datos.email and repo.existe_email(datos.email, excluir_id):
        raise HTTPException(
            status_code=400,
            detail=f"Ya existe un huésped con el correo '{datos.email}'.",
        )


@router.get("/", response_model=list[HuespedDetalleRespuesta],
            dependencies=[Depends(personal_actual)])
def listar_huespedes(q: str = Query(default="", max_length=100)):
    """Lista huéspedes; `q` busca por nombre, documento, correo o teléfono."""
    return repo.listar_detalle(q.strip())


@router.post("/presencial", status_code=201, response_model=HuespedRespuesta,
             dependencies=[Depends(personal_actual)])
def crear_huesped_presencial(datos: HuespedCrear):
    """Registra en mostrador un perfil de huésped sin crear cuenta web."""
    _validar_unicidad(datos)
    nuevo_id = repo.crear(Huesped(**datos.model_dump()))
    return repo.obtener_por_id(nuevo_id)


@router.get("/{id_huesped}", response_model=HuespedRespuesta,
            dependencies=[Depends(personal_actual)])
def obtener_huesped(id_huesped: int):
    """Devuelve un huésped por su id. 404 si no existe."""
    return _huesped_o_404(id_huesped)


@router.get("/{id_huesped}/reservas", dependencies=[Depends(personal_actual)])
def historial_de_reservas(id_huesped: int):
    """Historial de reservas del huésped (ficha histórica)."""
    _huesped_o_404(id_huesped)
    return repo.historial_reservas(id_huesped)


@router.post("/", status_code=201, response_model=HuespedRespuesta,
             dependencies=[Depends(administrador_actual)])
def crear_huesped(datos: HuespedCrear):
    """Crea un huésped. 400 si el documento o el correo ya están registrados."""
    _validar_unicidad(datos)
    nuevo_id = repo.crear(Huesped(**datos.model_dump()))
    return repo.obtener_por_id(nuevo_id)


@router.put("/{id_huesped}", response_model=HuespedRespuesta,
            dependencies=[Depends(administrador_actual)])
def actualizar_huesped(id_huesped: int, datos: HuespedCrear):
    """Actualiza un huésped. 404 si no existe, 400 si documento/correo se repiten."""
    _huesped_o_404(id_huesped)
    _validar_unicidad(datos, excluir_id=id_huesped)
    repo.actualizar(id_huesped, Huesped(**datos.model_dump()))
    return repo.obtener_por_id(id_huesped)


@router.delete("/{id_huesped}", dependencies=[Depends(administrador_actual)])
def eliminar_huesped(id_huesped: int):
    """Elimina un huésped. 404 si no existe, 400 si tiene reservas o cuenta."""
    _huesped_o_404(id_huesped)
    if repo.tiene_reservas(id_huesped):
        raise HTTPException(
            status_code=400,
            detail="No se puede eliminar el huésped porque tiene reservas registradas.",
        )
    if repo.tiene_cuenta(id_huesped):
        raise HTTPException(
            status_code=400,
            detail="No se puede eliminar el huésped porque tiene una cuenta de acceso vinculada.",
        )
    repo.eliminar(id_huesped)
    return {"mensaje": f"Huésped {id_huesped} eliminado correctamente."}
