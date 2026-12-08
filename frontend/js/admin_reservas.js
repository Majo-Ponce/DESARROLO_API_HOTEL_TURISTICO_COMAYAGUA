// Módulo "Reservas": listado con búsqueda, alta, edición, cambio de estado y baja.
// Las reglas (fechas, traslape, capacidad) las valida el backend; aquí solo se
// anticipan para orientar al usuario y se muestran sus mensajes de error.
import {
  apiRequest, aviso, dinero, escapar, fecha, icono, iniciarPagina, jsonBody,
  marcarPendientes, mensajeError, pill
} from "./admin-common.js";
import { insigniaMetodo, nombreMetodo } from "./pago-visual.js";

const $ = (selector) => document.querySelector(selector);
const parametros = new URLSearchParams(window.location.search);
let reservas = [];
let habitaciones = [];
let huespedes = [];
let temporizador = null;
let reservaDetalleActiva = null;

// ---------- Lectura ----------
async function cargarReservas() {
  const consulta = new URLSearchParams({ q: $("#buscar").value.trim(), estado: $("#filtro-estado").value });
  reservas = await apiRequest(`/reservas/detalle?${consulta}`);
  dibujarTabla();
}

function dibujarTabla() {
  const origen = $("#filtro-origen").value;
  const filtradas = reservas.filter((r) => !origen || obtenerOrigen(r) === origen);
  $("#tabla").innerHTML = filtradas.length ? filtradas.map((r) => {
    const abierta = r.estado === "PENDIENTE" || r.estado === "CONFIRMADA";
    const origenLabel = obtenerOrigen(r) === "WEB" ? "Web" : "Presencial";
    const boton = (accion, titulo, nombre, clase = "") =>
      `<button class="icon-btn ${clase}" data-accion="${accion}" data-id="${r.id_reserva}" title="${titulo}">${icono(nombre)}</button>`;
    return `<tr>
      <td>#${r.id_reserva}</td>
      <td>${escapar(r.nombre_huesped || `Huésped #${r.id_huesped}`)}</td>
      <td>${escapar(r.numero_habitacion || "—")} · ${escapar(r.tipo_habitacion || "")}</td>
      <td>${fecha(r.fecha_checkin)}</td><td>${fecha(r.fecha_checkout)}</td>
      <td>${r.cantidad_adultos + r.cantidad_ninos}</td>
      <td class="num">${dinero(r.total_estadia)}</td>
      <td>${pill(r.estado)}</td>
      <td><span class="pill">${origenLabel}</span></td>
      <td><div class="actions">
        ${r.estado === "PENDIENTE" ? boton("CONFIRMADA", "Confirmar", "ok") : ""}
        ${r.estado === "CONFIRMADA" ? boton("COMPLETADA", "Marcar como completada", "ok") : ""}
        ${abierta ? boton("CANCELADA", "Cancelar reserva", "cancelar", "danger") : ""}
        ${boton("detalle", "Ver detalle y costos", "ver")}
        ${boton("editar", "Editar", "editar")}
        ${boton("eliminar", "Eliminar", "borrar", "danger")}
      </div></td></tr>`;
  }).join("") : '<tr><td class="empty" colspan="10">No hay reservas que coincidan.</td></tr>';
}

function obtenerOrigen(reserva) {
  const huesped = huespedes.find((item) => item.id_huesped === reserva.id_huesped);
  return huesped?.tiene_cuenta || huesped?.documento_identidad?.startsWith("WEB-")
    ? "WEB" : "PRESENCIAL";
}

async function actualizarPendientes() {
  const pendientes = await apiRequest("/reservas/detalle?estado=PENDIENTE");
  marcarPendientes(pendientes.length);
}

async function refrescar() {
  await Promise.all([cargarReservas(), actualizarPendientes()]);
}

// ---------- Formulario ----------
const dialogo = $("#dialogo");

function llenarSelects() {
  $("#f-huesped").innerHTML = '<option value="">Selecciona un huésped…</option>' + huespedes.map((h) =>
    `<option value="${h.id_huesped}">${escapar(h.nombre_completo)} (${escapar(h.documento_identidad)})</option>`).join("");
  $("#f-habitacion").innerHTML = '<option value="">Selecciona una habitación…</option>' + habitaciones.map((h) =>
    `<option value="${h.id_habitacion}">${escapar(h.numero_habitacion)} · ${escapar(h.tipo)} · ${h.capacidad} pers. · ${dinero(h.precio_noche)}${h.estado === "MANTENIMIENTO" ? " (mantenimiento)" : ""}</option>`).join("");
}

function establecerVisibilidad(elemento, visible) {
  elemento.hidden = !visible;
  if (visible) elemento.style.removeProperty("display");
  else elemento.style.setProperty("display", "none", "important");
}

function actualizarModoHuesped(modo) {
  if (modo) $("#f-huesped-modo").value = modo;
  const nuevo = $("#f-huesped-modo").value === "nuevo";
  document.querySelectorAll("[data-huesped-modo]").forEach((tab) => {
    const activa = tab.dataset.huespedModo === (nuevo ? "nuevo" : "registrado");
    tab.classList.toggle("btn-gold", activa);
    tab.setAttribute("aria-selected", String(activa));
    tab.tabIndex = activa ? 0 : -1;
  });
  establecerVisibilidad($("#f-huesped-existente"), !nuevo);
  establecerVisibilidad($("#f-huesped-nuevo"), nuevo);
  $("#f-huesped").required = !nuevo;
  $("#f-huesped").disabled = nuevo;
  ["#f-huesped-nombre", "#f-huesped-documento", "#f-huesped-telefono", "#f-huesped-email"].forEach((selector) => {
    const campo = $(selector);
    campo.disabled = !nuevo;
    campo.required = nuevo && selector !== "#f-huesped-email";
    if (!nuevo) campo.value = "";
  });
  if (nuevo) $("#f-huesped").value = "";
}

function actualizarResumen() {
  const habitacion = habitaciones.find((h) => h.id_habitacion === Number($("#f-habitacion").value));
  const entrada = $("#f-checkin").value;
  const salida = $("#f-checkout").value;
  const personas = Number($("#f-adultos").value || 0) + Number($("#f-ninos").value || 0);
  const partes = [];
  if (habitacion) partes.push(`Capacidad: ${habitacion.capacidad} · Personas: ${personas}`);
  if (habitacion && entrada && salida && salida > entrada) {
    const noches = Math.round((new Date(salida) - new Date(entrada)) / 86400000);
    partes.push(`${noches} noche(s) = ${dinero(noches * habitacion.precio_noche)}`);
  }
  $("#f-resumen").textContent = partes.join(" · ");
}

function abrirFormulario(reserva = null) {
  $("#form").reset();
  $("#f-error").textContent = "";
  $("#dialogo-titulo").textContent = reserva ? `Editar reserva #${reserva.id_reserva}` : "Nueva reserva";
  $("#f-id").value = reserva?.id_reserva ?? "";
  establecerVisibilidad($("#f-huesped-tabs"), !reserva);
  $("#f-huesped-modo").disabled = Boolean(reserva);
  $("#f-huesped-modo").value = "registrado";
  actualizarModoHuesped();
  if (reserva) {
    $("#f-huesped").value = reserva.id_huesped;
    $("#f-habitacion").value = reserva.id_habitacion;
    $("#f-checkin").value = reserva.fecha_checkin;
    $("#f-checkout").value = reserva.fecha_checkout;
    $("#f-adultos").value = reserva.cantidad_adultos;
    $("#f-ninos").value = reserva.cantidad_ninos;
    $("#f-estado").value = reserva.estado;
  }
  actualizarResumen();
  dialogo.showModal();
}

function leerFormulario() {
  const nuevoHuesped = $("#f-huesped-modo").value === "nuevo";
  return {
    id_huesped: nuevoHuesped ? null : Number($("#f-huesped").value),
    nuevo_huesped: nuevoHuesped ? {
      nombre_completo: $("#f-huesped-nombre").value.trim(),
      documento_identidad: $("#f-huesped-documento").value.trim(),
      telefono: $("#f-huesped-telefono").value.trim(),
      email: $("#f-huesped-email").value.trim() || null,
      nacionalidad: "Hondureña",
      direccion: ""
    } : null,
    id_habitacion: Number($("#f-habitacion").value),
    fecha_checkin: $("#f-checkin").value,
    fecha_checkout: $("#f-checkout").value,
    cantidad_adultos: Number($("#f-adultos").value),
    cantidad_ninos: Number($("#f-ninos").value),
    estado: $("#f-estado").value
  };
}

function validarLocal(datos) {
  if (datos.nuevo_huesped) {
    const huesped = datos.nuevo_huesped;
    if (huesped.nombre_completo.length < 2) return "Indica el nombre completo del huésped.";
    if (huesped.documento_identidad.length < 3) return "Indica un documento o identidad válido.";
    if (!/^[0-9+\-\s()]+$/.test(huesped.telefono) || (huesped.telefono.match(/\d/g) || []).length < 7) {
      return "El teléfono debe tener al menos 7 dígitos.";
    }
    if (huesped.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(huesped.email)) return "Ingresa un correo válido.";
  } else if (!datos.id_huesped) return "Selecciona un huésped.";
  if (!datos.id_habitacion) return "Selecciona una habitación.";
  if (!datos.fecha_checkin || !datos.fecha_checkout) return "Indica las fechas de entrada y salida.";
  if (datos.fecha_checkout <= datos.fecha_checkin) return "La salida debe ser posterior a la entrada.";
  if (datos.cantidad_adultos < 1) return "Debe haber al menos un adulto.";
  const habitacion = habitaciones.find((item) => item.id_habitacion === datos.id_habitacion);
  if (habitacion && datos.cantidad_adultos + datos.cantidad_ninos > habitacion.capacidad) {
    return `La habitación admite hasta ${habitacion.capacidad} persona(s).`;
  }
  return "";
}

$("#form").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const datos = leerFormulario();
  const problema = validarLocal(datos);
  if (problema) {
    $("#f-error").textContent = problema;
    return;
  }
  const id = $("#f-id").value;
  let huespedCreado = false;
  try {
    let idHuesped = datos.id_huesped;
    if (!id && datos.nuevo_huesped) {
      const consulta = new URLSearchParams({ entrada: datos.fecha_checkin, salida: datos.fecha_checkout });
      const disponibles = await apiRequest(`/habitaciones/disponibles?${consulta}`, { auth: false });
      if (!disponibles.some((habitacion) => habitacion.id_habitacion === datos.id_habitacion)) {
        throw new Error("La habitación no está disponible para esas fechas.");
      }
      const huesped = await apiRequest("/huespedes/", {
        method: "POST", body: jsonBody(datos.nuevo_huesped)
      });
      idHuesped = huesped.id_huesped;
      huespedCreado = true;
      huespedes.push(huesped);
      llenarSelects();
      $("#f-huesped-modo").value = "registrado";
      $("#f-huesped").value = String(idHuesped);
      actualizarModoHuesped();
    }
    const { nuevo_huesped, ...datosReserva } = datos;
    await apiRequest(id ? `/reservas/${id}` : "/reservas/", {
      method: id ? "PUT" : "POST", body: jsonBody({ ...datosReserva, id_huesped: idHuesped })
    });
    dialogo.close();
    aviso(id ? "Reserva actualizada." : "Reserva creada.");
    await refrescar();
  } catch (error) {
    const detalle = mensajeError(error);
    $("#f-error").textContent = huespedCreado
      ? `El huésped fue registrado, pero la reserva no se guardó: ${detalle}`
      : detalle;
  }
});

