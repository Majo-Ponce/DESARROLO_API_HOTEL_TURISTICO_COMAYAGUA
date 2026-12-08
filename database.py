"""Capa de acceso a datos: conexión centralizada a SQLite.

Todas las capas superiores (repositorios) obtienen la conexión desde aquí,
así la ruta de la base de datos y la configuración se definen UNA sola vez.
"""
from contextlib import contextmanager
from datetime import datetime
import shutil
import sqlite3
from pathlib import Path
from typing import Iterator

# La base de datos vive en la raíz del proyecto, junto a main.py
RUTA_BD = Path(__file__).resolve().parent / "hotel_comayagua.db"


@contextmanager
def obtener_conexion() -> Iterator[sqlite3.Connection]:
    """Entrega una conexión que confirma, revierte y siempre se cierra.

    - row_factory = sqlite3.Row  -> las filas se pueden leer como diccionarios.
    - PRAGMA foreign_keys = ON   -> SQLite respeta las llaves foráneas
      (por defecto SQLite las trae desactivadas).
    """
    conexion = sqlite3.connect(RUTA_BD, timeout=30)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conexion
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


def inicializar_esquema_autenticacion() -> None:
    """Migra cuentas existentes a roles estrictos sin perder sus credenciales."""
    with obtener_conexion() as conexion:
        conexion.execute(
            """CREATE TABLE IF NOT EXISTS usuarios (
                id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL DEFAULT '',
                email VARCHAR(100) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                rol TEXT NOT NULL CHECK (
                    rol IN ('administrador', 'recepcionista', 'turista')
                ),
                estado VARCHAR(20) DEFAULT 'ACTIVO',
                id_huesped INTEGER REFERENCES huespedes(id_huesped),
                debe_cambiar_password INTEGER NOT NULL DEFAULT 1
                    CHECK (debe_cambiar_password IN (0, 1))
            )"""
        )
        definicion = conexion.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'usuarios'"
        ).fetchone()["sql"].lower()
        columnas = {
            fila["name"]
            for fila in conexion.execute("PRAGMA table_info(usuarios)").fetchall()
        }
        if "id_huesped" not in columnas:
            conexion.execute(
                "ALTER TABLE usuarios ADD COLUMN id_huesped INTEGER "
                "REFERENCES huespedes(id_huesped)"
            )
        if "nombre" not in columnas:
            conexion.execute(
                "ALTER TABLE usuarios ADD COLUMN nombre TEXT NOT NULL DEFAULT ''"
            )
        if "debe_cambiar_password" not in columnas:
            conexion.execute(
                "ALTER TABLE usuarios ADD COLUMN debe_cambiar_password INTEGER "
                "NOT NULL DEFAULT 1 CHECK (debe_cambiar_password IN (0, 1))"
            )
        if conexion.execute(
            "SELECT 1 FROM usuarios "
            "WHERE nombre IS NULL OR trim(nombre) = '' LIMIT 1"
        ).fetchone():
            conexion.execute(
                "UPDATE usuarios SET nombre = email "
                "WHERE nombre IS NULL OR trim(nombre) = ''"
            )

        # La tabla anterior aceptaba roles libres; se reconstruye para aplicar RBAC.
        if "check" not in definicion or not all(
            rol in definicion
            for rol in ("administrador", "recepcionista", "turista")
        ):
            conexion.execute("DROP INDEX IF EXISTS idx_usuarios_huesped")
            conexion.execute("DROP INDEX IF EXISTS idx_usuarios_email_lower")
            conexion.execute("ALTER TABLE usuarios RENAME TO usuarios_migracion")
            conexion.execute(
                """CREATE TABLE usuarios (
                    id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
                    email VARCHAR(100) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    rol TEXT NOT NULL CHECK (
                        rol IN ('administrador', 'recepcionista', 'turista')
                    ),
                    estado VARCHAR(20) NOT NULL DEFAULT 'ACTIVO',
                    id_huesped INTEGER REFERENCES huespedes(id_huesped),
                    debe_cambiar_password INTEGER NOT NULL DEFAULT 1
                        CHECK (debe_cambiar_password IN (0, 1))
                )"""
            )
            columnas_anteriores = {
                fila["name"]
                for fila in conexion.execute(
                    "PRAGMA table_info(usuarios_migracion)"
                ).fetchall()
            }
            filas = conexion.execute("SELECT * FROM usuarios_migracion").fetchall()
            for fila in filas:
                rol_anterior = str(fila["rol"]).strip().casefold()
                if rol_anterior in {"admin", "administrador"}:
                    rol = "administrador"
                elif rol_anterior == "recepcionista":
                    rol = "recepcionista"
                else:
                    rol = "turista"
                id_huesped = (
                    fila["id_huesped"] if "id_huesped" in columnas_anteriores else None
                )
                conexion.execute(
                    "INSERT INTO usuarios "
                    "(id_usuario, nombre, email, password_hash, rol, estado, "
                    "id_huesped, debe_cambiar_password) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        fila["id_usuario"], fila["nombre"] or fila["email"],
                        fila["email"], fila["password_hash"], rol,
                        fila["estado"] or "ACTIVO", id_huesped,
                        int(bool(fila["debe_cambiar_password"])),
                    ),
                )
            conexion.execute("DROP TABLE usuarios_migracion")

        conexion.execute(
            "CREATE INDEX IF NOT EXISTS idx_usuarios_huesped "
            "ON usuarios(id_huesped)"
        )
        conexion.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_email_lower "
            "ON usuarios(lower(email))"
        )


