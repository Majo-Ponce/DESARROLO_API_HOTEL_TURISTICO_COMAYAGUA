-- =====================================================================
-- crear_bd.sql
-- Hotel Real de Nueva Valladolid (Comayagua, Honduras)
-- Recrea las tablas del sistema desde cero, con llaves primarias,
-- llaves foráneas, NOT NULL, UNIQUE y CHECK, e inserta datos de prueba.
--
-- Uso:
--   sqlite3 hotel_comayagua.db < crear_bd.sql
-- =====================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS pagos;
DROP TABLE IF EXISTS configuracion_hotel;
DROP TABLE IF EXISTS reservas_servicios;
DROP TABLE IF EXISTS servicios;
DROP TABLE IF EXISTS reservas;
DROP TABLE IF EXISTS empleados;
DROP TABLE IF EXISTS usuarios;
DROP TABLE IF EXISTS huespedes;
DROP TABLE IF EXISTS habitaciones;

-- ---------------------------------------------------------------------
-- 1. HABITACIONES
-- ---------------------------------------------------------------------
CREATE TABLE habitaciones (
    id_habitacion     INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_habitacion TEXT NOT NULL UNIQUE,
    tipo              TEXT NOT NULL,
    precio_noche      REAL NOT NULL CHECK (precio_noche > 0),
    capacidad         INTEGER NOT NULL CHECK (capacidad > 0 AND capacidad <= 10),
    estado            TEXT NOT NULL DEFAULT 'DISPONIBLE'
                          CHECK (estado IN ('DISPONIBLE', 'OCUPADA', 'MANTENIMIENTO'))
);

INSERT INTO habitaciones (numero_habitacion, tipo, precio_noche, capacidad, estado) VALUES
    ('101', 'Sencilla', 1200.00, 1, 'DISPONIBLE'),
    ('102', 'Sencilla', 1200.00, 1, 'DISPONIBLE'),
    ('103', 'Doble',    1750.00, 2, 'DISPONIBLE'),
    ('104', 'Doble',    1750.00, 2, 'OCUPADA'),
    ('105', 'Doble Superior', 2100.00, 3, 'DISPONIBLE'),
    ('201', 'Suite Colonial', 3200.00, 4, 'DISPONIBLE'),
    ('202', 'Suite Colonial', 3200.00, 4, 'MANTENIMIENTO'),
    ('203', 'Familiar', 2800.00, 5, 'DISPONIBLE'),
    ('204', 'Familiar', 2800.00, 5, 'DISPONIBLE'),
    ('301', 'Suite Presidencial', 4500.00, 4, 'DISPONIBLE');

-- ---------------------------------------------------------------------
-- 2. HUÉSPEDES
-- ---------------------------------------------------------------------
CREATE TABLE huespedes (
    id_huesped         INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_completo    TEXT NOT NULL,
    documento_identidad TEXT NOT NULL UNIQUE,
    nacionalidad       TEXT NOT NULL DEFAULT 'Hondureña',
    email              TEXT,
    telefono           TEXT NOT NULL,
    direccion          TEXT NOT NULL DEFAULT ''
);

INSERT INTO huespedes (nombre_completo, documento_identidad, nacionalidad, email, telefono, direccion) VALUES
    ('María José Pineda',   '0801-1990-00011', 'Hondureña',   'maria.pineda@correo.hn',  '+504 9988-0011', 'Tegucigalpa, Honduras'),
    ('Carlos Alberto Ponce','0801-1985-00022', 'Hondureña',   'carlos.ponce@correo.hn',  '+504 9988-0022', 'Comayagua, Honduras'),
    ('Ana Lucía Ramírez',   '0501-1992-00033', 'Hondureña',   'ana.ramirez@correo.hn',   '+504 9988-0033', 'San Pedro Sula, Honduras'),
    ('John Michael Smith',  'PASS-US-100045',  'Estadounidense','john.smith@mail.com',   '+1 305-555-0145', 'Miami, Estados Unidos'),
    ('Laura Fernández',     'PASS-ES-200056',  'Española',    'laura.fernandez@mail.es', '+34 600-555-056', 'Madrid, España'),
    ('Diego Armando Reyes', '0801-1978-00044', 'Hondureña',   'diego.reyes@correo.hn',   '+504 9988-0044', 'Comayagua, Honduras'),
    ('Sofía Isabel Mejía',  '0501-1995-00055', 'Hondureña',   'sofia.mejia@correo.hn',   '+504 9988-0055', 'La Ceiba, Honduras'),
    ('Kevin Lee Park',      'PASS-KR-300067',  'Surcoreana',  'kevin.park@mail.com',     '+82 10-5550-067', 'Seúl, Corea del Sur'),
    ('Gabriela Núñez',      '0801-1988-00066', 'Hondureña',   'gabriela.nunez@correo.hn','+504 9988-0066', 'Siguatepeque, Honduras'),
    ('Roberto Carlos Avilés','0801-1982-00077','Hondureña',   'roberto.aviles@correo.hn','+504 9988-0077', 'Comayagua, Honduras');

