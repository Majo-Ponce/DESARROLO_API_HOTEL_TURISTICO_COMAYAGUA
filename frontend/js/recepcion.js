import { apiRequest, dinero, escapar, iniciarPagina, jsonBody } from "./admin-common.js";
import { clearToken } from "./api.js";

const $ = (selector) => document.querySelector(selector);
let cuentaConsultada = null;
let solicitudDisponibilidad = 0;
let habitacionSeleccionada = "";
let habitacionesDisponibles = [];
let rangoConsultado = "";
let consultaDisponibilidadEnCurso = false;
let reservaEnEdicion = null;
let seleccionHabitacionEdicion = "";
let habitacionesDisponiblesEdicion = [];
let rangoEdicionConsultado = "";
let solicitudDisponibilidadEdicion = 0;
let consultaEdicionEnCurso = false;
let reservasRecepcion = [];
const hoyISO = () => {
  const fecha = new Date();
  return `${fecha.getFullYear()}-${String(fecha.getMonth() + 1).padStart(2, "0")}-${String(fecha.getDate()).padStart(2, "0")}`;
};
const mostrarError = (selector, error) => { const node = $(selector); if (node) node.textContent = error.message || String(error); };

async function cargarInventario(tbodyId) {
  const rooms = await apiRequest("/habitaciones/", { auth: false });
  const tbody = $(`#${tbodyId}`);
  if (tbody) tbody.innerHTML = rooms.length ? rooms.map((room) => `
    <tr><td>${escapar(room.numero_habitacion)}</td><td>${escapar(room.tipo)}</td><td>${room.capacidad}</td>
    <td>${dinero(room.precio_noche)} / noche</td><td><span class="pill ${String(room.estado).toLowerCase()}">${escapar(room.estado)}</span></td></tr>`).join("")
    : '<tr><td class="empty" colspan="5">No hay habitaciones registradas.</td></tr>';
  return rooms;
}

async function cargarResumen() {
  const [reservations, rooms] = await Promise.all([
    apiRequest("/reservas/detalle"), apiRequest("/habitaciones/", { auth: false })
  ]);
  const today = hoyISO();
  $("#stat-active").textContent = reservations.filter((r) => ["PENDIENTE", "CONFIRMADA"].includes(r.estado)).length;
  $("#stat-arrivals").textContent = reservations.filter((r) => r.fecha_checkin === today && r.estado !== "CANCELADA").length;
  $("#stat-available").textContent = rooms.filter((r) => r.estado === "DISPONIBLE").length;
  const movements = reservations.filter((r) => (r.fecha_checkin === today || r.fecha_checkout === today) && r.estado !== "CANCELADA");
  $("#day-activity-table").innerHTML = movements.length ? movements.map((r) => `
    <tr><td>#${r.id_reserva}</td><td>${escapar(r.nombre_huesped || "—")}</td>
    <td>${escapar(r.numero_habitacion || "—")}</td><td>${r.fecha_checkin === today ? "Entrada (check-in)" : "Salida (check-out)"}</td>
    <td><span class="pill ${String(r.estado).toLowerCase()}">${escapar(r.estado)}</span></td></tr>`).join("")
    : '<tr><td class="empty" colspan="5">No hay entradas o salidas programadas para hoy.</td></tr>';
}

async function cargarFormularioReserva() {
  const guests = await apiRequest("/huespedes/");
  $("#booking-guest").innerHTML = '<option value="">Selecciona un huésped</option>' + guests.map((g) =>
    `<option value="${g.id_huesped}">${escapar(g.nombre_completo)} · ${escapar(g.documento_identidad)}</option>`).join("");
  $("#booking-room").innerHTML = '<option value="">Selecciona las fechas de entrada y salida</option>';
  $("#booking-room").disabled = true;
  const today = hoyISO();
  const checkin = $("#booking-checkin");
  const checkout = $("#booking-checkout");
  checkin.min = today;
  checkout.min = today;
  checkin.addEventListener("change", () => {
    checkout.min = checkin.value || today;
    actualizarHabitacionesDisponibles();
  });
  checkout.addEventListener("change", actualizarHabitacionesDisponibles);
  $("#booking-room").addEventListener("change", (event) => {
    habitacionSeleccionada = event.currentTarget.value;
  });
  $("#booking-message").textContent = "Selecciona las fechas de entrada y salida para consultar habitaciones libres.";
  const tabs = [...document.querySelectorAll("[data-guest-mode]")];
  const activar = (modo) => {
    const registrada = modo === "registered";
    $("#registered-guest-fields").hidden = !registrada;
    $("#walkin-guest-fields").hidden = registrada;
    $("#booking-guest").disabled = !registrada;
    $("#booking-guest").required = registrada;
    ["#walkin-name", "#walkin-document", "#walkin-phone"].forEach((selector) => {
      const input = $(selector); input.disabled = registrada; input.required = !registrada;
      if (registrada) input.value = "";
    });
    $("#walkin-email").disabled = registrada;
    if (registrada) $("#walkin-email").value = "";
    tabs.forEach((tab) => {
      const active = tab.dataset.guestMode === modo;
      tab.classList.toggle("is-active", active);
      tab.classList.toggle("btn-gold", active);
      tab.setAttribute("aria-selected", String(active));
    });
  };
  tabs.forEach((tab) => tab.addEventListener("click", () => activar(tab.dataset.guestMode)));
  activar("registered");
}

