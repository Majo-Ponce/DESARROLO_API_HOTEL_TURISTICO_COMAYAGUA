import { apiRequest, clearToken, getToken, jsonBody } from "./api.js";

import { insigniaMetodo, nombreMetodo } from "./pago-visual.js";

const message = document.querySelector("#page-message");
const escapeHTML = (value) => String(value ?? "").replace(/[&<>"']/g, (character) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[character]);
const money = (value) => new Intl.NumberFormat("es-HN", {
  style: "currency", currency: "HNL", maximumFractionDigits: 2
}).format(value || 0);
const localToday = new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
  .toISOString()
  .slice(0, 10);

let reservations = [];
let activeReservationId = null;
let servicesCatalog = [];

async function loadServiceOptions() {
  servicesCatalog = await apiRequest("/servicios/?solo_activos=true", { auth: false });
  const select = document.querySelector("#service-select");
  select.innerHTML = servicesCatalog
    .map((servicio) => `<option value="${servicio.id_servicio}">${escapeHTML(servicio.nombre_servicio)} · ${money(servicio.precio)}</option>`)
    .join("");
  actualizarCamposTransporteServicio();
}

function actualizarCamposTransporteServicio() {
  const serviceId = Number(document.querySelector("#service-select").value);
  const servicio = servicesCatalog.find((item) => item.id_servicio === serviceId);
  const mostrar = String(servicio?.categoria || "").toUpperCase() === "TRANSPORTE";
  const details = document.querySelector("#account-transport-details");
  details.hidden = !mostrar;
  for (const id of ["account-transport-origin", "account-transport-date", "account-transport-time"]) {
    const input = document.querySelector(`#${id}`);
    input.required = mostrar;
    if (id === "account-transport-date") input.min = localToday;
  }
}

async function loadReservations() {
  reservations = await apiRequest("/reservas/mias");
  document.querySelector("#reservations-table").innerHTML = reservations.length
    ? reservations.map((reservation) => `
      <tr>
        <td>RES-${String(reservation.id_reserva).padStart(6, "0")}</td>
        <td>#${reservation.id_habitacion}</td>
        <td>${escapeHTML(reservation.fecha_checkin)}</td>
        <td>${escapeHTML(reservation.fecha_checkout)}</td>
        <td>${escapeHTML(reservation.estado)}</td>
        <td>
          <button class="text-button" type="button" data-detail="${reservation.id_reserva}">Ver detalle</button>
          ${["PENDIENTE", "CONFIRMADA"].includes(reservation.estado)
            ? `<button class="text-button" type="button" data-cancel="${reservation.id_reserva}">Cancelar</button>`
            : ""}
        </td>
      </tr>`).join("")
    : '<tr><td colspan="6">Todavía no tienes reservas.</td></tr>';
}

async function loadDetail(idReserva) {
  activeReservationId = idReserva;
  document.querySelector("#detail-section").hidden = false;
  document.querySelector("#detail-id").textContent = idReserva;

  const [servicios, saldo, pagos] = await Promise.all([
    apiRequest(`/reservas/${idReserva}/servicios`),
    apiRequest(`/pagos/reservas/${idReserva}/saldo`),
    apiRequest(`/pagos/reservas/${idReserva}`)
  ]);

  document.querySelector("#services-table").innerHTML = servicios.length
    ? servicios.map((servicio) => `
      <tr>
        <td>${escapeHTML(servicio.nombre_servicio)}</td>
        <td>${escapeHTML(servicio.categoria)}</td>
        <td>${servicio.cantidad}</td>
        <td>${servicio.transporte
          ? `${escapeHTML(servicio.transporte.origen)} → ${escapeHTML(servicio.transporte.destino)} · ${escapeHTML(servicio.transporte.fecha_servicio)} ${escapeHTML(servicio.transporte.hora_servicio)} · ${escapeHTML(servicio.transporte.tipo_traslado)}`
          : "—"}</td>
        <td>${money(servicio.costo_total)}</td>
        <td><button class="text-button" type="button" data-remove-service="${servicio.id_reserva_servicio}">Quitar</button></td>
      </tr>`).join("")
    : '<tr><td colspan="6">Sin servicios agregados.</td></tr>';

  document.querySelector("#cost-room").textContent = money(saldo.costo_hospedaje);
  document.querySelector("#cost-services").textContent = money(saldo.costo_servicios);
  document.querySelector("#cost-total").textContent = money(saldo.costo_total);
  document.querySelector("#cost-pending").textContent = money(saldo.saldo_pendiente);

  document.querySelector("#payments-table").innerHTML = pagos.length
    ? pagos.map((pago) => `
      <tr><td>${escapeHTML(pago.fecha_transaccion)}</td><td>${money(pago.monto_total)}</td>
        <td>${insigniaMetodo(pago.metodo_pago, pago.marca_tarjeta)} ${escapeHTML(nombreMetodo(pago.metodo_pago, pago.tipo_tarjeta))}</td>
        <td>${escapeHTML(pago.estado)}</td><td>${escapeHTML(pago.referencia || "—")}</td></tr>`).join("")
    : '<tr><td colspan="5">Sin pagos registrados.</td></tr>';

  const reserva = reservations.find((item) => item.id_reserva === idReserva);
  const puedePagar = saldo.saldo_pendiente > 0 && reserva
    && ["CONFIRMADA", "COMPLETADA"].includes(reserva.estado);
  document.querySelector("#payment-form").hidden = !puedePagar;
  document.querySelector("#payment-amount").value = money(saldo.saldo_pendiente);
  document.querySelector("#payment-message").textContent = reserva?.estado === "PENDIENTE"
    ? "Podrás registrar el abono cuando la reserva sea confirmada." : "";
}

function actualizarMarcaPago() {
  const conTarjeta = document.querySelector("#payment-method").value === "TARJETA";
  const wrap = document.querySelector("#payment-brand-wrap");
  wrap.hidden = !conTarjeta;
  wrap.style.setProperty("display", conTarjeta ? "grid" : "none", conTarjeta ? "" : "important");
}

document.querySelector("#payment-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!activeReservationId) return;
  const formElement = event.currentTarget;
  const form = new FormData(formElement);
  const metodo = String(form.get("metodo_pago"));
  const payload = {
    metodo_pago: metodo,
    tipo_tarjeta: metodo === "TARJETA" ? String(form.get("tipo_tarjeta")) : null,
    marca_tarjeta: metodo === "TARJETA" ? String(form.get("marca_tarjeta")) : null,
  };
  const feedback = document.querySelector("#payment-message");
  document.querySelector("#account-payment-receipt").hidden = true;
  try {
    const result = await apiRequest(`/pagos/reservas/${activeReservationId}/pagar-total`, {
      method: "POST", body: jsonBody(payload)
    });
    const pago = result.pago;
    document.querySelector("#account-payment-code").textContent = pago.referencia;
    document.querySelector("#account-payment-reservation").textContent = `#${activeReservationId}`;
    document.querySelector("#account-payment-icon").innerHTML = insigniaMetodo(metodo, payload.marca_tarjeta);
    document.querySelector("#account-payment-method").textContent = nombreMetodo(metodo, payload.tipo_tarjeta);
    document.querySelector("#account-payment-amount").textContent = money(pago.monto_total);
    document.querySelector("#account-payment-balance").textContent = money(result.saldo_pendiente);
    document.querySelector("#account-payment-status").textContent = `Registrado · ${pago.estado}`;
    document.querySelector("#account-payment-receipt").hidden = false;
    document.querySelector("#account-payment-receipt").focus();
    formElement.reset();
    actualizarMarcaPago();
    await loadDetail(activeReservationId);
    feedback.textContent = "Pago total simulado registrado correctamente.";
  } catch (error) { feedback.textContent = error.message; }
});

document.querySelector("#payment-method").addEventListener("change", actualizarMarcaPago);
document.querySelector("#account-payment-print").addEventListener("click", () => {
  document.body.classList.add("print-payment-receipt");
  window.print();
});
window.addEventListener("afterprint", () => document.body.classList.remove("print-payment-receipt"));

document.querySelector("#reservations-table").addEventListener("click", async (event) => {
  const detailButton = event.target.closest("[data-detail]");
  const cancelButton = event.target.closest("[data-cancel]");
  if (detailButton) {
    document.querySelector("#account-payment-receipt").hidden = true;
    await loadDetail(Number(detailButton.dataset.detail));
  } else if (cancelButton) {
    if (!confirm("¿Deseas cancelar esta reserva?")) return;
    try {
      await apiRequest(`/reservas/mias/${cancelButton.dataset.cancel}/cancelar`, { method: "POST" });
      await loadReservations();
    } catch (error) {
      message.textContent = error.message;
    }
  }
});

document.querySelector("#add-service-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!event.currentTarget.reportValidity()) return;
  const feedback = document.querySelector("#add-service-message");
  if (!activeReservationId) {
    feedback.textContent = "Elige primero una reserva.";
    return;
  }
  const data = Object.fromEntries(new FormData(event.currentTarget));
  const servicio = servicesCatalog.find(
    (item) => item.id_servicio === Number(data.id_servicio),
  );
  const payload = {
    id_servicio: Number(data.id_servicio),
    cantidad: Number(data.cantidad),
  };
  if (String(servicio?.categoria || "").toUpperCase() === "TRANSPORTE") {
    payload.transporte = {
      origen: document.querySelector("#account-transport-origin").value.trim(),
      fecha_servicio: document.querySelector("#account-transport-date").value,
      hora_servicio: document.querySelector("#account-transport-time").value,
      tipo_traslado: document.querySelector("#account-transport-trip").value,
      notas: document.querySelector("#account-transport-notes").value.trim(),
    };
  }
  try {
    await apiRequest(`/reservas/${activeReservationId}/servicios`, {
      method: "POST",
      body: jsonBody(payload)
    });
    feedback.textContent = "Servicio agregado.";
    await loadDetail(activeReservationId);
  } catch (error) {
    feedback.textContent = error.message;
  }
});

document.querySelector("#service-select").addEventListener("change", actualizarCamposTransporteServicio);

document.querySelector("#services-table").addEventListener("click", async (event) => {
  const removeButton = event.target.closest("[data-remove-service]");
  if (!removeButton || !activeReservationId) return;
  try {
    await apiRequest(`/reservas/${activeReservationId}/servicios/${removeButton.dataset.removeService}`, {
      method: "DELETE"
    });
    await loadDetail(activeReservationId);
  } catch (error) {
    message.textContent = error.message;
  }
});

document.querySelector("#logout").addEventListener("click", () => {
  clearToken();
  window.location.assign("/");
});

async function initialize() {
  if (!getToken()) throw new Error("Inicia sesión para continuar.");
  const user = await apiRequest("/auth/me");
  if (user.rol !== "turista") throw new Error("Esta sección es solo para cuentas de turista.");
  document.querySelector("#guest-identity").textContent = `${user.nombre} · ${user.email}`;
  await loadServiceOptions();
  await loadReservations();
}

initialize().catch((error) => {
  clearToken();
  message.textContent = error.message;
  window.setTimeout(() => window.location.assign("/cuenta.html"), 1200);
});

