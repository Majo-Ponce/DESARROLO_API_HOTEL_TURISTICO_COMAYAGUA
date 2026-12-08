import {
  buscarServicios,
  dinero,
  guardarReserva,
  leerReserva,
  rutaReserva,
  verificarTurista,
} from "./reserva-flujo.js";

const list = document.querySelector("#booking-service-list");
const transportDetails = document.querySelector("#transport-details");
const originInput = document.querySelector("#transport-origin");
const transportDate = document.querySelector("#transport-date");
const transportTime = document.querySelector("#transport-time");
const transportTrip = document.querySelector("#transport-trip");
const transportNotes = document.querySelector("#transport-notes");
const message = document.querySelector("#services-message");
const continueButton = document.querySelector("#services-continue");
const backButton = document.querySelector("#services-back");
const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
  .toISOString().slice(0, 10);

let state = null;
let stay = null;
let services = [];

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function getSelections() {
  return [...list.querySelectorAll("[data-service-check]:checked")].map((checkbox) => {
    const id = Number(checkbox.dataset.serviceCheck);
    const service = services.find((item) => Number(item.id_servicio) === id);
    const quantity = Number(list.querySelector(`[data-service-quantity="${id}"]`).value);
    const selected = { id_servicio: id, cantidad: quantity };
    if (String(service?.categoria).toUpperCase() === "TRANSPORTE") {
      selected.transporte = {
        origen: originInput.value.trim(),
        fecha_servicio: transportDate.value,
        hora_servicio: transportTime.value,
        tipo_traslado: transportTrip.value,
        notas: transportNotes.value.trim(),
      };
    }
    return selected;
  });
}

function selectedTransport() {
  return [...list.querySelectorAll("[data-service-check]:checked")].some((checkbox) => {
    const service = services.find((item) => Number(item.id_servicio) === Number(checkbox.dataset.serviceCheck));
    return String(service?.categoria).toUpperCase() === "TRANSPORTE";
  });
}

function updatePage() {
  const selections = getSelections();
  const hasTransport = selectedTransport();
  transportDetails.hidden = !hasTransport;
  originInput.required = hasTransport;
  transportDate.required = hasTransport;
  transportTime.required = hasTransport;
  transportDate.min = today;

  const serviceTotal = selections.reduce((sum, item) => {
    const service = services.find((entry) => Number(entry.id_servicio) === item.id_servicio);
    return sum + Number(service?.precio || 0) * item.cantidad;
  }, 0);
  const lodging = Number(stay.precio_noche_estimado) * nights(stay);
  document.querySelector("#services-subtotal").textContent = dinero(serviceTotal);
  document.querySelector("#services-grand-total").textContent = dinero(lodging + serviceTotal);
}

function nights(reservationStay) {
  const from = new Date(`${reservationStay.fecha_checkin}T00:00:00`);
  const to = new Date(`${reservationStay.fecha_checkout}T00:00:00`);
  return Math.max(0, Math.round((to - from) / 86400000));
}

function renderServices() {
  const previous = new Map((state.servicios || []).map((item) => [Number(item.id_servicio), item]));
  list.innerHTML = services.length
    ? services.map((service) => {
      const id = Number(service.id_servicio);
      const isTransport = String(service.categoria).toUpperCase() === "TRANSPORTE";
      const selected = previous.get(id);
      return `<div class="booking-service-option">
        <input id="booking-service-${id}" type="checkbox" data-service-check="${id}" ${selected ? "checked" : ""} aria-label="Agregar ${escapeHTML(service.nombre_servicio)}">
        <label class="booking-service-copy" for="booking-service-${id}">
          <strong>${escapeHTML(service.nombre_servicio)}</strong>
          <small>${escapeHTML(service.categoria)} · ${dinero(service.precio)}${isTransport ? " por persona" : " por unidad"}</small>
        </label>
        <input type="number" min="1" max="50" value="${selected ? selected.cantidad : 0}" data-service-quantity="${id}" aria-label="Cantidad para ${escapeHTML(service.nombre_servicio)}" ${selected ? "" : "disabled"}>
      </div>`;
    }).join("")
    : '<p class="form-message">No hay servicios turísticos activos para agregar.</p>';

  list.querySelectorAll("[data-service-check]").forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      const quantity = list.querySelector(`[data-service-quantity="${checkbox.dataset.serviceCheck}"]`);
      quantity.disabled = !checkbox.checked;
      quantity.value = checkbox.checked
        ? String(Math.max(1, Number(quantity.value) || 0))
        : "0";
      const service = services.find((item) => Number(item.id_servicio) === Number(checkbox.dataset.serviceCheck));
      if (checkbox.checked && String(service?.categoria).toUpperCase() === "TRANSPORTE"
        && !transportDate.value) {
        transportDate.value = stay.fecha_checkin;
      }
      updatePage();
    });
  });
  list.querySelectorAll("[data-service-quantity]").forEach((input) => {
    input.addEventListener("input", updatePage);
  });
  updatePage();
}