async function actualizarHabitacionesDisponibles() {
  const entrada = $("#booking-checkin").value;
  const salida = $("#booking-checkout").value;
  const selector = $("#booking-room");
  const mensaje = $("#booking-message");
  const seleccionAnterior = habitacionSeleccionada || selector.value;
  const solicitud = ++solicitudDisponibilidad;

  habitacionesDisponibles = [];
  rangoConsultado = "";
  consultaDisponibilidadEnCurso = false;

  if (!entrada || !salida) {
    habitacionSeleccionada = "";
    selector.innerHTML = '<option value="">Selecciona entrada y salida</option>';
    selector.disabled = true;
    mensaje.textContent = "Selecciona las fechas de entrada y salida para consultar habitaciones libres.";
    return;
  }
  if (salida <= entrada) {
    habitacionSeleccionada = "";
    selector.innerHTML = '<option value="">Revisa las fechas seleccionadas</option>';
    selector.disabled = true;
    mensaje.textContent = "La fecha de salida debe ser posterior a la fecha de entrada.";
    return;
  }

  const rango = `${entrada}|${salida}`;
  consultaDisponibilidadEnCurso = true;
  selector.innerHTML = '<option value="">Consultando disponibilidad…</option>';
  selector.disabled = true;
  mensaje.textContent = "Consultando habitaciones libres para esas fechas…";

  try {
    const parametros = new URLSearchParams({ entrada, salida });
    const libres = await apiRequest(`/habitaciones/disponibles?${parametros}`, { auth: false });
    if (solicitud !== solicitudDisponibilidad) return;

    habitacionesDisponibles = libres;
    rangoConsultado = rango;
    consultaDisponibilidadEnCurso = false;
    if (!libres.length) {
      habitacionSeleccionada = "";
      selector.innerHTML = '<option value="">No hay habitaciones libres</option>';
      selector.disabled = true;
      mensaje.textContent = "No hay habitaciones libres para las fechas seleccionadas.";
      return;
    }

    selector.innerHTML = '<option value="">Selecciona una habitación</option>' + libres.map((room) =>
      `<option value="${room.id_habitacion}">${escapar(room.numero_habitacion)} · ${escapar(room.tipo)} · ${dinero(room.precio_noche)}/noche</option>`).join("");
    selector.disabled = false;
    const conservaSeleccion = libres.some((room) => String(room.id_habitacion) === seleccionAnterior);
    if (conservaSeleccion) {
      selector.value = seleccionAnterior;
      habitacionSeleccionada = seleccionAnterior;
      mensaje.textContent = "La habitación seleccionada sigue libre para esas fechas.";
    } else {
      selector.value = "";
      habitacionSeleccionada = "";
      mensaje.textContent = seleccionAnterior
        ? `La habitación seleccionada ya no está libre para ese rango. Elige otra de las ${libres.length} disponibles.`
        : `${libres.length} habitación(es) libre(s). Selecciona una para continuar.`;
    }
  } catch (error) {
    if (solicitud !== solicitudDisponibilidad) return;
    consultaDisponibilidadEnCurso = false;
    habitacionSeleccionada = "";
    selector.innerHTML = '<option value="">No se pudo consultar disponibilidad</option>';
    selector.disabled = true;
    mostrarError("#booking-message", error);
  }
}