["#f-habitacion", "#f-checkin", "#f-checkout", "#f-adultos", "#f-ninos"].forEach((selector) =>
  $(selector).addEventListener("input", actualizarResumen));
$("#f-cancelar").addEventListener("click", () => dialogo.close());
document.querySelectorAll("[data-huesped-modo]").forEach((tab) => {
  tab.addEventListener("click", () => actualizarModoHuesped(tab.dataset.huespedModo));
});
$("#f-huesped-tabs").addEventListener("keydown", (evento) => {
  if (!["ArrowLeft", "ArrowRight"].includes(evento.key)) return;
  evento.preventDefault();
  const modo = $("#f-huesped-modo").value === "nuevo" ? "registrado" : "nuevo";
  actualizarModoHuesped(modo);
  document.querySelector(`[data-huesped-modo="${modo}"]`).focus();
});
$("#btn-nueva").addEventListener("click", () => abrirFormulario());

// ---------- Detalle: costos, servicios y pagos de una reserva ----------
async function verDetalle(reserva) {
  reservaDetalleActiva = reserva;
  const [costos, servicios, pagos] = await Promise.all([
    apiRequest(`/reservas/${reserva.id_reserva}/total`),
    apiRequest(`/reservas/${reserva.id_reserva}/servicios`),
    apiRequest(`/pagos/reservas/${reserva.id_reserva}`)
  ]);
  const pagado = pagos.filter((p) => p.estado === "PAGADO").reduce((suma, p) => suma + p.monto_total, 0);
  const saldo = Math.max(costos.costo_total - pagado, 0);
  const fila = (etiqueta, valor) => `<tr><td>${etiqueta}</td><td class="num">${valor}</td></tr>`;
  $("#det-titulo").textContent = `Reserva #${reserva.id_reserva} · ${reserva.nombre_huesped || "Huésped"}`;
  $("#det-contenido").innerHTML = `
    <p class="hint">Habitación ${escapar(reserva.numero_habitacion || "—")} · ${fecha(reserva.fecha_checkin)} al
      ${fecha(reserva.fecha_checkout)} (${reserva.noches} noche(s)) · ${pill(reserva.estado)}</p>
    <div class="table-wrap" style="margin-top:12px"><table><tbody>
      ${fila("Hospedaje", dinero(costos.costo_hospedaje))}
      ${servicios.map((s) => fila(`${escapar(s.nombre_servicio)} × ${s.cantidad}`, dinero(s.costo_total))).join("")}
      ${fila("<b>Total</b>", `<b>${dinero(costos.costo_total)}</b>`)}
      ${fila("Pagado", dinero(pagado))}
      ${fila("<b>Saldo pendiente</b>", `<b>${dinero(saldo)}</b>`)}
    </tbody></table></div>
    <h3 style="margin-top:18px">Pagos registrados</h3>
    <div class="table-wrap" style="margin-top:8px"><table><thead><tr><th>Fecha</th><th>Método</th><th>Referencia</th><th>Estado</th><th class="num">Monto</th></tr></thead><tbody>
      ${pagos.length ? pagos.map((p) => `<tr><td>${fecha(p.fecha_transaccion)}</td><td>${insigniaMetodo(p.metodo_pago, p.marca_tarjeta)} ${escapar(nombreMetodo(p.metodo_pago, p.tipo_tarjeta))}</td><td>${escapar(p.referencia || "—")}</td><td>${pill(p.estado)}</td><td class="num">${dinero(p.monto_total)}</td></tr>`).join("") : '<tr><td class="empty" colspan="5">Aún no hay pagos registrados.</td></tr>'}
    </tbody></table></div>
    ${saldo > 0 && !["CANCELADA", "COMPLETADA"].includes(reserva.estado) ? `<form id="det-pago-form" class="form-grid" style="margin-top:16px">
      <label>Registrar abono (saldo ${dinero(saldo)})<input name="monto_total" type="number" min="0.01" max="${saldo}" step="0.01" required></label>
      <label>Método<select name="metodo_pago"><option value="EFECTIVO">Efectivo</option><option value="TRANSFERENCIA">Transferencia</option><option value="TARJETA">Tarjeta</option></select></label>
      <label id="det-pago-tarjeta-wrap" hidden>Tipo de tarjeta<select name="tipo_tarjeta"><option value="CREDITO">Crédito</option><option value="DEBITO">Débito</option></select>Marca<select name="marca_tarjeta"><option value="VISA">Visa</option><option value="MASTERCARD">Mastercard</option></select></label>
      <label class="full">Referencia (opcional)<input name="referencia" maxlength="100"></label>
      <button class="btn btn-gold full" type="submit">Registrar pago simulado</button>
    </form>` : ""}`;
  const marcaWrap = $("#det-pago-tarjeta-wrap");
  if (marcaWrap) { marcaWrap.hidden = true; marcaWrap.style.setProperty("display", "none", "important"); }
  $("#dialogo-detalle").showModal();
}
$("#det-cerrar").addEventListener("click", () => $("#dialogo-detalle").close());

