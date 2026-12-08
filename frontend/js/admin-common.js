// Piezas compartidas por todas las páginas del administrador:
// guardia de sesión, menú lateral, cabecera, avisos y formateadores.
import { apiRequest, clearToken, getToken } from "./api.js";

export { apiRequest };
export const jsonBody = (valor) => JSON.stringify(valor);

// ---------- Utilidades ----------
export const escapar = (valor) => String(valor ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[c]);

export const dinero = (valor) => new Intl.NumberFormat("es-HN", {
  style: "currency", currency: "HNL", maximumFractionDigits: 2
}).format(Number(valor) || 0);

export function fecha(valor) {
  if (!valor) return "—";
  const [anio, mes, dia] = String(valor).split("-");
  return `${dia}/${mes}/${anio}`;
}

export const hoyISO = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

export const pill = (estado) =>
  `<span class="pill ${String(estado).toLowerCase()}">${escapar(estado)}</span>`;

// Convierte el error de la API en un texto claro (incluye los campos inválidos).
export function mensajeError(error) {
  if (error.errores?.length) {
    return error.errores.map((e) => `${e.campo}: ${e.detalle.replace("Value error, ", "")}`).join("\n");
  }
  return error.message || "Ocurrió un error inesperado.";
}

export function aviso(texto, tipo = "ok") {
  let contenedor = document.querySelector(".toasts");
  if (!contenedor) {
    contenedor = document.createElement("div");
    contenedor.className = "toasts";
    document.body.append(contenedor);
  }
  const el = document.createElement("div");
  el.className = `toast ${tipo === "error" ? "error" : ""}`;
  el.textContent = texto;
  contenedor.append(el);
  setTimeout(() => el.remove(), tipo === "error" ? 6000 : 3500);
}