async function cargarReservas() {
  reservasRecepcion = await apiRequest("/reservas/detalle");
  $("#reservations-table").innerHTML = reservasRecepcion.length ? reservasRecepcion.map((r) => {
    const terminal = ["COMPLETADA", "CANCELADA"].includes(r.estado);
    const acciones = terminal
      ? '<span class="hint">Sin acciones</span>'
      : `<button class="btn btn-gold edit-reservation" data-id="${r.id_reserva}" type="button">Editar</button>
         <button class="btn cancel-reservation" data-id="${r.id_reserva}" type="button">Cancelar</button>`;
    return `<tr data-id="${r.id_reserva}">
      <td>#${r.id_reserva}<small class="reception-cell-note">${escapar(r.nombre_huesped || "Huésped")}</small></td>
      <td>${escapar(r.numero_habitacion || "—")}</td>
      <td>${escapar(r.fecha_checkin)}</td><td>${escapar(r.fecha_checkout)}</td>
      <td><span class="pill ${String(r.estado).toLowerCase()}">${escapar(r.estado)}</span></td>
      <td><div class="actions">${acciones}</div></td></tr>`;
  }).join("") : '<tr><td class="empty" colspan="6">No hay reservas registradas.</td></tr>';
}

async function consultarHabitacionesEdicion() {
  if (!reservaEnEdicion) return;
  const entrada = $("#edit-checkin").value;
  const salida = $("#edit-checkout").value;
  const selector = $("#edit-room");
  const mensaje = $("#edit-availability-message");
  const seleccionAnterior = seleccionHabitacionEdicion;
  const solicitud = ++solicitudDisponibilidadEdicion;

  habitacionesDisponiblesEdicion = [];
  rangoEdicionConsultado = "";
  consultaEdicionEnCurso = false;
  if (!entrada || !salida) {
    seleccionHabitacionEdicion = "";
    selector.innerHTML = '<option value="">Selecciona entrada y salida</option>';
    selector.disabled = true;
    mensaje.textContent = "Indica las fechas de entrada y salida.";
    return;
  }
  if (salida <= entrada) {
    seleccionHabitacionEdicion = "";
    selector.innerHTML = '<option value="">Revisa las fechas seleccionadas</option>';
    selector.disabled = true;
    mensaje.textContent = "La fecha de salida debe ser posterior a la fecha de entrada.";
    return;
  }

  consultaEdicionEnCurso = true;
  selector.innerHTML = '<option value="">Consultando disponibilidad…</option>';
  selector.disabled = true;
  mensaje.textContent = "Consultando habitaciones libres para el rango…";
  try {
    const parametros = new URLSearchParams({ entrada, salida });
    const libres = await apiRequest(
      `/reservas/${reservaEnEdicion.id_reserva}/habitaciones-disponibles?${parametros}`
    );
    if (solicitud !== solicitudDisponibilidadEdicion) return;

    habitacionesDisponiblesEdicion = libres;
    rangoEdicionConsultado = `${entrada}|${salida}`;
    consultaEdicionEnCurso = false;
    if (!libres.length) {
      seleccionHabitacionEdicion = "";
      selector.innerHTML = '<option value="">No hay habitaciones libres</option>';
      selector.disabled = true;
      mensaje.textContent = "No hay habitaciones libres para las fechas seleccionadas.";
      return;
    }
    selector.innerHTML = '<option value="">Selecciona una habitación</option>' + libres.map((room) =>
      `<option value="${room.id_habitacion}">${escapar(room.numero_habitacion)} · ${escapar(room.tipo)} · ${dinero(room.precio_noche)}/noche</option>`).join("");
    selector.disabled = false;
    if (libres.some((room) => String(room.id_habitacion) === seleccionAnterior)) {
      selector.value = seleccionAnterior;
      seleccionHabitacionEdicion = seleccionAnterior;
      mensaje.textContent = "La habitación seleccionada sigue libre para esas fechas.";
    } else {
      selector.value = "";
      seleccionHabitacionEdicion = "";
      mensaje.textContent = seleccionAnterior
        ? "La habitación elegida ya no está disponible para este rango; selecciona otra."
        : `${libres.length} habitación(es) libre(s). Selecciona una.`;
    }
  } catch (error) {
    if (solicitud !== solicitudDisponibilidadEdicion) return;
    consultaEdicionEnCurso = false;
    seleccionHabitacionEdicion = "";
    selector.innerHTML = '<option value="">No se pudo consultar disponibilidad</option>';
    selector.disabled = true;
    mostrarError("#edit-availability-message", error);
  }
}