-- ---------------------------------------------------------------------
-- 3. USUARIOS (cuentas de acceso: administrador, recepcionista, turista)
-- ---------------------------------------------------------------------
CREATE TABLE usuarios (
    id_usuario            INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre                TEXT NOT NULL DEFAULT '',
    email                 VARCHAR(100) NOT NULL UNIQUE,
    password_hash         VARCHAR(255) NOT NULL,
    rol                   TEXT NOT NULL CHECK (rol IN ('administrador', 'recepcionista', 'turista')),
    estado                VARCHAR(20) NOT NULL DEFAULT 'ACTIVO' CHECK (estado IN ('ACTIVO', 'INACTIVO')),
    id_huesped            INTEGER REFERENCES huespedes(id_huesped),
    debe_cambiar_password INTEGER NOT NULL DEFAULT 1 CHECK (debe_cambiar_password IN (0, 1))
);
CREATE UNIQUE INDEX idx_usuarios_email_lower ON usuarios(lower(email));
CREATE INDEX idx_usuarios_huesped ON usuarios(id_huesped);

-- Personal operativo separado de las cuentas; solo RecepciÃ³n puede vincular acceso.
CREATE TABLE empleados (
    id_empleado INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    area TEXT NOT NULL CHECK (area IN ('RECEPCION', 'LIMPIEZA', 'RESTAURANTE', 'SPA', 'TRANSPORTE')),
    telefono TEXT NOT NULL DEFAULT '',
    email_contacto TEXT NOT NULL DEFAULT '',
    documento_identidad TEXT NOT NULL DEFAULT '',
    turno TEXT NOT NULL DEFAULT 'ROTATIVO',
    estado TEXT NOT NULL DEFAULT 'ACTIVO' CHECK (estado IN ('ACTIVO', 'INACTIVO')),
    id_usuario INTEGER UNIQUE REFERENCES usuarios(id_usuario) ON DELETE SET NULL
);
CREATE INDEX idx_empleados_area_estado ON empleados(area, estado);
CREATE UNIQUE INDEX idx_empleados_documento_unico ON empleados(lower(documento_identidad)) WHERE trim(documento_identidad) <> '';

CREATE TABLE configuracion_hotel (
    id_configuracion INTEGER PRIMARY KEY CHECK (id_configuracion = 1),
    hotel_nombre TEXT NOT NULL,
    ubicacion TEXT NOT NULL,
    telefono TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    hora_checkin TEXT NOT NULL DEFAULT '14:00',
    hora_checkout TEXT NOT NULL DEFAULT '11:00',
    impuesto_porcentaje REAL NOT NULL DEFAULT 0 CHECK (impuesto_porcentaje >= 0 AND impuesto_porcentaje <= 30)
);
INSERT INTO configuracion_hotel (id_configuracion, hotel_nombre, ubicacion)
VALUES (1, 'Hotel Real de Nueva Valladolid', 'Comayagua, Honduras');

-- Los hashes de ejemplo son marcadores; la aplicación los reemplaza en el
-- primer arranque (ver seguridad.py / database.py::restablecer_hashes_marcador_admin).
INSERT INTO usuarios (nombre, email, password_hash, rol, estado, id_huesped, debe_cambiar_password) VALUES
    ('Administrador General', 'admin@hotelrealnuevavalladolid.com', 'hash_simulado_admin', 'administrador', 'ACTIVO', NULL, 1),
    ('Fátima Oseguera',  'fatima.oseguera@hotelrealnuevavalladolid.com',  'hash_simulado_recepcion1', 'recepcionista', 'ACTIVO', NULL, 1),
    ('Henry Suazo',      'henry.suazo@hotelrealnuevavalladolid.com',      'hash_simulado_recepcion2', 'recepcionista', 'ACTIVO', NULL, 1),
    ('María José Pineda','maria.pineda@correo.hn',  'hash_simulado_turista1', 'turista', 'ACTIVO', 1, 0),
    ('Carlos Alberto Ponce','carlos.ponce@correo.hn','hash_simulado_turista2', 'turista', 'ACTIVO', 2, 0),
    ('Ana Lucía Ramírez','ana.ramirez@correo.hn',    'hash_simulado_turista3', 'turista', 'ACTIVO', 3, 0),
    ('John Michael Smith','john.smith@mail.com',     'hash_simulado_turista4', 'turista', 'ACTIVO', 4, 0),
    ('Laura Fernández',  'laura.fernandez@mail.es',  'hash_simulado_turista5', 'turista', 'ACTIVO', 5, 0),
    ('Diego Armando Reyes','diego.reyes@correo.hn',  'hash_simulado_turista6', 'turista', 'ACTIVO', 6, 0),
    ('Sofía Isabel Mejía','sofia.mejia@correo.hn',   'hash_simulado_turista7', 'turista', 'ACTIVO', 7, 0);

