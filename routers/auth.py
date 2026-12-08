"""Endpoints REST de registro, emisión de JWT e identidad autenticada."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from esquemas import CambioPassword, CredencialesUsuario, RegistroHuesped
from repositorios.usuario_repository import UsuarioRepository
from seguridad import (
    TOKEN_MINUTOS,
    crear_token_acceso,
    crear_token_cambio_password,
    hashear_password,
    usuario_cambio_password,
    usuario_actual,
    verificar_password,
)

router = APIRouter(prefix="/auth", tags=["Autenticación"])
repo = UsuarioRepository()


def _respuesta_autenticacion(usuario: dict) -> dict:
    return {
        "access_token": crear_token_acceso(usuario),
        "token_type": "bearer",
        "expires_in": TOKEN_MINUTOS * 60,
        "requiere_cambiar_password": False,
        "usuario": {
            "id_usuario": usuario["id_usuario"],
            "nombre": usuario["nombre"],
            "email": usuario["email"],
            "rol": usuario["rol"],
            "id_huesped": usuario["id_huesped"],
            "debe_cambiar_password": False,
        },
    }


def _respuesta_cambio_obligatorio(usuario: dict) -> dict:
    return {
        "access_token": crear_token_cambio_password(usuario),
        "token_type": "bearer",
        "expires_in": 600,
        "requiere_cambiar_password": True,
        "usuario": {
            "id_usuario": usuario["id_usuario"],
            "nombre": usuario["nombre"],
            "email": usuario["email"],
            "rol": usuario["rol"],
            "debe_cambiar_password": True,
        },
    }


@router.post("/registro", status_code=201)
def registrar(datos: RegistroHuesped):
    try:
        usuario = repo.registrar_cliente(
            datos.model_dump(exclude={"password"}), hashear_password(datos.password)
        )
    except sqlite3.IntegrityError as error:
        raise HTTPException(
            status_code=400,
            detail="El correo o documento ya está asociado a una cuenta.",
        ) from error
    return _respuesta_autenticacion(usuario)


@router.post("/login")
def iniciar_sesion(datos: CredencialesUsuario):
    usuario = repo.obtener_por_email(datos.email)
    if (
        usuario is None
        or usuario["estado"] != "ACTIVO"
        or not verificar_password(datos.password, usuario["password_hash"])
    ):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos.")
    if bool(usuario["debe_cambiar_password"]):
        return _respuesta_cambio_obligatorio(usuario)
    return _respuesta_autenticacion(usuario)


@router.post("/cambiar-password")
def cambiar_password(
    datos: CambioPassword,
    usuario: dict = Depends(usuario_cambio_password),
):
    """Actualiza la contraseña temporal y devuelve un JWT de acceso total."""
    actualizada = repo.actualizar_password(
        usuario["id_usuario"], hashear_password(datos.password_nueva)
    )
    if not actualizada:
        raise HTTPException(status_code=409, detail="La cuenta ya no requiere cambio de clave.")
    return _respuesta_autenticacion(repo.obtener_por_id(usuario["id_usuario"]))


@router.get("/me")
def obtener_usuario_actual(usuario: dict = Depends(usuario_actual)):
    """Devuelve la identidad vinculada al token sin incluir el hash."""
    return {
        "id_usuario": usuario["id_usuario"],
        "nombre": usuario["nombre"],
        "email": usuario["email"],
        "rol": usuario["rol"],
        "estado": usuario["estado"],
        "id_huesped": usuario["id_huesped"],
        "debe_cambiar_password": bool(usuario["debe_cambiar_password"]),
    }


@router.post("/logout")
def cerrar_sesion(usuario: dict = Depends(usuario_actual)):
    """El JWT es stateless; el cliente debe descartar su bearer token."""
    return {"mensaje": "Descarta el token de acceso en el cliente."}