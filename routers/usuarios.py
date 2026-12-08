"""CRUD administrativo de cuentas de empleados y huéspedes."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status

from esquemas import (
    EmpleadoCreadoRespuesta,
    EmpleadoCrear,
    RegistroHuesped,
    UsuarioActualizar,
    UsuarioRespuesta,
    DOMINIO_CORPORATIVO,
    generar_correo_corporativo,
)
from repositorios.usuario_repository import UsuarioRepository
from seguridad import (
    PASSWORDS_TEMPORALES_POR_ROL,
    administrador_actual,
    hashear_password,
    personal_actual,
)

router = APIRouter(prefix="/usuarios", tags=["Usuarios y empleados"])
repo = UsuarioRepository()


@router.get("/", response_model=list[UsuarioRespuesta],
            dependencies=[Depends(administrador_actual)])
def listar_usuarios():
    """Lista cuentas y roles sin exponer hashes de contraseñas."""
    return repo.listar_publico()


@router.post("/empleados", status_code=status.HTTP_201_CREATED,
             response_model=EmpleadoCreadoRespuesta,
             dependencies=[Depends(administrador_actual)])
def crear_empleado(datos: EmpleadoCrear):
    """Crea cuentas internas únicamente con rol administrativo o recepción.

    El correo se genera a partir del nombre y la contraseña temporal se
    asigna automáticamente según el rol (ver seguridad.PASSWORDS_TEMPORALES_POR_ROL).
    """
    email = (datos.email or generar_correo_corporativo(datos.nombre)).strip().lower()
    if not email.endswith(DOMINIO_CORPORATIVO):
        raise HTTPException(status_code=400, detail="El correo del empleado debe ser corporativo.")
    password_temporal = PASSWORDS_TEMPORALES_POR_ROL[datos.rol]
    try:
        usuario = repo.crear_empleado(
            datos.nombre,
            email,
            hashear_password(password_temporal),
            datos.rol,
        )
    except sqlite3.IntegrityError as error:
        raise HTTPException(status_code=400, detail="Ese correo ya está registrado.") from error
    respuesta = {campo: usuario[campo] for campo in UsuarioRespuesta.model_fields}
    respuesta["password_temporal"] = password_temporal
    return respuesta


@router.post("/turistas", status_code=status.HTTP_201_CREATED,
             response_model=UsuarioRespuesta,
             dependencies=[Depends(personal_actual)])
def registrar_turista(datos: RegistroHuesped):
    """Permite a recepción registrar un cliente con rol turista fijo."""
    try:
        usuario = repo.registrar_cliente(
            datos.model_dump(exclude={"password"}), hashear_password(datos.password)
        )
    except sqlite3.IntegrityError as error:
        raise HTTPException(status_code=400, detail="Ese correo ya está registrado.") from error
    return {campo: usuario[campo] for campo in UsuarioRespuesta.model_fields}


@router.get("/{id_usuario}", response_model=UsuarioRespuesta,
            dependencies=[Depends(administrador_actual)])
def obtener_usuario(id_usuario: int):
    """Obtiene una cuenta; nunca devuelve su hash."""
    usuario = repo.obtener_por_id(id_usuario)
    if usuario is None:
        raise HTTPException(status_code=404, detail="No existe esa cuenta.")
    return {campo: usuario[campo] for campo in UsuarioRespuesta.model_fields}


@router.put("/{id_usuario}", response_model=UsuarioRespuesta,
           dependencies=[Depends(administrador_actual)])
def actualizar_usuario(id_usuario: int, datos: UsuarioActualizar):
    """Cambia el rol/estado y protege la última cuenta administradora activa."""
    actual = repo.obtener_por_id(id_usuario)
    if actual is None:
        raise HTTPException(status_code=404, detail="No existe esa cuenta.")
    se_desactiva_admin = (
        actual["rol"] == "administrador"
        and actual["estado"] == "ACTIVO"
        and (datos.rol != "administrador" or datos.estado != "ACTIVO")
    )
    if se_desactiva_admin and repo.administradores_activos() <= 1:
        raise HTTPException(
            status_code=400,
            detail="No se puede desactivar o cambiar el último administrador activo.",
        )
    repo.actualizar_rol_estado(id_usuario, datos.rol, datos.estado)
    actualizado = repo.obtener_por_id(id_usuario)
    return {campo: actualizado[campo] for campo in UsuarioRespuesta.model_fields}


@router.delete("/{id_usuario}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(administrador_actual)])
def eliminar_usuario(id_usuario: int):
    """Elimina una cuenta y evita dejar el sistema sin administrador activo."""
    usuario = repo.obtener_por_id(id_usuario)
    if usuario is None:
        raise HTTPException(status_code=404, detail="No existe esa cuenta.")
    if usuario["rol"] == "administrador" and usuario["estado"] == "ACTIVO":
        if repo.administradores_activos() <= 1:
            raise HTTPException(
                status_code=400,
                detail="No se puede eliminar el último administrador activo.",
            )
    repo.eliminar(id_usuario)