async function abrirEdicionReserva(reserva) {
  reservaEnEdicion = reserva;
  seleccionHabitacionEdicion = String(reserva.id_habitacion);
  $("#reservation-edit-title").textContent = `Editar reserva #${reserva.id_reserva}`;
  $("#edit-checkin").value = reserva.fecha_checkin;
  $("#edit-checkout").value = reserva.fecha_checkout;
  $("#edit-checkout").min = reserva.fecha_checkin;
  const estados = reserva.estado === "PENDIENTE"
    ? ["PENDIENTE", "CONFIRMADA"] : ["CONFIRMADA", "COMPLETADA"];
  $("#edit-state").innerHTML = estados.map((estado) =>
    `<option value="${estado}" ${estado === reserva.estado ? "selected" : ""}>${estado}</option>`).join("");
  $("#edit-error").textContent = "";
  $("#edit-room").innerHTML = '<option value="">Consultando disponibilidad…</option>';
  $("#edit-room").disabled = true;
  $("#reservation-edit-dialog").showModal();
  await consultarHabitacionesEdicion();
}

function limpiarFormularioReserva(
  mensaje = "Formulario limpio. Selecciona las fechas para consultar habitaciones libres.",
  form = $("#reception-booking-form"),
) {
  form.reset();
  activarTabRegistrado();
  $("#booking-checkin").min = hoyISO();
  $("#booking-checkout").min = hoyISO();
  solicitudDisponibilidad += 1;
  habitacionSeleccionada = "";
  habitacionesDisponibles = [];
  rangoConsultado = "";
  consultaDisponibilidadEnCurso = false;
  $("#booking-room").innerHTML = '<option value="">Selecciona las fechas de entrada y salida</option>';
  $("#booking-room").disabled = true;
  $("#booking-message").textContent = mensaje;
}

async function cargarServicios() {
  const services = await apiRequest("/servicios/?solo_activos=true");
  $("#serv-select").innerHTML = services.map((service) =>
    `<option value="${service.id_servicio}">${escapar(service.nombre_servicio)} · ${dinero(service.precio)}</option>`).join("");
}

