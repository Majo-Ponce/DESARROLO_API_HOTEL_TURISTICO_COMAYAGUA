"""Punto de entrada de la API REST del Hotel Real de Nueva Valladolid."""
from contextlib import asynccontextmanager
import os
from pathlib import Path
import threading

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from database import (
    inicializar_esquema_autenticacion,
    inicializar_esquema_turismo,
    respaldar_base_datos,
)
from repositorios.usuario_repository import UsuarioRepository
from routers import auth, configuracion, contacto, habitaciones, huespedes, pagos, personal, reportes, reservas, servicios, usuarios
from seguridad import (
    PASSWORDS_TEMPORALES_POR_ROL,
    PASSWORD_TEMPORAL_INICIAL,
    hashear_password,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Migra cuentas y crea el primer administrador con clave temporal."""
    inicializar_esquema_autenticacion()
    inicializar_esquema_turismo()
    # El respaldo corre en un hilo aparte para no retrasar el arranque.
    threading.Thread(target=respaldar_base_datos, daemon=True).start()
    admin_email = os.getenv(
        "HOTEL_ADMIN_EMAIL", "admin@hotelrealnuevavalladolid.com"
    ).strip().lower()
    admin_password = os.getenv("HOTEL_ADMIN_PASSWORD", PASSWORD_TEMPORAL_INICIAL)
    if not admin_email or not admin_password:
        raise RuntimeError("El correo y la contraseña inicial del administrador son obligatorios.")
    usuarios_repo = UsuarioRepository()
    password_hash_temporal = hashear_password(admin_password)
    if usuarios_repo.total_usuarios() == 0:
        usuarios_repo.crear_administrador_inicial(
            "Administrador", admin_email, password_hash_temporal
        )
    elif "HOTEL_ADMIN_EMAIL" in os.environ or "HOTEL_ADMIN_PASSWORD" in os.environ:
        if "HOTEL_ADMIN_EMAIL" not in os.environ or "HOTEL_ADMIN_PASSWORD" not in os.environ:
            raise RuntimeError("Configura HOTEL_ADMIN_EMAIL y HOTEL_ADMIN_PASSWORD juntos.")
        if len(admin_password) < 12:
            raise RuntimeError("HOTEL_ADMIN_PASSWORD debe tener al menos 12 caracteres.")
        usuarios_repo.configurar_administrador(
            admin_email, password_hash_temporal
        )
    usuarios_repo.restablecer_hashes_marcador_admin(password_hash_temporal)
    email_recepcion = os.getenv(
        "HOTEL_RECEPTION_EMAIL", "recepcionista@hotelvalladolid.com.hn"
    ).strip().lower()
    try:
        usuarios_repo.crear_recepcionista_inicial(
            "Recepcionista", email_recepcion,
            hashear_password(PASSWORDS_TEMPORALES_POR_ROL["recepcionista"]),
        )
    except ValueError as error:
        raise RuntimeError(str(error)) from error
    yield


app = FastAPI(
    title="API REST Hotel Real de Nueva Valladolid",
    description=(
        "API de reservas y servicios turísticos del Hotel Real de Nueva "
        "Valladolid (Comayagua, Honduras), con JWT y control de acceso "
        "basado en roles."
    ),
    version="2.1.0",
    lifespan=lifespan,
)

DIRECTORIO_FRONTEND = Path(__file__).resolve().parent / "frontend"
# Se crea sola si falta, así logo-hotel.png y hero-hotel.jpg siempre tienen
# dónde alojarse sin pasos manuales (mkdir -p).
(DIRECTORIO_FRONTEND / "static" / "img").mkdir(parents=True, exist_ok=True)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origen.strip()
        for origen in os.getenv(
            "CORS_ALLOW_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5500",
        ).split(",")
        if origen.strip()
    ],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def evitar_cache_desarrollo(request: Request, call_next):
    """Evita servir pantallas y respuestas API antiguas durante el desarrollo."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.exception_handler(RequestValidationError)
async def manejar_errores_de_validacion(
    request: Request, exc: RequestValidationError
):
    """Normaliza errores de validación como respuestas JSON HTTP 400."""
    errores = [
        {
            "campo": " -> ".join(str(p) for p in error["loc"] if p != "body"),
            "detalle": error["msg"],
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=400,
        content={"mensaje": "Datos inválidos en la solicitud.", "errores": errores},
    )


app.include_router(auth.router)
app.include_router(contacto.router)
app.include_router(habitaciones.router)
app.include_router(reservas.router)
app.include_router(usuarios.router)
app.include_router(reportes.router)
app.include_router(servicios.router)
app.include_router(pagos.router)
app.include_router(huespedes.router)
app.include_router(personal.router)
app.include_router(configuracion.router)

# El catch-all queda al final para que las rutas REST tengan prioridad.
app.mount(
    "/",
    StaticFiles(directory=DIRECTORIO_FRONTEND, html=True),
    name="frontend",
)
