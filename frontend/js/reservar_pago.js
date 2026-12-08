import { apiRequest } from "./api.js";
import {
  buscarHabitaciones,
  buscarServicios,
  dinero,
  limpiarReserva,
  leerReserva,
  rutaReserva,
  verificarTurista,
} from "./reserva-flujo.js";

const form = document.querySelector("#checkout-payment-form");
const submitButton = document.querySelector("#payment-submit");
const message = document.querySelector("#payment-message");
const paymentPage = document.querySelector("#payment-page");
const receipt = document.querySelector("#checkout-receipt");
const cardNumber = document.querySelector("#card-number");
const cardExpiry = document.querySelector("#card-expiry");
const cardCvv = document.querySelector("#card-cvv");
const cardBrand = document.querySelector("#card-brand");
let state = null;
let total = 0;
let submitting = false;

function nights(stay) {
  return Math.round((new Date(`${stay.fecha_checkout}T00:00:00`)
    - new Date(`${stay.fecha_checkin}T00:00:00`)) / 86400000);
}

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function validLuhn(value) {
  const digits = value.replace(/\s+/g, "");
  if (!/^[0-9]{13,19}$/.test(digits)) return false;
  let sum = 0;
  const parity = digits.length % 2;
  for (let index = 0; index < digits.length; index += 1) {
    let digit = Number(digits[index]);
    if (index % 2 === parity) {
      digit *= 2;
      if (digit > 9) digit -= 9;
    }
    sum += digit;
  }
  return sum % 10 === 0;
}

function cardMatchesBrand(digits, brand) {
  if (brand === "VISA") return digits.startsWith("4");
  const prefixTwo = Number(digits.slice(0, 2));
  const prefixFour = Number(digits.slice(0, 4));
  return (prefixTwo >= 51 && prefixTwo <= 55)
    || (prefixFour >= 2221 && prefixFour <= 2720);
}

function expiryIsValid(value) {
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(value)) return false;
  const [year, month] = value.split("-").map(Number);
  const now = new Date();
  return year > now.getFullYear()
    || (year === now.getFullYear() && month >= now.getMonth() + 1);
}

function detailForTransport(item) {
  if (!item.transporte) return "";
  const transport = item.transporte;
  return `<small>${escapeHTML(transport.origen)} → Hotel Real de Nueva Valladolid, Comayagua · ${escapeHTML(transport.fecha_servicio)} ${escapeHTML(transport.hora_servicio)} · ${escapeHTML(transport.tipo_traslado)}</small>`;
}

async function loadSummary() {
  const stay = state.estadia;
  const available = await buscarHabitaciones(
    stay.fecha_checkin,
    stay.fecha_checkout,
    stay.cantidad_adultos,
    stay.cantidad_ninos,
  );
  const roomType = available.find((item) => item.tipo === stay.tipo_habitacion);
  if (!roomType) {
    message.textContent = "Ese tipo de habitación dejó de estar disponible. Vuelve a elegir fechas y habitación.";
    submitButton.disabled = true;
    return;
  }
  const nightsCount = nights(stay);
  const roomTotal = Number(roomType.precio_minimo) * nightsCount;
  const catalog = await buscarServicios();
  let extrasTotal = 0;
  const serviceRows = [];
  for (const selection of state.servicios || []) {
    const service = catalog.find((item) => Number(item.id_servicio) === Number(selection.id_servicio));
    if (!service || service.estado !== "ACTIVO") {
      throw new Error("Uno de los servicios elegidos ya no está disponible. Regresa y actualiza la selección.");
    }
    const subtotal = Number(service.precio) * Number(selection.cantidad);
    extrasTotal += subtotal;
    const isTransport = String(service.categoria).toUpperCase() === "TRANSPORTE";
    serviceRows.push(`<div class="booking-summary-line">
      <span>${escapeHTML(service.nombre_servicio)}${isTransport ? ` · ${selection.cantidad} persona(s)` : ` · ${selection.cantidad} unidad(es)`}${detailForTransport(selection)}</span>
      <strong>${dinero(subtotal)}</strong>
    </div>`);
  }
  total = Math.round((roomTotal + extrasTotal + Number.EPSILON) * 100) / 100;
  document.querySelector("#payment-summary").innerHTML = `
    <div class="booking-summary-line"><span>Habitación ${escapeHTML(stay.tipo_habitacion)} · ${nightsCount} noche(s) · ${stay.fecha_checkin} al ${stay.fecha_checkout}<small>${stay.cantidad_adultos} adulto(s), ${stay.cantidad_ninos} niño(s)</small></span><strong>${dinero(roomTotal)}</strong></div>
    ${serviceRows.length ? serviceRows.join("") : '<p class="form-message">Sin servicios adicionales.</p>'}`;
  document.querySelector("#payment-lodging").textContent = dinero(roomTotal);
  document.querySelector("#payment-services-total").textContent = dinero(extrasTotal);
  document.querySelector("#payment-grand-total").textContent = dinero(total);
  submitButton.disabled = false;
}