$("#det-contenido").addEventListener("submit", async (evento) => {
  if (evento.target.id !== "det-pago-form") return;
  evento.preventDefault();
  const reserva = reservaDetalleActiva;
  if (!reserva) return;
  const form = new FormData(evento.target);
  const monto = Number(form.get("monto_total"));
  if (!Number.isFinite(monto) || monto <= 0) return;
  const metodo = String(form.get("metodo_pago"));
  try {
    await apiRequest(`/pagos/reservas/${reserva.id_reserva}`, {
      method: "POST", body: jsonBody({ monto_total: monto, metodo_pago: metodo,
        tipo_tarjeta: metodo === "TARJETA" ? String(form.get("tipo_tarjeta")) : null,
        marca_tarjeta: metodo === "TARJETA" ? String(form.get("marca_tarjeta")) : null,
        referencia: String(form.get("referencia") || "").trim() })
    });
    aviso("Pago simulado registrado.");
    $("#dialogo-detalle").close();
    await verDetalle(reserva);
  } catch (error) { aviso(mensajeError(error), "error"); }
});

$("#det-contenido").addEventListener("change", (evento) => {
  if (evento.target.name !== "metodo_pago") return;
  const wrap = $("#det-pago-tarjeta-wrap");
  if (!wrap) return;
  const visible = evento.target.value === "TARJETA";
  wrap.hidden = !visible;
  wrap.style.setProperty("display", visible ? "grid" : "none", visible ? "" : "important");
});