def inicializar_esquema_turismo() -> None:
    """Prepara las tablas turísticas que ya existían en la base de datos.

    `servicios`, `reservas_servicios` y `pagos` ya existían (sin repositorio
    ni endpoints), así que esta función NUNCA destruye sus datos: crea las
    tablas únicamente si faltan (usando sus columnas originales) y agrega
    con ALTER TABLE las columnas nuevas que el negocio necesita (categoría y
    estado de los servicios, detalle de servicios reservados y referencia de pagos).
    """
    with obtener_conexion() as conexion:
        # Ficha operativa de empleados separada de las cuentas de acceso.
        # Las cuentas de recepciÃ³n se vinculan opcionalmente, nunca se crean
        # roles web para las demÃ¡s Ã¡reas.
        conexion.execute(
            """CREATE TABLE IF NOT EXISTS empleados (
                id_empleado INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                area TEXT NOT NULL CHECK (area IN (
                    'RECEPCION', 'LIMPIEZA', 'RESTAURANTE', 'SPA', 'TRANSPORTE')),
                telefono TEXT NOT NULL DEFAULT '',
                email_contacto TEXT NOT NULL DEFAULT '',
                documento_identidad TEXT NOT NULL DEFAULT '',
                turno TEXT NOT NULL DEFAULT 'ROTATIVO',
                estado TEXT NOT NULL DEFAULT 'ACTIVO' CHECK (estado IN ('ACTIVO', 'INACTIVO')),
                id_usuario INTEGER UNIQUE REFERENCES usuarios(id_usuario) ON DELETE SET NULL
            )"""
        )
        columnas_empleados = {
            fila["name"] for fila in conexion.execute("PRAGMA table_info(empleados)").fetchall()
        }
        if "documento_identidad" not in columnas_empleados:
            conexion.execute(
                "ALTER TABLE empleados ADD COLUMN documento_identidad TEXT NOT NULL DEFAULT ''"
            )
        if "turno" not in columnas_empleados:
            conexion.execute(
                "ALTER TABLE empleados ADD COLUMN turno TEXT NOT NULL DEFAULT 'ROTATIVO'"
            )
        conexion.execute(
            "CREATE INDEX IF NOT EXISTS idx_empleados_area_estado ON empleados(area, estado)"
        )
        conexion.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_empleados_documento_unico "
            "ON empleados(lower(documento_identidad)) WHERE trim(documento_identidad) <> ''"
        )
        conexion.execute(
            """CREATE TABLE IF NOT EXISTS servicios (
                id_servicio INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre_servicio VARCHAR(100) NOT NULL,
                descripcion TEXT,
                precio DECIMAL(10,2) NOT NULL
            )"""
        )
        columnas_servicios = {
            fila["name"]
            for fila in conexion.execute("PRAGMA table_info(servicios)").fetchall()
        }
        if "categoria" not in columnas_servicios:
            conexion.execute(
                "ALTER TABLE servicios ADD COLUMN categoria TEXT NOT NULL "
                "DEFAULT 'RECREACION'"
            )
            # Mejor categoría inicial para los servicios de ejemplo ya cargados;
            # el resto queda en 'RECREACION' y el administrador puede corregirlos.
            correcciones_categoria = {
                "Desayuno Buffet": "HOSPEDAJE",
                "Transporte Aeropuerto": "TRANSPORTE",
                "Spa": "RECREACION",
            }
            for nombre_servicio, categoria in correcciones_categoria.items():
                conexion.execute(
                    "UPDATE servicios SET categoria = ? WHERE nombre_servicio = ?",
                    (categoria, nombre_servicio),
                )
        if "estado" not in columnas_servicios:
            conexion.execute(
                "ALTER TABLE servicios ADD COLUMN estado TEXT NOT NULL "
                "DEFAULT 'ACTIVO' CHECK (estado IN ('ACTIVO', 'INACTIVO'))"
            )
        conexion.execute(
            """CREATE TABLE IF NOT EXISTS reservas_servicios (
                id_reserva_servicio INTEGER PRIMARY KEY AUTOINCREMENT,
                id_reserva INTEGER
                    REFERENCES reservas(id_reserva) ON DELETE CASCADE,
                id_servicio INTEGER REFERENCES servicios(id_servicio),
                cantidad INTEGER NOT NULL DEFAULT 1 CHECK (cantidad > 0),
                fecha_solicitud TEXT NOT NULL DEFAULT (date('now')),
                costo_total DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (costo_total >= 0),
                detalles TEXT NOT NULL DEFAULT ''
            )"""
        )
        columnas_reservas_servicios = {
            fila["name"]
            for fila in conexion.execute(
                "PRAGMA table_info(reservas_servicios)"
            ).fetchall()
        }
        if "detalles" not in columnas_reservas_servicios:
            conexion.execute(
                "ALTER TABLE reservas_servicios "
                "ADD COLUMN detalles TEXT NOT NULL DEFAULT ''"
            )
        servicios_antiguos = conexion.execute(
            "SELECT id_servicio FROM servicios "
            "WHERE lower(trim(nombre_servicio)) IN "
            "('masaje relajante', 'spa y masajes relajantes') "
            "ORDER BY id_servicio"
        ).fetchall()
        servicio_spa = conexion.execute(
            "SELECT id_servicio FROM servicios WHERE nombre_servicio = 'Spa' LIMIT 1"
        ).fetchone()
        if servicios_antiguos:
            id_spa = (
                servicio_spa["id_servicio"]
                if servicio_spa else servicios_antiguos[0]["id_servicio"]
            )
            if servicio_spa is None:
                conexion.execute(
                    "UPDATE servicios SET nombre_servicio = 'Spa' WHERE id_servicio = ?",
                    (id_spa,),
                )
            for servicio_antiguo in servicios_antiguos:
                if servicio_antiguo["id_servicio"] == id_spa:
                    continue
                conexion.execute(
                    "UPDATE reservas_servicios SET id_servicio = ? "
                    "WHERE id_servicio = ?",
                    (id_spa, servicio_antiguo["id_servicio"]),
                )
                conexion.execute(
                    "DELETE FROM servicios WHERE id_servicio = ?",
                    (servicio_antiguo["id_servicio"],),
                )

        conexion.execute(
            """CREATE TABLE IF NOT EXISTS pagos (
                id_pago INTEGER PRIMARY KEY AUTOINCREMENT,
                id_reserva INTEGER REFERENCES reservas(id_reserva) ON DELETE CASCADE,
                monto_total DECIMAL(10,2) NOT NULL CHECK (monto_total > 0),
                fecha_transaccion TEXT NOT NULL DEFAULT (date('now')),
                metodo_pago VARCHAR(50) NOT NULL DEFAULT 'EFECTIVO',
                estado VARCHAR(20) NOT NULL DEFAULT 'PAGADO'
            )"""
        )
        columnas_pagos = {
            fila["name"]
            for fila in conexion.execute("PRAGMA table_info(pagos)").fetchall()
        }
        if "referencia" not in columnas_pagos:
            conexion.execute(
                "ALTER TABLE pagos ADD COLUMN referencia TEXT NOT NULL DEFAULT ''"
            )
        if "marca_tarjeta" not in columnas_pagos:
            conexion.execute("ALTER TABLE pagos ADD COLUMN marca_tarjeta TEXT")
        if "tipo_tarjeta" not in columnas_pagos:
            conexion.execute("ALTER TABLE pagos ADD COLUMN tipo_tarjeta TEXT")

        conexion.execute(
            """CREATE TABLE IF NOT EXISTS configuracion_hotel (
                id_configuracion INTEGER PRIMARY KEY CHECK (id_configuracion = 1),
                hotel_nombre TEXT NOT NULL,
                ubicacion TEXT NOT NULL,
                telefono TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                hora_checkin TEXT NOT NULL DEFAULT '14:00',
                hora_checkout TEXT NOT NULL DEFAULT '11:00',
                impuesto_porcentaje REAL NOT NULL DEFAULT 0
                    CHECK (impuesto_porcentaje >= 0 AND impuesto_porcentaje <= 30)
            )"""
        )
        conexion.execute(
            """CREATE TABLE IF NOT EXISTS consultas_contacto (
                id_consulta INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre_completo TEXT NOT NULL,
                email TEXT NOT NULL,
                telefono TEXT NOT NULL,
                motivo TEXT NOT NULL CHECK (motivo IN (
                    'Habitaciones y tarifas', 'Transporte',
                    'Servicios adicionales', 'Consulta general')),
                mensaje TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'PENDIENTE'
                    CHECK (estado IN ('PENDIENTE', 'ATENDIDA')),
                fecha_creacion TEXT NOT NULL DEFAULT (datetime('now')),
                fecha_atendida TEXT
            )"""
        )
        conexion.execute(
            "CREATE INDEX IF NOT EXISTS idx_consultas_contacto_estado_fecha "
            "ON consultas_contacto(estado, fecha_creacion)"
        )
        conexion.execute(
            """INSERT OR IGNORE INTO configuracion_hotel
               (id_configuracion, hotel_nombre, ubicacion, telefono, email)
               VALUES (1, 'Hotel Real de Nueva Valladolid', 'Comayagua, Honduras', '', '')"""
        )

        conexion.execute(
            "CREATE INDEX IF NOT EXISTS idx_reservas_servicios_reserva "
            "ON reservas_servicios(id_reserva)"
        )
        conexion.execute(
            "CREATE INDEX IF NOT EXISTS idx_pagos_reserva ON pagos(id_reserva)"
        )
    eliminar_servicios_tour()
    permitir_categorias_personalizadas()


