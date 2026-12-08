# Hotel Real de Nueva Valladolid — API REST

Hotel ubicado en Comayagua, Honduras. API de reservas y servicios turísticos
con FastAPI, SQLite, JWT bearer y control de acceso basado en roles (RBAC).
El frontend independiente usa HTML, CSS y JavaScript nativos y se sirve desde
`frontend/` en la raíz del servidor.

## Arquitectura

```
main.py                    API JSON, CORS, archivos estáticos y ciclo de vida
database.py                Conexión SQLite, migraciones y respaldo automático
esquemas.py                Validación de datos y roles
seguridad.py                Hash de contraseñas, JWT y dependencias RBAC
crear_bd.sql                Recrea el esquema y los datos de demostración
modelos/                    Entidades de negocio
	usuario.py, habitacion.py, huesped.py, reserva.py, servicio.py, pago.py
repositorios/                Acceso a datos y CRUD genérico
routers/                     Endpoints REST (auth, habitaciones, reservas,
                             contacto, usuarios, huespedes, servicios, pagos,
                             personal, reportes)
frontend/
	index.html               Sitio público: habitaciones y servicios turísticos
	reservar.html             Paso 1: iniciar sesión o crear cuenta de turista
	reservar_estadia.html     Paso 2: fechas, huéspedes y tipo de habitación
	reservar_servicios.html   Paso 3: servicios adicionales y transporte
	reservar_pago.html        Paso 4: resumen, pago simulado y comprobante
	cuenta.html               Inicio de sesión de turista
	mis_reservas.html         Historial de reservas, servicios y pagos (turista)
	login.html                Acceso del personal (split-screen con foto del hotel)
	cambiar_password.html    Primer acceso obligatorio
	admin_dashboard.html     Resumen del administrador
	admin_habitaciones.html  Inventario y disponibilidad
	admin_reservas.html      Reservas, costos y pagos simulados
	admin_servicios.html     Catálogo de servicios
	admin_huespedes.html     Directorio de huéspedes
	admin_consultas.html     Supervisión de consultas públicas
	admin_personal.html      Personal operativo y accesos de recepción
	admin_pagos.html         Pagos simulados, comprobantes y saldos pendientes
	admin_reportes.html      Reportes por rango y exportación CSV
	admin_configuracion.html Datos generales y horarios del hotel
	recepcion_dashboard.html Resumen de recepción
	recepcion_reservas.html Reservas y servicios asignados
	recepcion_habitaciones.html Disponibilidad e inventario de consulta
	recepcion_huespedes.html Búsqueda y registro de huéspedes
	recepcion_consultas.html Consultas públicas y seguimiento
	recepcion_pagos.html Consulta de saldo e ingreso de pagos
	static/img/               Imágenes de marca y Amenidad.jpg para Reservar
	css/styles.css           Estilos responsivos (paleta carbón/dorado)
	js/api.js                Fetch y tokens JWT
	js/auth.js               Login de personal y redirección por rol
	js/index.js               Catálogo público de categorías de habitaciones
	js/main.js               Entrada de compatibilidad hacia js/index.js
	js/cuenta.js              Inicio de sesión de turista
	js/reservar.js            Acceso/registro y redirección al flujo de reserva
	js/reserva-flujo.js       Estado temporal y utilidades compartidas del checkout
	js/reservar_estadia.js    Disponibilidad agregada por tipo de habitación
	js/reservar_servicios.js  Servicios, cantidades y detalles del transporte
	js/reservar_pago.js       Validación de tarjeta y checkout Web atómico
	js/contacto.js            Envío validado de consultas a la API
	js/consultas.js           Bandeja compartida para Recepción y Administración
	js/mis_reservas.js        Reservas, servicios y pagos del turista
	js/password.js           Cambio de contraseña inicial
	js/admin-common.js        Menú, sesión y componentes compartidos
	js/admin_dashboard.js    Indicadores e informes
	js/admin_reservas.js     Reservas y pagos simulados
	js/admin_habitaciones.js Inventario de habitaciones
	js/admin_servicios.js    Servicios turísticos
	js/admin_huespedes.js    Directorio de huéspedes
	js/admin_personal.js     Personal operativo
	js/recepcion.js           Gestión de recepción (incluye servicios/pagos)
```

## Assets de marca

El login, los sidebars de administrador/recepción, el header público y el
footer esperan encontrar los archivos de marca; el flujo de Reservar utiliza
además la imagen compartida del lobby:

- `frontend/static/img/logo-hotel.png`
- `frontend/static/img/hero-hotel.jpg`
- `frontend/static/img/Amenidad.jpg`

Si no están los archivos de marca, los componentes correspondientes usan un
distintivo de texto. `Amenidad.jpg` se incluye como fondo oscurecido del flujo
de reserva.