async function iniciarReservas() {
  await cargarFormularioReserva();
  await Promise.all([cargarReservas(), cargarServicios()]);
  $("#reception-booking-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const feedback = $("#booking-message");
    const datos = {
      id_habitacion: Number($("#booking-room").value),
      fecha_checkin: $("#booking-checkin").value,
      fecha_checkout: $("#booking-checkout").value,
      cantidad_adultos: Number($("#booking-adults").value),
      cantidad_ninos: Number($("#booking-children").value)
    };
    if (!datos.fecha_checkin || !datos.fecha_checkout) {
      feedback.textContent = "Indica las fechas de entrada y salida para consultar disponibilidad.";
      return;
    }
    if (datos.fecha_checkout <= datos.fecha_checkin) {
      feedback.textContent = "La fecha de salida debe ser posterior a la fecha de entrada.";
      return;
    }
    if (consultaDisponibilidadEnCurso) {
      feedback.textContent = "Espera a que termine la consulta de disponibilidad.";
      return;
    }
    if (rangoConsultado !== `${datos.fecha_checkin}|${datos.fecha_checkout}`) {
      feedback.textContent = "Consulta la disponibilidad del rango antes de crear la reserva.";
      return;
    }
    if (!datos.id_habitacion) {
      feedback.textContent = habitacionesDisponibles.length
        ? "Selecciona una habitación libre para las fechas elegidas."
        : "No hay habitaciones libres para las fechas seleccionadas.";
      return;
    }
    if (!habitacionesDisponibles.some((room) => room.id_habitacion === datos.id_habitacion)) {
      feedback.textContent = "La habitación seleccionada ya no aparece disponible. Consulta de nuevo el rango.";
      return;
    }
    let result;
    try {
      const parametros = new URLSearchParams({
        entrada: datos.fecha_checkin,
        salida: datos.fecha_checkout,
      });
      const libres = await apiRequest(`/habitaciones/disponibles?${parametros}`, { auth: false });
      if (!libres.some((room) => room.id_habitacion === datos.id_habitacion)) {
        throw new Error("La habitación ya no está libre para esas fechas. Consulta el rango y selecciona otra.");
      }
      if (document.querySelector('[data-guest-mode="walkin"].is-active')) {
        result = await apiRequest("/reservas/presencial", { method: "POST", body: jsonBody({
          ...datos,
          nombre_completo: $("#walkin-name").value.trim(),
          documento_identidad: $("#walkin-document").value.trim(),
          telefono: $("#walkin-phone").value.trim(),
          email: $("#walkin-email").value.trim() || null
        }) });
      } else {
        result = await apiRequest("/reservas/", { method: "POST", body: jsonBody({
          ...datos, id_huesped: Number($("#booking-guest").value), estado: "CONFIRMADA"
        }) });
      }
    } catch (error) {
      feedback.textContent = error.message;
      return;
    }

    const confirmacion = `Reserva registrada correctamente: #${result.reserva.id_reserva}, ${result.noches} noche(s), ${dinero(result.costo_estadia)}.`;
    limpiarFormularioReserva(confirmacion, form);
    try {
      await cargarReservas();
    } catch (error) {
      feedback.textContent = `${confirmacion} No se pudo actualizar la tabla: ${error.message}`;
    }
  });
  $("#booking-clear").addEventListener("click", () => limpiarFormularioReserva());
  $("#edit-checkin").addEventListener("change", () => {
    $("#edit-checkout").min = $("#edit-checkin").value;
    consultarHabitacionesEdicion();
  });
  $("#edit-checkout").addEventListener("change", consultarHabitacionesEdicion);
  $("#edit-room").addEventListener("change", (event) => {
    seleccionHabitacionEdicion = event.currentTarget.value;
  });
  $("#reservation-edit-dialog").addEventListener("close", () => {
    solicitudDisponibilidadEdicion += 1;
    consultaEdicionEnCurso = false;
    reservaEnEdicion = null;
  });
  $("#reservation-edit-close").addEventListener("click", () => $("#reservation-edit-dialog").close());
  $("#reservation-edit-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!reservaEnEdicion) return;
    const entrada = $("#edit-checkin").value;
    const salida = $("#edit-checkout").value;
    const idHabitacion = Number($("#edit-room").value);
    const mensaje = $("#edit-error");
    mensaje.textContent = "";
    if (!entrada || !salida) {
      mensaje.textContent = "Indica las fechas de entrada y salida.";
      return;
    }
    if (salida <= entrada) {
      mensaje.textContent = "La fecha de salida debe ser posterior a la fecha de entrada.";
      return;
    }
    if (consultaEdicionEnCurso) {
      mensaje.textContent = "Espera a que termine la consulta de disponibilidad.";
      return;
    }
    if (rangoEdicionConsultado !== `${entrada}|${salida}`) {
      mensaje.textContent = "Consulta la disponibilidad antes de guardar.";
      return;
    }
    if (!idHabitacion || !habitacionesDisponiblesEdicion.some((room) => room.id_habitacion === idHabitacion)) {
      mensaje.textContent = "Selecciona una habitación libre para esas fechas.";
      return;
    }
    const idReserva = reservaEnEdicion.id_reserva;
    try {
      await apiRequest(`/reservas/${idReserva}/operativa`, {
        method: "PATCH",
        body: jsonBody({
          id_habitacion: idHabitacion,
          fecha_checkin: entrada,
          fecha_checkout: salida,
          estado: $("#edit-state").value,
        }),
      });
      $("#reservation-edit-dialog").close();
      $("#booking-message").textContent = `Reserva #${idReserva} actualizada correctamente.`;
    } catch (error) {
      mensaje.textContent = error.message;
      return;
    }
    try {
      await cargarReservas();
    } catch (error) {
      $("#booking-message").textContent += ` No se pudo actualizar la tabla: ${error.message}`;
    }
  });
  $("#reservations-table").addEventListener("click", async (event) => {
    const editButton = event.target.closest(".edit-reservation");
    const cancelButton = event.target.closest(".cancel-reservation");
    try {
      if (editButton) {
        const reserva = reservasRecepcion.find((item) => item.id_reserva === Number(editButton.dataset.id));
        if (reserva) await abrirEdicionReserva(reserva);
        return;
      }
      if (!cancelButton) return;
      const idReserva = Number(cancelButton.dataset.id);
      if (!confirm(`¿Cancelar la reserva #${idReserva}?`)) return;
      await apiRequest(`/reservas/${idReserva}/estado`, {
        method: "PATCH",
        body: jsonBody({ estado: "CANCELADA" }),
      });
      await cargarReservas();
      $("#booking-message").textContent = `Reserva #${idReserva} cancelada correctamente.`;
    } catch (error) {
      $("#booking-message").textContent = error.message;
    }
  });
  $("#reload-reservations").addEventListener("click", cargarReservas);
  $("#add-service-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const id = $("#serv-reserva").value;
      const result = await apiRequest(`/reservas/${id}/servicios`, { method: "POST", body: jsonBody({ id_servicio: Number($("#serv-select").value), cantidad: Number($("#serv-cantidad").value) }) });
      $("#service-message").textContent = `Servicio agregado. Total actualizado: ${dinero(result.costo_total)}.`;
    } catch (error) { $("#service-message").textContent = error.message; }
  });
}