// Iconos (trazo simple, heredan el color del texto).
export const ICONOS = {
  inicio: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/>',
  cama: '<path d="M3 18V6"/><path d="M3 14h18v4"/><path d="M21 14v-2a3 3 0 0 0-3-3h-7v5"/><circle cx="7" cy="11" r="1.5"/>',
  calendario: '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
  servicios: '<path d="M9 3a3 3 0 0 0-3 3v1l3 3v10"/><path d="M15 3v8a3 3 0 0 0 3 3"/><path d="M18 3v18"/>',
  huespedes: '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><path d="M16 5.5a3 3 0 0 1 0 5M18 14.5c1.8.8 3 2.6 3 5.5"/>',
  personal: '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M17 8h5M19.5 5.5v5"/>',
  pagos: '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20M6 15h4"/>',
  reportes: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  configuracion: '<circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.7a8 8 0 0 1-1.8 1l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.8-1l-1.7.7-1.4-2.4 1.4-1.1a7 7 0 0 1 0-2L5.7 12l1.4-2.4 1.7.7a8 8 0 0 1 1.8-1l.3-1.8h2.8l.3 1.8a8 8 0 0 1 1.8 1l1.7-.7 1.4 2.4-1.4 1.1a7 7 0 0 1-.1 1.9Z"/>',
  campana: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 21h4"/>',
  editar: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13 7l4 4"/>',
  borrar: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  ver: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  ok: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  cancelar: '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>'
};
export const icono = (nombre) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONOS[nombre]}</svg>`;

const MODULOS = [
  { id: "inicio", texto: "Resumen", href: "/admin_dashboard.html", icono: "inicio" },
  { id: "habitaciones", texto: "Habitaciones", href: "/admin_habitaciones.html", icono: "cama" },
  { id: "reservas", texto: "Reservas", href: "/admin_reservas.html", icono: "calendario" },
  { id: "servicios", texto: "Servicios", href: "/admin_servicios.html", icono: "servicios" },
  { id: "huespedes", texto: "Huéspedes", href: "/admin_huespedes.html", icono: "huespedes" },
  { id: "consultas", texto: "Consultas", href: "/admin_consultas.html", icono: "campana" },
  { id: "personal", texto: "Personal", href: "/admin_personal.html", icono: "personal" },
  { id: "pagos", texto: "Pagos", href: "/admin_pagos.html", icono: "pagos" },
  { id: "reportes", texto: "Reportes", href: "/admin_reportes.html", icono: "reportes" },
  { id: "configuracion", texto: "Configuración", href: "/admin_configuracion.html", icono: "configuracion" }
];

const MODULOS_RECEPCION = [
  { id: "inicio", texto: "Resumen del día", href: "/recepcion_dashboard.html", icono: "inicio" },
  { id: "reservas", texto: "Reservas", href: "/recepcion_reservas.html", icono: "calendario" },
  { id: "habitaciones", texto: "Habitaciones", href: "/recepcion_habitaciones.html", icono: "cama" },
  { id: "huespedes", texto: "Huéspedes", href: "/recepcion_huespedes.html", icono: "huespedes" },
  { id: "consultas", texto: "Consultas", href: "/recepcion_consultas.html", icono: "campana" },
  { id: "pagos", texto: "Pagos y abonos", href: "/recepcion_pagos.html", icono: "pagos" }
];

function dibujarMenu(activa, rol) {
  const recepcion = rol === "recepcionista";
  const grupos = recepcion
    ? [
        { titulo: "Atención al huésped", ids: ["inicio", "reservas", "habitaciones", "huespedes", "consultas"] },
        { titulo: "Pagos", ids: ["pagos"] }
      ]
    : [
        { titulo: "Operación hotelera", ids: ["inicio", "habitaciones", "reservas", "servicios", "huespedes", "consultas"] },
        { titulo: "Gestión y control", ids: ["personal", "pagos", "reportes", "configuracion"] }
      ];
  const modulos = recepcion ? MODULOS_RECEPCION : MODULOS;
  const inicio = recepcion ? "/recepcion_dashboard.html" : "/admin_dashboard.html";
  document.querySelector("#sidebar").innerHTML = `
    <a class="brand" href="${inicio}" aria-label="Hotel Real de Nueva Valladolid">
      <img src="/static/img/logo-hotel.png" alt="Hotel Real de Nueva Valladolid, Comayagua">
    </a>
    <nav class="sidebar-nav" aria-label="${recepcion ? "Módulos de recepción" : "Módulos de administración"}">
      ${grupos.map((grupo) => `<section class="nav-group" aria-label="${grupo.titulo}">
        <div class="nav-group-heading"><span>${grupo.titulo}</span></div>
        <div class="nav-group-links">${modulos.filter((m) => grupo.ids.includes(m.id)).map((m) => `<a class="nav-link ${m.id === activa ? "is-active" : ""}" href="${m.href}"
          ${m.id === activa ? 'aria-current="page"' : ""}>${icono(m.icono)}<span>${m.texto}</span></a>`).join("")}</div>
      </section>`).join("")}
    </nav>
    <div class="sidebar-foot">Comayagua · Honduras<br>Est. 1537</div>`;
}

function dibujarCabecera(titulo, usuario, rol) {
  const iniciales = (usuario.nombre || "A").split(/\s+/).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
  const ahora = `Fecha: ${new Date().toLocaleString("es-HN", {
    day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit"
  })}`;
  const accesoRapido = rol === "recepcionista"
    ? `<a class="bell" href="/recepcion_reservas.html" title="Ir a reservas">${icono("calendario")}<span class="label">Reservas</span></a>`
    : `<a class="bell" href="/admin_reservas.html?estado=PENDIENTE" title="Reservas pendientes">
        ${icono("campana")}<span class="label">Notificaciones</span><span class="badge" id="badge-pendientes" hidden>0</span>
      </a>`;
  document.querySelector("#topbar").innerHTML = `
    <button class="menu-toggle" id="menu-toggle" type="button" aria-label="Abrir menú">☰</button>
    <div class="topbar-title">
      <h1>${escapar(titulo)}</h1>
      <p>${escapar(ahora)}</p>
    </div>
    <div class="topbar-right">
      ${accesoRapido}
      <div class="user-chip"><span class="avatar">${escapar(iniciales)}</span><span class="name">${rol === "recepcionista" ? "Recepción" : "Admin"} - ${escapar(usuario.nombre)}</span></div>
      <button class="btn-logout" id="logout" type="button">Cerrar sesión</button>
    </div>`;
  document.querySelector("#menu-toggle").addEventListener("click",
    () => document.querySelector("#sidebar").classList.toggle("is-open"));
  document.querySelector("#logout").addEventListener("click", () => {
    clearToken();
    window.location.assign("/login.html");
  });
}

export function marcarPendientes(total) {
  const badge = document.querySelector("#badge-pendientes");
  if (!badge) return;
  badge.textContent = total;
  badge.hidden = !total;
}

// Verifica la sesión con /auth/me (sin tocar el login) y dibuja el marco de la página.
export async function iniciarPagina({ activa, titulo, rol = "administrador" }) {
  try {
    if (!["administrador", "recepcionista"].includes(rol)) throw new Error("Rol de panel no válido.");
    if (!getToken()) throw new Error("Inicia sesión para continuar.");
    const usuario = await apiRequest("/auth/me");
    if (usuario.rol !== rol || usuario.debe_cambiar_password) {
      throw new Error(rol === "recepcionista"
        ? "Se requiere una cuenta de recepción con contraseña actualizada."
        : "Se requiere una cuenta administradora con contraseña actualizada.");
    }
    dibujarMenu(activa, rol);
    dibujarCabecera(titulo, usuario, rol);
    return usuario;
  } catch (error) {
    clearToken();
    window.location.assign("/login.html");
    throw error;
  }
}
