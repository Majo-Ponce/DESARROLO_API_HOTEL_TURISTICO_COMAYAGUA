"""Router de habitaciones: endpoints del CRUD (capa de controladores).

Códigos HTTP usados :
  200 - consulta, actualización o eliminación exitosa
  201 - creación exitosa
  400 - datos inválidos o regla de negocio violada
  404 - la habitación no existe
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query

from esquemas import HabitacionCrear, HabitacionRespuesta
from modelos.habitacion import Habitacion
from repositorios.habitacion_repository import HabitacionRepository
from repositorios.reserva_repository import ReservaRepository
from seguridad import administrador_actual

router = APIRouter(prefix="/habitaciones", tags=["Habitaciones"])
repo = HabitacionRepository()
repo_reservas = ReservaRepository()


@router.get("/", response_model=list[HabitacionRespuesta])
def listar_habitaciones():
    """Lista todas las habitaciones del hotel."""
    return repo.listar()


@router.get("/tipos")
def listar_tipos_de_habitacion():
    """Resumen por tipo de habitación: cantidad, disponibilidad y tarifas."""
    return repo.resumen_por_tipo()


@router.get("/disponibilidad")
def disponibilidad_por_fecha(fecha: date | None = None):
    """Estado de cada habitación en una fecha (hoy por defecto).

    `situacion` es MANTENIMIENTO, RESERVADA (tiene una reserva activa esa
    noche) u OCUPADA/DISPONIBLE según el estado operativo de la habitación.
    """
    dia = fecha or date.today()
    siguiente = date.fromordinal(dia.toordinal() + 1)
    resultado = []
    for habitacion in repo.listar():
        if habitacion["estado"] == "MANTENIMIENTO":
            situacion = "MANTENIMIENTO"
        elif repo_reservas.hay_traslape(
            habitacion["id_habitacion"], dia.isoformat(), siguiente.isoformat()
        ):
            situacion = "RESERVADA"
        else:
            situacion = habitacion["estado"]
        resultado.append({"id_habitacion": habitacion["id_habitacion"],
                          "situacion": situacion})
    return resultado


@router.get("/tipos-disponibles")
def listar_tipos_disponibles(
    entrada: date,
    salida: date,
    adultos: int = Query(default=1, ge=1, le=10),
    ninos: int = Query(default=0, ge=0, le=10),
):
    """Devuelve disponibilidad agregada por tipo, sin publicar números de cuarto."""
    if salida <= entrada:
        raise HTTPException(
            status_code=400,
            detail="La fecha de salida debe ser posterior a la fecha de entrada.",
        )

    ocupantes = adultos + ninos
    disponibles = [
        habitacion for habitacion in repo.listar()
        if habitacion["estado"] == "DISPONIBLE"
        and habitacion["capacidad"] >= ocupantes
        and not repo_reservas.hay_traslape(
            habitacion["id_habitacion"], entrada.isoformat(), salida.isoformat()
        )
    ]
    agrupadas: dict[str, list[dict]] = {}
    for habitacion in disponibles:
        agrupadas.setdefault(habitacion["tipo"], []).append(habitacion)

    return [
        {
            "tipo": tipo,
            "disponibles": len(habitaciones),
            "precio_minimo": min(item["precio_noche"] for item in habitaciones),
            "precio_maximo": max(item["precio_noche"] for item in habitaciones),
            "capacidad_minima": min(item["capacidad"] for item in habitaciones),
            "capacidad_maxima": max(item["capacidad"] for item in habitaciones),
        }
        for tipo, habitaciones in sorted(agrupadas.items())
    ]


@router.get("/disponibles")
def listar_habitaciones_disponibles(entrada: date, salida: date):
    """Busca habitaciones libres en el rango solicitado, sin traslapes."""
    if salida <= entrada:
        raise HTTPException(
            status_code=400,
            detail="La fecha de salida debe ser posterior a la fecha de entrada.",
        )

    # Se consideran tanto el estado operativo como las reservas activas.
    return [
        habitacion for habitacion in repo.listar()
        if habitacion["estado"] == "DISPONIBLE"
        and not repo_reservas.hay_traslape(
            habitacion["id_habitacion"], entrada.isoformat(), salida.isoformat()
        )
    ]


@router.get("/{id_habitacion}", response_model=HabitacionRespuesta)
def obtener_habitacion(id_habitacion: int):
    """Devuelve una habitación por su id. 404 si no existe."""
    habitacion = repo.obtener_por_id(id_habitacion)
    if habitacion is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe la habitación con id {id_habitacion}.",
        )
    return habitacion


@router.post("/", status_code=201, response_model=HabitacionRespuesta,
             dependencies=[Depends(administrador_actual)])
def crear_habitacion(datos: HabitacionCrear):
    """Crea una habitación. 400 si el número ya está registrado."""
    if repo.existe_numero(datos.numero_habitacion):
        raise HTTPException(
            status_code=400,
            detail=f"Ya existe una habitación con el número "
                   f"'{datos.numero_habitacion}'.",
        )
    habitacion = Habitacion(**datos.model_dump())
    nuevo_id = repo.crear(habitacion)
    return repo.obtener_por_id(nuevo_id)


@router.put("/{id_habitacion}", response_model=HabitacionRespuesta,
            dependencies=[Depends(administrador_actual)])
def actualizar_habitacion(id_habitacion: int, datos: HabitacionCrear):
    """Actualiza una habitación. 404 si no existe, 400 si el número se repite."""
    if repo.obtener_por_id(id_habitacion) is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe la habitación con id {id_habitacion}.",
        )
    if repo.existe_numero(datos.numero_habitacion, excluir_id=id_habitacion):
        raise HTTPException(
            status_code=400,
            detail=f"Ya existe otra habitación con el número "
                   f"'{datos.numero_habitacion}'.",
        )
    ocupantes = repo.mayor_ocupacion_activa(id_habitacion)
    if datos.capacidad < ocupantes:
        raise HTTPException(
            status_code=400,
            detail=f"No se puede reducir la capacidad a {datos.capacidad}: "
                   f"hay una reserva activa para {ocupantes} persona(s).",
        )
    habitacion = Habitacion(**datos.model_dump())
    repo.actualizar(id_habitacion, habitacion)
    return repo.obtener_por_id(id_habitacion)


@router.delete("/{id_habitacion}", dependencies=[Depends(administrador_actual)])
def eliminar_habitacion(id_habitacion: int):
    """Elimina una habitación. 404 si no existe, 400 si tiene reservas."""
    if repo.obtener_por_id(id_habitacion) is None:
        raise HTTPException(
            status_code=404,
            detail=f"No existe la habitación con id {id_habitacion}.",
        )
    if repo.tiene_reservas(id_habitacion):
        raise HTTPException(
            status_code=400,
            detail="No se puede eliminar la habitación porque tiene "
                   "reservas asociadas.",
        )
    repo.eliminar(id_habitacion)
    return {"mensaje": f"Habitación {id_habitacion} eliminada correctamente."}