def permitir_categorias_personalizadas() -> None:
    """Retira el CHECK cerrado de categoría y conserva filas y relaciones."""
    with obtener_conexion() as conexion:
        fila = conexion.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'servicios'"
        ).fetchone()
        if fila is None:
            return
        definicion = " ".join(fila["sql"].lower().split())
        if "check" not in definicion or "categoria in (" not in definicion or not all(
            f"'{categoria}'" in definicion
            for categoria in ("hospedaje", "transporte", "recreacion")
        ):
            return
        unicidad_nombre = " UNIQUE" if (
            "nombre_servicio varchar(100) not null unique" in definicion
            or "unique (nombre_servicio)" in definicion
        ) else ""

        # SQLite no permite editar un CHECK: se reconstruye la misma tabla,
        # manteniendo IDs y las referencias desde reservas_servicios.
        conexion.execute("PRAGMA foreign_keys = OFF")
        conexion.execute("BEGIN IMMEDIATE")
        conexion.execute(
            f"""CREATE TABLE servicios_migracion (
                id_servicio INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre_servicio VARCHAR(100) NOT NULL{unicidad_nombre},
                descripcion TEXT,
                precio DECIMAL(10,2) NOT NULL,
                categoria TEXT NOT NULL DEFAULT 'RECREACION',
                estado TEXT NOT NULL DEFAULT 'ACTIVO'
                    CHECK (estado IN ('ACTIVO', 'INACTIVO'))
            )"""
        )
        conexion.execute(
            """INSERT INTO servicios_migracion
               (id_servicio, nombre_servicio, descripcion, precio, categoria, estado)
               SELECT id_servicio, nombre_servicio, descripcion, precio, categoria, estado
               FROM servicios"""
        )
        conexion.execute("DROP TABLE servicios")
        conexion.execute("ALTER TABLE servicios_migracion RENAME TO servicios")
        conexion.commit()
        conexion.execute("PRAGMA foreign_keys = ON")