function saveAndGo(page) {
  if (page === "reservar_pago.html" && selectedTransport()) {
    if (!originInput.value.trim() || !transportDate.value || !transportTime.value) {
      message.textContent = "Completa origen, fecha y hora del transporte o desmarca ese servicio.";
      transportDetails.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    if (transportDate.value < today) {
      message.textContent = "La fecha del transporte no puede ser anterior a hoy.";
      return;
    }
  }
  const selected = getSelections();
  if (selected.some((item) => !Number.isInteger(item.cantidad) || item.cantidad < 1 || item.cantidad > 50)) {
    message.textContent = "Cada cantidad debe estar entre 1 y 50.";
    return;
  }
  guardarReserva({ ...state, servicios: selected });
  window.location.assign(rutaReserva(page));
}

backButton.addEventListener("click", () => saveAndGo("reservar_estadia.html"));
continueButton.addEventListener("click", () => saveAndGo("reservar_pago.html"));

async function initialize() {
  let user;
  try {
    user = await verificarTurista();
  } catch (error) {
    message.textContent = `No se pudo verificar la sesión: ${error.message}`;
    continueButton.disabled = true;
    return;
  }
  if (!user) return;
  state = leerReserva();
  if (!state?.estadia) {
    window.location.replace(rutaReserva("reservar_estadia.html"));
    return;
  }
  stay = state.estadia;
  document.querySelector("#services-stay-summary").textContent =
    `${stay.tipo_habitacion} · ${stay.fecha_checkin} al ${stay.fecha_checkout} · `
    + `${stay.cantidad_adultos} adulto(s), ${stay.cantidad_ninos} niño(s)`;
  transportDate.min = today;
  try {
    services = await buscarServicios();
    const transportRequested = new URLSearchParams(location.search).get("servicio") === "transporte";
    if (transportRequested && !(state.servicios || []).some((item) => {
      const service = services.find((entry) => Number(entry.id_servicio) === Number(item.id_servicio));
      return String(service?.categoria).toUpperCase() === "TRANSPORTE";
    })) {
      const transportService = services.find((item) => String(item.categoria).toUpperCase() === "TRANSPORTE");
      if (transportService) {
        state.servicios = [...(state.servicios || []), {
          id_servicio: transportService.id_servicio, cantidad: 1,
        }];
      } else {
        message.textContent = "No hay un servicio de transporte activo en este momento.";
      }
    }
    const savedTransport = (state.servicios || []).find((item) => item.transporte)?.transporte;
    if (savedTransport) {
      originInput.value = savedTransport.origen || "";
      transportDate.value = savedTransport.fecha_servicio || "";
      transportTime.value = savedTransport.hora_servicio || "";
      transportTrip.value = savedTransport.tipo_traslado || "IDA";
      transportNotes.value = savedTransport.notas || "";
    }
    renderServices();
  } catch (error) {
    message.textContent = `No se pudieron cargar los servicios: ${error.message}`;
    continueButton.disabled = true;
  }
}

initialize();