function activarTabRegistrado() {
  const tab = document.querySelector('[data-guest-mode="registered"]');
  tab?.click();
}

async function iniciarHabitaciones() {
  await cargarInventario("rooms-table");
  const today = hoyISO(); $("#avail-entrada").min = today; $("#avail-salida").min = today;
  $("#avail-entrada").addEventListener("change", (event) => { $("#avail-salida").min = event.currentTarget.value || today; });
  $("#availability-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const from = $("#avail-entrada").value, to = $("#avail-salida").value;
    if (to <= from) { $("#room-message").textContent = "La salida debe ser posterior a la entrada."; return; }
    try {
      const rooms = await apiRequest(`/habitaciones/disponibles?entrada=${from}&salida=${to}`, { auth: false });
      $("#availability-table").innerHTML = rooms.length ? rooms.map((r) => `<tr><td>${escapar(r.numero_habitacion)}</td><td>${escapar(r.tipo)}</td><td>${r.capacidad}</td><td>${dinero(r.precio_noche)} / noche</td></tr>`).join("") : '<tr><td class="empty" colspan="4">No hay habitaciones disponibles en ese rango.</td></tr>';
      $("#room-message").textContent = `${rooms.length} habitación(es) disponible(s).`;
    } catch (error) { mostrarError("#room-message", error); }
  });
}

async function iniciarHuespedes() {
  const cargar = async () => {
    const q = $("#guest-search").value.trim();
    const guests = await apiRequest(`/huespedes/?q=${encodeURIComponent(q)}`);
    $("#guests-table").innerHTML = guests.length ? guests.map((g) => `<tr><td>${escapar(g.nombre_completo)}</td><td>${escapar(g.documento_identidad)}</td><td>${escapar(g.nacionalidad || "—")}</td><td>${escapar(g.telefono || "—")}</td><td>${escapar(g.email || "—")}</td></tr>`).join("") : '<tr><td class="empty" colspan="5">No hay huéspedes que coincidan.</td></tr>';
  };
  await cargar();
  $("#guest-search-button").addEventListener("click", () => cargar().catch((error) => mostrarError("#guest-message", error)));
  $("#guest-search").addEventListener("keydown", (event) => { if (event.key === "Enter") { event.preventDefault(); cargar().catch((error) => mostrarError("#guest-message", error)); } });
  $("#guest-create-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const datos = Object.fromEntries(new FormData(form));
    datos.email = datos.email.trim() || null;
    datos.direccion = datos.direccion.trim();
    try {
      const guest = await apiRequest("/huespedes/presencial", { method: "POST", body: jsonBody(datos) });
      $("#guest-message").textContent = `Huésped ${guest.nombre_completo} registrado sin cuenta web.`;
      form.reset(); form.elements.nacionalidad.value = "Hondureña";
      await cargar();
    } catch (error) { mostrarError("#guest-message", error); }
  });
}