// ---------- Acciones de la tabla ----------
$("#tabla").addEventListener("click", async (evento) => {
  const boton = evento.target.closest("button[data-accion]");
  if (!boton) return;
  const id = Number(boton.dataset.id);
  const accion = boton.dataset.accion;
  try {
    if (accion === "detalle") {
      await verDetalle(reservas.find((r) => r.id_reserva === id));
      return;
    }
    if (accion === "editar") {
      abrirFormulario(reservas.find((r) => r.id_reserva === id));
      return;
    }
    if (accion === "eliminar") {
      if (!confirm(`¿Eliminar definitivamente la reserva #${id}? Se borrarán también sus pagos y servicios.`)) return;
      await apiRequest(`/reservas/${id}`, { method: "DELETE" });
      aviso(`Reserva #${id} eliminada.`);
    } else {
      if (accion === "CANCELADA" && !confirm(`¿Cancelar la reserva #${id}?`)) return;
      await apiRequest(`/reservas/${id}/estado`, { method: "PATCH", body: jsonBody({ estado: accion }) });
      aviso(`Reserva #${id}: ${accion.toLowerCase()}.`);
    }
    await refrescar();
  } catch (error) {
    aviso(mensajeError(error), "error");
  }
});

// Búsqueda en el servidor, con una pequeña espera mientras se escribe.
$("#buscar").addEventListener("input", () => {
  clearTimeout(temporizador);
  temporizador = setTimeout(() => cargarReservas().catch((e) => aviso(mensajeError(e), "error")), 300);
});
$("#filtro-estado").addEventListener("change", () => cargarReservas().catch((e) => aviso(mensajeError(e), "error")));
$("#filtro-origen").addEventListener("change", dibujarTabla);

// ---------- Inicio ----------
await iniciarPagina({ activa: "reservas", titulo: "Reservas" });
if (parametros.get("estado")) $("#filtro-estado").value = parametros.get("estado");
try {
  [huespedes, habitaciones] = await Promise.all([
    apiRequest("/huespedes/"), apiRequest("/habitaciones/", { auth: false })
  ]);
  llenarSelects();
  await refrescar();
  const aEditar = Number(parametros.get("editar"));
  if (aEditar) {
    const reserva = reservas.find((r) => r.id_reserva === aEditar);
    if (reserva) abrirFormulario(reserva);
  }
} catch (error) {
  aviso(mensajeError(error), "error");
}