## Ejecución

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
$env:JWT_SECRET_KEY = (venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))")
uvicorn main:app --reload
```

Si `usuarios` está vacía, el primer arranque crea
`admin@hotelrealnuevavalladolid.com` con la clave temporal `Admin12345!`. Debe
reemplazarse en el primer acceso antes de recibir un JWT de acceso completo.
También se puede definir `HOTEL_ADMIN_EMAIL` y `HOTEL_ADMIN_PASSWORD` antes de
inicializar la base. Las cuentas de personal creadas desde administración
deben usar un correo corporativo `@hotelrealnuevavalladolid.com`, reciben la
clave indicada por `HOTEL_TEMPORARY_PASSWORD` (por defecto `Admin12345!`) y
también deben cambiarla antes de acceder a rutas protegidas.

En bases heredadas, se conserva el correo del administrador. Solo si su hash
empieza con `hash_simulado_` se reemplaza por la clave temporal y se fuerza el
cambio en el siguiente inicio de sesión.

Configura `CORS_ALLOW_ORIGINS` con los orígenes reales del frontend, separados
por comas. Usa un `JWT_SECRET_KEY` estable, privado y distinto por entorno. En
producción la clave debe configurarse explícitamente.

Al iniciar, la app también:
- Migra `servicios`, `reservas_servicios` y `pagos` (ya existían en la base de
  datos; se agregan con `ALTER TABLE` las columnas `categoria`/`estado` de
  servicios y `referencia` de pagos, sin perder los datos existentes).
- Lanza un respaldo de la base de datos en un hilo aparte (`respaldos/`),
  sin bloquear el arranque del servidor. Un administrador también puede pedir
  un respaldo inmediato con `POST /reportes/respaldo`.

- Sitio público: <http://127.0.0.1:8000/>
- Mi cuenta (turista): <http://127.0.0.1:8000/cuenta.html>
- Mis reservas (turista): <http://127.0.0.1:8000/mis_reservas.html>
- Login único del personal: <http://127.0.0.1:8000/login.html>
- Cambio obligatorio: <http://127.0.0.1:8000/cambiar_password.html>
- Panel administrador: <http://127.0.0.1:8000/admin_dashboard.html>
- Panel recepción: <http://127.0.0.1:8000/recepcion_dashboard.html>
- OpenAPI: <http://127.0.0.1:8000/docs>

## Roles

| Rol | Acceso |
|---|---|
| `administrador` | CRUD de cuentas/empleados, habitaciones, reservas, servicios, pagos y reportes; supervisión de consultas |
| `recepcionista` | Reservas, check-in/check-out, servicios y pagos por reserva, disponibilidad, huéspedes y atención de consultas; sin reportes ni gestión administrativa |
| `turista` | Consulta pública, su propia reserva, servicios y pagos/historial |

El registro crea cuentas `turista` con clave elegida por la persona y se ofrece
dentro del flujo de `reservar.html`. `cuenta.html` solo permite iniciar sesión.
Solo un administrador puede crear personal o cambiar roles. Las claves
temporales reciben un JWT limitado de 10 minutos que solo permite llamar a
`POST /auth/cambiar-password`; el backend no entrega el JWT de acceso total
hasta guardar la nueva clave y desactivar la bandera. Los JWT de acceso expiran
a los 30 minutos y rol/estado se vuelven a verificar en SQLite en cada solicitud.

## Panel del administrador (multipágina)

| Página | Módulo | Endpoints que usa |
|---|---|---|
| `admin_dashboard.html` | Resumen / Inicio | `GET /reportes/panel`, `PATCH /reservas/{id}/estado` |
| `admin_habitaciones.html` | Habitaciones, tipos y disponibilidad | `GET/POST/PUT/DELETE /habitaciones`, `GET /habitaciones/tipos`, `GET /habitaciones/disponibles` |
| `admin_reservas.html` | Reservas | `GET /reservas/detalle?q=&estado=`, `POST/PUT/DELETE /reservas`, `PATCH /reservas/{id}/estado` |
| `admin_servicios.html` | Servicios turísticos | `GET/POST/PUT/DELETE /servicios` |
| `admin_huespedes.html` | Huéspedes | `GET /huespedes/?q=`, `GET /huespedes/{id}/reservas`, `POST/PUT/DELETE /huespedes` |
| `admin_consultas.html` | Supervisión de consultas | `GET /contacto/consultas/` (filtrado por estado) |
| `admin_personal.html` | Personal | `GET/POST /personal`, `PUT /personal/{id}` |
| `admin_pagos.html` | Pagos / facturación simulada | `GET /pagos`, `GET /pagos/saldos`, `POST /pagos/reservas/{id}`, `PATCH /pagos/{id}/anular` |
| `admin_reportes.html` | Reportes operativos | `GET /reportes/operativo`, `GET /reportes/operativo/csv` |
| `admin_configuracion.html` | Configuración del hotel | `GET/PUT /configuracion` |

Estilo en `frontend/css/admin.css`; piezas comunes (sesión, menú, avisos) en `frontend/js/admin-common.js`.
Recepción consulta y cobra únicamente por reserva; los listados globales de pagos, saldos y reportes financieros son exclusivos de administración.
Huéspedes: documento único (sin distinguir mayúsculas), correo opcional pero único y con formato válido,
teléfono de al menos 7 dígitos; no se elimina un huésped con reservas o cuenta de acceso.

## Endpoints principales

| Método | Ruta | Acceso |
|---|---|---|
| `GET` | `/` | Sitio público estático |
| `GET` | `/login.html` | Login único para administrador y recepción |
| `GET` | `/habitaciones/`, `/habitaciones/disponibles`, `/habitaciones/tipos-disponibles` | Público; disponibilidad agrupada por tipo sin revelar números de cuarto |
| `GET` | `/servicios/` | Público (catálogo turístico, filtra por categoría/estado) |
| `POST` | `/auth/registro`, `/auth/login` | Público; la interfaz de registro se ofrece en Reservar |
| `POST` | `/auth/cambiar-password` | JWT temporal; devuelve JWT completo |
| `GET` | `/auth/me` | Autenticado |
| `POST` | `/contacto/consultas/` | Público; valida y guarda una consulta en SQLite |
| `GET` | `/contacto/consultas/?estado=PENDIENTE` | `administrador`, `recepcionista`; estado opcional `PENDIENTE` o `ATENDIDA` |
| `PATCH` | `/contacto/consultas/{id}` | `administrador`, `recepcionista`; solo marca como `ATENDIDA`; no hay borrado |
| `POST` | `/reservas/publicas` | Deshabilitado: sin sesión devuelve `401`; a turistas `410` e indica el checkout |
| `GET` / `POST` | `/reservas/mias` | `turista` |
| `POST` | `/reservas/mias/checkout` | `turista`; reserva confirmada, servicios y pago total en una transacción |
| `POST` | `/reservas/mias/{id}/cancelar` | Propietario turista |
| `GET` / `POST` / `PUT` / `DELETE` | `/reservas/` | `administrador`, `recepcionista` |
| `GET` / `POST` / `DELETE` | `/reservas/{id}/servicios` | Personal o turista dueño de la reserva |
| `GET` | `/reservas/{id}/total` | Personal o turista dueño de la reserva |
| `POST` | `/pagos/reservas/{id}` | `administrador`, `recepcionista` y turista propietario (valida saldo pendiente; recepción cobra el saldo completo en Presencial y puede recibir abonos Web) |
| `POST` | `/pagos/reservas/{id}/pagar-total` | Propietario turista; registra el saldo Web completo con referencia generada por el servidor |
| `GET` | `/pagos/reservas/{id}`, `/pagos/reservas/{id}/saldo` | Personal o turista dueño de la reserva |
| `GET` / `POST` / `PUT` / `DELETE` | `/habitaciones/` | Lectura pública; escritura `administrador` |
| `GET` / `POST` / `PUT` / `DELETE` | `/servicios/` | Lectura pública; escritura `administrador` |
| `GET` | `/huespedes/` | `administrador`, `recepcionista` |
| `GET` / `POST` / `PUT` / `DELETE` | `/usuarios/` | CRUD general: `administrador` |
| `POST` | `/usuarios/turistas` | `administrador`, `recepcionista` |
| `POST` | `/usuarios/empleados` | `administrador`; correo `@hotelrealnuevavalladolid.com`; entrega la clave temporal |
| `GET` | `/reportes/resumen`, `/reportes/ocupacion-mensual` | `administrador` |
| `GET` | `/reportes/resumen/csv` | `administrador`; exporta CSV |
| `POST` | `/reportes/respaldo` | `administrador`; respaldo inmediato de la BD |

Las fechas de salida deben ser posteriores a las de entrada; también se valida
capacidad y se evitan traslapes de reservas activas para una misma habitación.

El botón de transporte de Explorar conduce a `reservar.html` y conserva la
selección para ofrecer transporte en el paso de servicios. El flujo tiene cuatro
páginas independientes: `reservar.html` requiere una sesión de turista (o crea
la cuenta); `reservar_estadia.html` consulta fechas y capacidad;
`reservar_servicios.html` permite agregar servicios y solicita los detalles de
traslado solo si se selecciona transporte; y `reservar_pago.html` presenta el
desglose y confirma el pago simulado. Los datos no sensibles del flujo se
mantienen en `sessionStorage`; no se almacenan datos de tarjeta en el navegador
ni en SQLite. El checkout confirma la reserva, asocia los servicios y registra
el pago total en una transacción SQLite. Las consultas de Contacto también se
guardan en SQLite; Recepción las filtra y marca atendidas, y Administración
puede supervisar todos los estados.