async function consultarCuenta() {
  const id = $("#lookup-reservation-id").value;
  const summary = $("#balance-summary");
  if (!id) return;
  cuentaConsultada = null;
  summary.hidden = true;
  $("#payment-history").innerHTML = '<tr><td class="empty" colspan="5">Consultando pagos de la reserva…</td></tr>';
  $("#payment-lookup-message").textContent = "";
  try {
    const [balance, payments] = await Promise.all([
      apiRequest(`/pagos/reservas/${id}/saldo`), apiRequest(`/pagos/reservas/${id}`)
    ]);
    if ($("#lookup-reservation-id").value !== id) return;
    cuentaConsultada = { id: Number(id), origen: balance.origen, saldo: balance.saldo_pendiente };
    summary.hidden = false;
    summary.innerHTML = `<div><span>Origen</span><strong>${balance.origen === "WEB" ? "Web" : "Presencial"}</strong></div><div><span>Hospedaje</span><strong>${dinero(balance.costo_hospedaje)}</strong></div><div><span>Servicios</span><strong>${dinero(balance.costo_servicios)}</strong></div><div><span>Total</span><strong>${dinero(balance.costo_total)}</strong></div><div><span>Pagado</span><strong>${dinero(balance.total_pagado)}</strong></div><div><span>Saldo</span><strong>${dinero(balance.saldo_pendiente)}</strong></div>`;
    $("#payment-history").innerHTML = payments.length ? payments.map((p) => `<tr><td>${escapar(p.fecha_transaccion)}</td><td>${escapar(p.metodo_pago)}</td><td>${dinero(p.monto_total)}</td><td>${escapar(p.estado)}</td><td>${escapar(p.referencia || "—")}</td></tr>`).join("") : '<tr><td class="empty" colspan="5">Esta reserva no tiene pagos registrados.</td></tr>';
    $("#pago-reserva").value = id;
    $("#payment-lookup-message").textContent = `Saldo de la reserva #${id} consultado.`;
    $("#pago-monto").value = balance.saldo_pendiente > 0 ? balance.saldo_pendiente : "";
    $("#pago-monto").readOnly = balance.origen === "PRESENCIAL" && balance.saldo_pendiente > 0;
    $("#payment-message").textContent = "";
  } catch (error) { mostrarError("#payment-lookup-message", error); }
}

async function iniciarPagos() {
  $("#payment-lookup-form").addEventListener("submit", (event) => { event.preventDefault(); consultarCuenta(); });
  $("#pago-metodo").addEventListener("change", (event) => {
    const card = event.currentTarget.value === "TARJETA";
    $("#pago-tarjeta-fields").hidden = !card;
    $("#pago-marca").required = card; $("#pago-tipo").required = card;
  });
  $("#payment-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const method = $("#pago-metodo").value;
    const idReserva = Number($("#pago-reserva").value);
    const monto = Number($("#pago-monto").value);
    if (!cuentaConsultada || cuentaConsultada.id !== idReserva) {
      $("#payment-message").textContent = "Consulta primero el saldo de esa reserva.";
      return;
    }
    if (!Number.isFinite(monto) || monto <= 0 || monto > cuentaConsultada.saldo) {
      $("#payment-message").textContent = "El monto debe ser mayor a cero y no superar el saldo pendiente.";
      return;
    }
    if (cuentaConsultada.origen === "PRESENCIAL" && Math.abs(monto - cuentaConsultada.saldo) > 0.01) {
      $("#payment-message").textContent = "En reservas presenciales se debe cobrar el saldo completo.";
      return;
    }
    const payload = { monto_total: monto, metodo_pago: method, referencia: "" };
    if (method === "TARJETA") { payload.tipo_tarjeta = $("#pago-tipo").value; payload.marca_tarjeta = $("#pago-marca").value; }
    try {
      const result = await apiRequest(`/pagos/reservas/${idReserva}`, { method: "POST", body: jsonBody(payload) });
      $("#payment-message").textContent = `Pago ${result.pago.id_pago} registrado. Saldo pendiente: ${dinero(result.saldo_pendiente)}.`;
      $("#lookup-reservation-id").value = idReserva;
      await consultarCuenta();
    } catch (error) { mostrarError("#payment-message", error); }
  });
}

const pagina = document.body.dataset.receptionPage;
const configuracion = {
  inicio: ["inicio", "Recepción · Resumen del día", iniciarResumen],
  reservas: ["reservas", "Recepción · Reservas", iniciarReservas],
  habitaciones: ["habitaciones", "Recepción · Habitaciones", iniciarHabitaciones],
  huespedes: ["huespedes", "Recepción · Huéspedes", iniciarHuespedes],
  pagos: ["pagos", "Recepción · Pagos y abonos", iniciarPagos]
};
async function iniciarResumen() {
  await cargarResumen();
  window.setInterval(() => cargarResumen().catch(() => {}), 60000);
}
async function iniciar() {
  if (!configuracion[pagina]) throw new Error("Página de recepción no reconocida.");
  const [activa, titulo, cargar] = configuracion[pagina];
  await iniciarPagina({ activa, titulo, rol: "recepcionista" });
  await cargar();
}
iniciar().catch((error) => {
  clearToken();
  console.error(error);
  window.location.assign("/login.html");
});