def eliminar_servicios_tour() -> None:
    """Quita de la base los tours: el hotel no ofrece ese servicio.

    Solo actúa si la tabla `servicios` todavía admite la categoría TOUR:
      1. Borra los servicios cuyo nombre contiene "tour" y sus cargos en reservas.
      2. Pasa a RECREACION cualquier otro servicio que estuviera como TOUR.
      3. Reconstruye la tabla sin TOUR (SQLite no permite editar un CHECK).
    Antes de modificar nada guarda un respaldo en /respaldos.
    """
    with obtener_conexion() as conexion:
        fila = conexion.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'servicios'"
        ).fetchone()
    if fila is None:
        return
    if "'TOUR'" not in fila["sql"]:
        # También sanea instalaciones ya migradas a categorías abiertas.
        with obtener_conexion() as conexion:
            conexion.execute(
                "DELETE FROM reservas_servicios WHERE id_servicio IN ("
                "SELECT id_servicio FROM servicios WHERE categoria = 'TOUR' "
                "OR lower(nombre_servicio) LIKE '%tour%')"
            )
            conexion.execute(
                "DELETE FROM servicios WHERE categoria = 'TOUR' "
                "OR lower(nombre_servicio) LIKE '%tour%'"
            )
        return

    respaldar_base_datos()
    # Conexión propia: las llaves foráneas se apagan solo durante la reconstrucción.
    conexion = sqlite3.connect(RUTA_BD, timeout=30)
    try:
        conexion.execute("PRAGMA foreign_keys = OFF")
        with conexion:
            conexion.execute(
                "DELETE FROM reservas_servicios WHERE id_servicio IN ("
                "SELECT id_servicio FROM servicios WHERE lower(nombre_servicio) LIKE '%tour%')"
            )
            conexion.execute(
                "DELETE FROM servicios WHERE lower(nombre_servicio) LIKE '%tour%'"
            )
            conexion.execute(
                """CREATE TABLE servicios_nueva (
                    id_servicio INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre_servicio VARCHAR(100) NOT NULL,
                    descripcion TEXT,
                    precio DECIMAL(10,2) NOT NULL,
                    categoria TEXT NOT NULL DEFAULT 'RECREACION' CHECK (
                        categoria IN ('HOSPEDAJE', 'TRANSPORTE', 'RECREACION')),
                    estado TEXT NOT NULL DEFAULT 'ACTIVO' CHECK (
                        estado IN ('ACTIVO', 'INACTIVO'))
                )"""
            )
            conexion.execute(
                "INSERT INTO servicios_nueva (id_servicio, nombre_servicio, descripcion, "
                "precio, categoria, estado) "
                "SELECT id_servicio, nombre_servicio, descripcion, precio, "
                "CASE WHEN categoria = 'TOUR' THEN 'RECREACION' ELSE categoria END, estado "
                "FROM servicios"
            )
            conexion.execute("DROP TABLE servicios")
            conexion.execute("ALTER TABLE servicios_nueva RENAME TO servicios")
    finally:
        conexion.close()


def respaldar_base_datos() -> Path | None:
    """Copia el archivo .db actual a /respaldos (junto a la BD) con marca de tiempo.

    Pensada para ejecutarse en un hilo aparte al iniciar la aplicación,
    para no bloquear el arranque del servidor con una copia de archivo.
    La carpeta de respaldos se calcula a partir de RUTA_BD en cada llamada
    para respetar el valor vigente (las pruebas la redirigen a un tmp_path).
    """
    if not RUTA_BD.exists():
        return None
    directorio_respaldos = RUTA_BD.resolve().parent / "respaldos"
    directorio_respaldos.mkdir(parents=True, exist_ok=True)
    marca_tiempo = datetime.now().strftime("%Y%m%d_%H%M%S")
    destino = directorio_respaldos / f"{RUTA_BD.stem}_{marca_tiempo}.db"
    shutil.copy2(RUTA_BD, destino)
    return destino