-- ---------------------------------------------------------------------
-- 4. RESERVAS
-- ---------------------------------------------------------------------
CREATE TABLE reservas (
    id_reserva        INTEGER PRIMARY KEY AUTOINCREMENT,
    id_huesped        INTEGER NOT NULL REFERENCES huespedes(id_huesped),
    id_habitacion     INTEGER NOT NULL REFERENCES habitaciones(id_habitacion),
    fecha_reserva     TEXT NOT NULL DEFAULT (date('now')),
    fecha_checkin     TEXT NOT NULL,
    fecha_checkout    TEXT NOT NULL,
    cantidad_adultos  INTEGER NOT NULL CHECK (cantidad_adultos >= 1),
    cantidad_ninos    INTEGER NOT NULL DEFAULT 0 CHECK (cantidad_ninos >= 0),
    estado            TEXT NOT NULL DEFAULT 'PENDIENTE'
                          CHECK (estado IN ('PENDIENTE', 'CONFIRMADA', 'COMPLETADA', 'CANCELADA')),
    CHECK (fecha_checkout > fecha_checkin)
);

INSERT INTO reservas (id_huesped, id_habitacion, fecha_reserva, fecha_checkin, fecha_checkout, cantidad_adultos, cantidad_ninos, estado) VALUES
    (1, 3, '2026-10-01', '2026-11-20', '2026-11-23', 2, 0, 'CONFIRMADA'),
    (2, 6, '2026-10-02', '2026-11-18', '2026-11-21', 2, 1, 'COMPLETADA'),
    (3, 1, '2026-10-05', '2026-12-01', '2026-12-03', 1, 0, 'PENDIENTE'),
    (4, 8, '2026-10-06', '2026-12-05', '2026-12-10', 4, 1, 'CONFIRMADA'),
    (5, 5, '2026-10-08', '2026-11-25', '2026-11-27', 2, 0, 'PENDIENTE'),
    (6, 4, '2026-09-20', '2026-10-10', '2026-10-13', 2, 0, 'COMPLETADA'),
    (7, 9, '2026-10-10', '2026-12-15', '2026-12-18', 3, 2, 'CONFIRMADA'),
    (8, 10,'2026-10-11', '2026-12-20', '2026-12-24', 2, 0, 'PENDIENTE'),
    (9, 2, '2026-10-12', '2026-11-05', '2026-11-07', 1, 0, 'CANCELADA'),
    (10,7, '2026-09-15', '2026-09-28', '2026-10-01', 2, 0, 'COMPLETADA');

-- ---------------------------------------------------------------------
-- 5. SERVICIOS TURÍSTICOS
-- Esta tabla ya existía en el proyecto (id_servicio, nombre_servicio,
-- descripcion, precio); aquí se recrea con categoria y estado agregados.
-- ---------------------------------------------------------------------
CREATE TABLE servicios (
    id_servicio     INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_servicio TEXT NOT NULL UNIQUE,
    categoria       TEXT NOT NULL,
    descripcion     TEXT NOT NULL DEFAULT '',
    precio          REAL NOT NULL CHECK (precio >= 0),
    estado          TEXT NOT NULL DEFAULT 'ACTIVO' CHECK (estado IN ('ACTIVO', 'INACTIVO'))
);

INSERT INTO servicios (nombre_servicio, categoria, descripcion, precio, estado) VALUES
    ('Acceso a piscina y área de descanso',   'RECREACION', 'Uso de la piscina, camastros y bar de alberca.', 180.00, 'ACTIVO'),
    ('Campo de golf 18 hoyos',                'RECREACION', 'Green fee de 18 hoyos, incluye renta de carrito.', 950.00, 'ACTIVO'),
    ('Spa',                                    'RECREACION', 'Sesión de bienestar en el spa.', 780.00, 'ACTIVO'),
    ('Transporte al Aeropuerto Toncontín',    'TRANSPORTE', 'Traslado privado ida o vuelta hacia Tegucigalpa.', 900.00, 'ACTIVO'),
    ('Transporte al Aeropuerto de San Pedro Sula', 'TRANSPORTE', 'Traslado privado ida o vuelta hacia San Pedro Sula.', 1450.00, 'ACTIVO'),
    ('Renta de bicicleta urbana',             'TRANSPORTE', 'Alquiler de bicicleta por día para recorrer la ciudad.', 150.00, 'ACTIVO'),
    ('Desayuno colonial incluido',            'HOSPEDAJE', 'Desayuno típico hondureño servido en el patio del hotel.', 220.00, 'ACTIVO'),
    ('Servicio de lavandería',                'HOSPEDAJE', 'Lavado y planchado de ropa, entrega en 24 horas.', 160.00, 'ACTIVO'),
    ('Clase de cocina hondureña',             'RECREACION', 'Taller práctico de platillos típicos con chef local.', 480.00, 'ACTIVO'),
    ('Paseo a caballo por el valle',          'RECREACION', 'Cabalgata guiada de dos horas por el valle de Comayagua.', 400.00, 'INACTIVO');

