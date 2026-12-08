"""Router de servicios turísticos: endpoints del CRUD (capa de controladores).

Categorías: HOSPEDAJE, TRANSPORTE, RECREACION.
Códigos HTTP: 200 éxito, 201 creado, 400 regla violada, 404 no existe.
"""
from fastapi import APIRouter, Depends, HTTPException

from esquemas import ServicioCrear, ServicioRespuesta
from modelos.servicio import Servicio
from repositorios.servicio_repository import ServicioRepository
from seguridad import administrador_actual

router = APIRouter(prefix="/servicios", tags=["Servicios turísticos"])
repo = ServicioRepository()


def validar_categoria(datos: ServicioCrear) -> None:
    if datos.categoria.upper() == "TOUR":
        raise HTTPException(status_code=400, detail="La categoría TOUR no está disponible.")


@router.get("/", response_model=list[ServicioRespuesta])
def listar_servicios(categoria: str | None = None,
                     solo_activos: bool = False):
    """Lista el catálogo de servicios turísticos; es consulta pública."""
    return repo.listar_por_categoria(categoria, solo_activos)


@router.get("/{id_servicio}", response_model=ServicioRespuesta)
def obtener_servicio(id_servicio: int):
    """Devuelve un servicio por su id. 404 si no existe."""
    servicio = repo.obtener_por_id(id_servicio)
    if servicio is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe el servicio con id {id_servicio}.",
        )
    return servicio


@router.post("/", status_code=201, response_model=ServicioRespuesta,
             dependencies=[Depends(administrador_actual)])
def crear_servicio(datos: ServicioCrear):
    """Crea un servicio turístico. 400 si el nombre ya está registrado."""
    validar_categoria(datos)
    if repo.existe_nombre(datos.nombre_servicio):
        raise HTTPException(
            status_code=400,
            detail=f"Ya existe un servicio con el nombre '{datos.nombre_servicio}'.",
        )
    servicio = Servicio(**datos.model_dump())
    nuevo_id = repo.crear(servicio)
    return repo.obtener_por_id(nuevo_id)


@router.put("/{id_servicio}", response_model=ServicioRespuesta,
            dependencies=[Depends(administrador_actual)])
def actualizar_servicio(id_servicio: int, datos: ServicioCrear):
    """Actualiza un servicio. 404 si no existe, 400 si el nombre se repite."""
    if repo.obtener_por_id(id_servicio) is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe el servicio con id {id_servicio}.",
        )
    validar_categoria(datos)
    if repo.existe_nombre(datos.nombre_servicio, excluir_id=id_servicio):
        raise HTTPException(
            status_code=400,
            detail=f"Ya existe otro servicio con el nombre '{datos.nombre_servicio}'.",
        )
    servicio = Servicio(**datos.model_dump())
    repo.actualizar(id_servicio, servicio)
    return repo.obtener_por_id(id_servicio)


@router.delete("/{id_servicio}", dependencies=[Depends(administrador_actual)])
def eliminar_servicio(id_servicio: int):
    """Elimina un servicio. 404 si no existe, 400 si ya se usó en reservas."""
    if repo.obtener_por_id(id_servicio) is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe el servicio con id {id_servicio}.",
        )
    if repo.tiene_uso_en_reservas(id_servicio):
        raise HTTPException(
            status_code=400,
            detail="No se puede eliminar el servicio porque ya está "
                   "agregado a una o más reservas.",
        )
    repo.eliminar(id_servicio)
    return {"mensaje": f"Servicio {id_servicio} eliminado correctamente."}
