"""Hash de contraseñas, JWT bearer y autorización RBAC."""
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
import secrets

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from repositorios.usuario_repository import UsuarioRepository

repo_usuarios = UsuarioRepository()
ITERACIONES_HASH = 600_000
TOKEN_MINUTOS = 30
TOKEN_CAMBIO_MINUTOS = 10
PASSWORD_TEMPORAL_INICIAL = os.getenv("HOTEL_TEMPORARY_PASSWORD", "Admin12345!")
# Contraseña temporal asignada automáticamente al crear personal, según su rol.
PASSWORDS_TEMPORALES_POR_ROL = {
    "administrador": "Password.admin",
    "recepcionista": "Password.recepcionista",
}
CLAVE_JWT = os.getenv("JWT_SECRET_KEY", "")
if CLAVE_JWT and len(CLAVE_JWT.encode("utf-8")) < 32:
    raise RuntimeError("JWT_SECRET_KEY debe tener al menos 32 bytes.")
CLAVE_JWT = CLAVE_JWT or secrets.token_urlsafe(48)
ALG_JWT = "HS256"
ROLES_VALIDOS = {"administrador", "recepcionista", "turista"}
bearer = HTTPBearer(auto_error=False)


def hashear_password(password: str) -> str:
    """Genera un hash PBKDF2 con sal aleatoria, nunca almacena texto plano."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, ITERACIONES_HASH
    )
    return "pbkdf2_sha256${}${}${}".format(
        ITERACIONES_HASH,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def verificar_password(password: str, password_hash: str) -> bool:
    """Compara de forma constante una contraseña con su hash almacenado."""
    try:
        algoritmo, iteraciones, salt, esperado = password_hash.split("$", 3)
        if algoritmo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"),
            base64.urlsafe_b64decode(salt), int(iteraciones),
        )
        return hmac.compare_digest(
            digest, base64.urlsafe_b64decode(esperado)
        )
    except (ValueError, TypeError):
        return False


def crear_token_acceso(usuario: dict) -> str:
    """Emite un JWT corto con ID y rol actuales de la cuenta."""
    ahora = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(usuario["id_usuario"]),
            "role": usuario["rol"],
            "purpose": "access",
            "iat": ahora,
            "exp": ahora + timedelta(minutes=TOKEN_MINUTOS),
            "jti": secrets.token_urlsafe(16),
        },
        CLAVE_JWT,
        algorithm=ALG_JWT,
    )


def crear_token_cambio_password(usuario: dict) -> str:
    """Emite token limitado que no habilita ninguna ruta de acceso general."""
    ahora = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(usuario["id_usuario"]),
            "role": usuario["rol"],
            "purpose": "password_change",
            "iat": ahora,
            "exp": ahora + timedelta(minutes=TOKEN_CAMBIO_MINUTOS),
            "jti": secrets.token_urlsafe(16),
        },
        CLAVE_JWT,
        algorithm=ALG_JWT,
    )


def _decodificar_bearer(
    credenciales: HTTPAuthorizationCredentials | None,
) -> dict:
    error_token = HTTPException(
        status_code=401,
        detail="Token de acceso requerido o inválido.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credenciales is None or credenciales.scheme.lower() != "bearer":
        raise error_token
    try:
        return jwt.decode(
            credenciales.credentials,
            CLAVE_JWT,
            algorithms=[ALG_JWT],
            options={"require": ["sub", "role", "purpose", "iat", "exp"]},
        )
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise error_token


def usuario_actual(
    credenciales: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict:
    """Valida JWT de acceso y comprueba rol, estado y contraseña actual."""
    claims = _decodificar_bearer(credenciales)
    if claims.get("purpose") != "access":
        raise HTTPException(status_code=401, detail="El token no habilita acceso general.")
    try:
        id_usuario = int(claims["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Token de acceso inválido.")
    usuario = repo_usuarios.obtener_por_id(id_usuario)
    if (
        usuario is None
        or usuario["estado"] != "ACTIVO"
        or usuario["rol"] not in ROLES_VALIDOS
        or claims.get("role") != usuario["rol"]
        or bool(usuario["debe_cambiar_password"])
    ):
        raise HTTPException(status_code=401, detail="Token inválido o cambio de clave pendiente.")
    return usuario


def usuario_cambio_password(
    credenciales: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict:
    """Valida el token temporal solo si la cuenta sigue pendiente de cambio."""
    claims = _decodificar_bearer(credenciales)
    if claims.get("purpose") != "password_change":
        raise HTTPException(status_code=401, detail="Token de cambio de clave inválido.")
    try:
        id_usuario = int(claims["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Token de cambio de clave inválido.")
    usuario = repo_usuarios.obtener_por_id(id_usuario)
    if (
        usuario is None
        or usuario["estado"] != "ACTIVO"
        or not bool(usuario["debe_cambiar_password"])
        or claims.get("role") != usuario["rol"]
    ):
        raise HTTPException(status_code=401, detail="No hay un cambio de clave pendiente.")
    return usuario


def requiere_roles(*roles: str):
    """Crea una dependencia que permite solo los roles indicados."""
    if not roles or not set(roles).issubset(ROLES_VALIDOS):
        raise ValueError("La política RBAC contiene un rol desconocido.")

    def validar_rol(usuario: dict = Depends(usuario_actual)) -> dict:
        if usuario["rol"] not in roles:
            raise HTTPException(
                status_code=403,
                detail="Tu rol no tiene permiso para esta operación.",
            )
        return usuario

    return validar_rol


administrador_actual = requiere_roles("administrador")
personal_actual = requiere_roles("administrador", "recepcionista")
turista_actual = requiere_roles("turista")


def obtener_password_temporal_por_rol(rol: str) -> str:
    """Retorna la contraseña temporal estricta según el rol del empleado."""
    rol_limpio = rol.strip().lower()
    if rol_limpio in ["admin", "administrador"]:
        return "Password.admin"
    elif rol_limpio == "recepcionista":
        return "Password.recepcionista"
    return "Password.temporal123"