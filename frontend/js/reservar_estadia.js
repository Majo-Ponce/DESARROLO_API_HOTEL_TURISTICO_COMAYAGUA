import {
  buscarHabitaciones,
  dinero,
  guardarReserva,
  leerReserva,
  rutaReserva,
  verificarTurista,
} from "./reserva-flujo.js";

const form = document.querySelector("#stay-form");
const checkin = document.querySelector("#stay-checkin");
const checkout = document.querySelector("#stay-checkout");
const roomType = document.querySelector("#stay-room-type");
const adults = document.querySelector("#stay-adults");
const children = document.querySelector("#stay-children");
const availability = document.querySelector("#stay-availability");
const message = document.querySelector("#stay-message");
const addServices = document.querySelector("#stay-add-services");
const skipServices = document.querySelector("#stay-skip-services");
const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
  .toISOString().slice(0, 10);

let availableTypes = [];
let availabilityRequest = 0;

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function refreshActions() {
  const valid = checkin.value && checkout.value > checkin.value
    && availableTypes.some((item) => item.tipo === roomType.value);
  addServices.disabled = !valid;
  skipServices.disabled = !valid;
}

function renderTypes(types) {
  const selected = roomType.value;
  availableTypes = types;
  roomType.innerHTML = `<option value="">${types.length ? "Selecciona un tipo" : "No hay tipos disponibles"}</option>`
    + types.map((item) => {
      const precio = Number(item.precio_minimo) === Number(item.precio_maximo)
        ? dinero(item.precio_minimo)
        : `Desde ${dinero(item.precio_minimo)}`;
      const capacidad = item.capacidad_minima === item.capacidad_maxima
        ? `hasta ${item.capacidad_maxima} persona(s)`
        : `${item.capacidad_minima}–${item.capacidad_maxima} persona(s)`;
      return `<option value="${escapeHTML(item.tipo)}">${escapeHTML(item.tipo)} · ${precio} / noche · ${capacidad}</option>`;
    }).join("");
  roomType.disabled = !types.length;
  if (types.some((item) => item.tipo === selected)) roomType.value = selected;
  else roomType.value = "";
  refreshActions();
}

async function updateAvailability() {
  const requestId = ++availabilityRequest;
  const wasSelected = roomType.value;
  if (!checkin.value || !checkout.value) {
    renderTypes([]);
    roomType.options[0].textContent = "Elige fechas para consultar disponibilidad";
    availability.textContent = "Indica las fechas para consultar tipos disponibles.";
    return;
  }
  if (checkout.value <= checkin.value) {
    renderTypes([]);
    availability.textContent = "La fecha de salida debe ser posterior a la de entrada.";
    return;
  }

  availability.textContent = "Consultando disponibilidad...";
  try {
    const types = await buscarHabitaciones(
      checkin.value, checkout.value, adults.value, children.value,
    );
    if (requestId !== availabilityRequest) return;
    renderTypes(types);
    if (types.some((item) => item.tipo === wasSelected)) {
      availability.textContent = "El tipo seleccionado continúa disponible para estas fechas.";
    } else if (wasSelected) {
      availability.textContent = "El tipo elegido ya no está disponible; selecciona otro tipo.";
    } else {
      availability.textContent = types.length
        ? "Elige un tipo disponible para estas fechas y cantidad de personas."
        : "No hay habitaciones disponibles para estas fechas y cantidad de personas.";
    }
  } catch (error) {
    if (requestId === availabilityRequest) {
      renderTypes([]);
      availability.textContent = error.message;
    }
  }
}

function readStay() {
  const selected = availableTypes.find((item) => item.tipo === roomType.value);
  if (!selected) return null;
  return {
    fecha_checkin: checkin.value,
    fecha_checkout: checkout.value,
    tipo_habitacion: selected.tipo,
    cantidad_adultos: Number(adults.value),
    cantidad_ninos: Number(children.value),
    precio_noche_estimado: Number(selected.precio_minimo),
  };
}

function continueTo(page, clearServices) {
  const stay = readStay();
  if (!stay || !form.reportValidity()) {
    message.textContent = "Completa fechas, tipo de habitación y cantidad de huéspedes.";
    return;
  }
  const previous = leerReserva() || {};
  const next = { ...previous, estadia: stay };
  if (clearServices) {
    next.servicios = [];
    next.transporte = null;
  }
  guardarReserva(next);
  window.location.assign(rutaReserva(page));
}

form.addEventListener("submit", (event) => event.preventDefault());
checkin.min = today;
checkout.min = today;
checkin.addEventListener("change", () => {
  checkout.min = checkin.value || today;
  if (checkout.value && checkout.value <= checkin.value) checkout.value = "";
  updateAvailability();
});
checkout.addEventListener("change", updateAvailability);
adults.addEventListener("change", updateAvailability);
children.addEventListener("change", updateAvailability);
roomType.addEventListener("change", refreshActions);
addServices.addEventListener("click", () => continueTo("reservar_servicios.html", false));
skipServices.addEventListener("click", () => continueTo("reservar_pago.html", true));

async function initialize() {
  let user;
  try {
    user = await verificarTurista();
  } catch (error) {
    availability.textContent = `No se pudo verificar la sesión: ${error.message}`;
    return;
  }
  if (!user) return;
  const state = leerReserva();
  if (state?.estadia) {
    checkin.value = state.estadia.fecha_checkin || "";
    checkout.value = state.estadia.fecha_checkout || "";
    adults.value = state.estadia.cantidad_adultos || 1;
    children.value = state.estadia.cantidad_ninos || 0;
  }
  const preferredType = new URLSearchParams(location.search).get("tipo")
    || state?.estadia?.tipo_habitacion || "";
  if (checkin.value) checkout.min = checkin.value;
  if (checkin.value && checkout.value) {
    await updateAvailability();
    if (availableTypes.some((item) => item.tipo === preferredType)) {
      roomType.value = preferredType;
      refreshActions();
    }
  } else {
    renderTypes([]);
  }
}

initialize();