function validateCard() {
  const digits = cardNumber.value.replace(/\s+/g, "");
  if (!validLuhn(digits)) {
    throw new Error("Revisa el número de tarjeta; no supera la validación.");
  }
  if (!expiryIsValid(cardExpiry.value)) {
    throw new Error("La fecha de vencimiento no es válida o la tarjeta está vencida.");
  }
  if (!/^[0-9]{3}$/.test(cardCvv.value)) {
    throw new Error("El CVV debe tener exactamente 3 dígitos.");
  }
  if (!cardMatchesBrand(digits, cardBrand.value)) {
    throw new Error("El número ingresado no coincide con la marca seleccionada.");
  }
  return digits;
}

function showReceipt(result) {
  const payment = result.pago;
  document.querySelector("#receipt-reference").textContent = payment.referencia;
  document.querySelector("#receipt-reservation").textContent =
    `RES-${String(result.reserva.id_reserva).padStart(6, "0")}`;
  document.querySelector("#receipt-status").textContent = result.reserva.estado;
  document.querySelector("#receipt-room").textContent =
    `${result.tipo_habitacion} · ${dinero(result.precio_noche)} / noche`;
  document.querySelector("#receipt-amount").textContent = dinero(payment.monto_total);
  document.querySelector("#receipt-method").textContent =
    `Tarjeta ${payment.marca_tarjeta} · ${payment.tipo_tarjeta === "CREDITO" ? "Crédito" : "Débito"}`;
  paymentPage.hidden = true;
  receipt.hidden = false;
  receipt.focus();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (submitting || !form.reportValidity()) return;
  message.textContent = "";
  let digits;
  try {
    digits = validateCard();
  } catch (error) {
    message.textContent = error.message;
    return;
  }

  submitting = true;
  submitButton.disabled = true;
  message.textContent = "Validando tarjeta y registrando la reserva...";
  const stay = state.estadia;
  const servicios = (state.servicios || []).map((item) => ({
    id_servicio: Number(item.id_servicio),
    cantidad: Number(item.cantidad),
    ...(item.transporte ? { transporte: item.transporte } : {}),
  }));
  try {
    const result = await apiRequest("/reservas/mias/checkout", {
      method: "POST",
      body: JSON.stringify({
        tipo_habitacion: stay.tipo_habitacion,
        fecha_checkin: stay.fecha_checkin,
        fecha_checkout: stay.fecha_checkout,
        cantidad_adultos: Number(stay.cantidad_adultos),
        cantidad_ninos: Number(stay.cantidad_ninos),
        servicios,
        pago: {
          numero_tarjeta: digits,
          fecha_vencimiento: cardExpiry.value,
          cvv: cardCvv.value,
          marca_tarjeta: cardBrand.value,
          tipo_tarjeta: document.querySelector("#card-type").value,
        },
      }),
    });
    cardNumber.value = "";
    cardCvv.value = "";
    cardExpiry.value = "";
    showReceipt(result);
    limpiarReserva();
  } catch (error) {
    message.textContent = error.message;
    submitting = false;
    submitButton.disabled = false;
  }
});

document.querySelector("#payment-back").addEventListener("click", () => {
  window.location.assign(rutaReserva("reservar_servicios.html"));
});

async function initialize() {
  let user;
  try {
    user = await verificarTurista();
  } catch (error) {
    message.textContent = `No se pudo verificar la sesión: ${error.message}`;
    submitButton.disabled = true;
    return;
  }
  if (!user) return;
  state = leerReserva();
  if (!state?.estadia) {
    window.location.replace(rutaReserva("reservar_estadia.html"));
    return;
  }
  document.querySelector("#card-expiry").min = new Date().toISOString().slice(0, 7);
  try {
    await loadSummary();
  } catch (error) {
    message.textContent = error.message;
    submitButton.disabled = true;
  }
}

initialize();