-- ---------------------------------------------------------------------
-- 6. RESERVAS_SERVICIOS (detalle de servicios agregados a una reserva)
-- Ya existía con id_reserva_servicio, id_reserva, id_servicio, cantidad,
-- fecha_solicitud y costo_total; aquí se agregan detalles y restricciones.
-- ---------------------------------------------------------------------
CREATE TABLE reservas_servicios (
    id_reserva_servicio INTEGER PRIMARY KEY AUTOINCREMENT,
    id_reserva          INTEGER NOT NULL REFERENCES reservas(id_reserva) ON DELETE CASCADE,
    id_servicio         INTEGER NOT NULL REFERENCES servicios(id_servicio),
    cantidad            INTEGER NOT NULL DEFAULT 1 CHECK (cantidad > 0),
    fecha_solicitud     TEXT NOT NULL DEFAULT (date('now')),
    costo_total         REAL NOT NULL CHECK (costo_total >= 0),
    detalles            TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_reservas_servicios_reserva ON reservas_servicios(id_reserva);

INSERT INTO reservas_servicios (id_reserva, id_servicio, cantidad, fecha_solicitud, costo_total) VALUES
    (1, 7, 2, '2026-10-01', 440.00),
    (2, 2, 1, '2026-10-02', 950.00),
    (2, 4, 1, '2026-10-02', 900.00),
    (3, 1, 1, '2026-10-05', 180.00),
    (4, 7, 5, '2026-10-06', 1100.00),
    (6, 8, 1, '2026-09-20', 160.00),
    (7, 9, 3, '2026-10-10', 1440.00),
    (8, 3, 2, '2026-10-11', 1560.00);

-- ---------------------------------------------------------------------
-- 7. PAGOS
-- Ya existía con id_pago, id_reserva, monto_total, fecha_transaccion,
-- metodo_pago y estado; aquí se agrega `referencia` para el comprobante.
-- ---------------------------------------------------------------------
CREATE TABLE pagos (
    id_pago           INTEGER PRIMARY KEY AUTOINCREMENT,
    id_reserva        INTEGER NOT NULL REFERENCES reservas(id_reserva) ON DELETE CASCADE,
    monto_total       REAL NOT NULL CHECK (monto_total > 0),
    fecha_transaccion TEXT NOT NULL DEFAULT (date('now')),
    metodo_pago       TEXT NOT NULL CHECK (metodo_pago IN ('EFECTIVO', 'TARJETA', 'TRANSFERENCIA')),
    estado            TEXT NOT NULL DEFAULT 'PAGADO' CHECK (estado IN ('PAGADO', 'ANULADO')),
    referencia        TEXT NOT NULL DEFAULT '',
    marca_tarjeta     TEXT,
    tipo_tarjeta      TEXT
);
CREATE INDEX idx_pagos_reserva ON pagos(id_reserva);

INSERT INTO pagos (id_reserva, monto_total, metodo_pago, fecha_transaccion, estado, referencia) VALUES
    (1, 3000.00, 'TARJETA',       '2026-10-01', 'PAGADO', 'AUT-1001'),
    (1, 1990.00, 'EFECTIVO',      '2026-11-20', 'PAGADO', ''),
    (2, 5250.00, 'TRANSFERENCIA', '2026-10-02', 'PAGADO', 'TRF-2002'),
    (2, 1850.00, 'TARJETA',       '2026-11-18', 'PAGADO', 'AUT-1002'),
    (3, 1200.00, 'EFECTIVO',      '2026-10-05', 'PAGADO', ''),
    (4, 14000.00,'TRANSFERENCIA', '2026-10-06', 'PAGADO', 'TRF-2003'),
    (6, 3310.00, 'EFECTIVO',      '2026-09-20', 'PAGADO', ''),
    (7, 8400.00, 'TARJETA',       '2026-10-10', 'PAGADO', 'AUT-1003'),
    (8, 4200.00, 'TRANSFERENCIA', '2026-10-11', 'PAGADO', 'TRF-2004'),
    (10,6300.00, 'EFECTIVO',      '2026-09-15', 'PAGADO', '');
