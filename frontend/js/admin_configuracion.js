import { apiRequest, aviso, iniciarPagina, jsonBody, mensajeError } from "./admin-common.js";

const $ = (selector) => document.querySelector(selector);

function dibujar(datos) {
  $("#hotel-nombre").value = datos.hotel_nombre || "";
  $("#hotel-ubicacion").value = datos.ubicacion || "";
  $("#hotel-telefono").value = datos.telefono || "";
  $("#hotel-email").value = datos.email || "";
  $("#hotel-checkin").value = datos.hora_checkin || "14:00";
  $("#hotel-checkout").value = datos.hora_checkout || "11:00";
  $("#hotel-impuesto").value = Number(datos.impuesto_porcentaje || 0);
}

async function cargar() { dibujar(await apiRequest("/configuracion/")); }

$("#form-configuracion").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("#config-error").textContent = "";
  const datos = {
    hotel_nombre: $("#hotel-nombre").value.trim(), ubicacion: $("#hotel-ubicacion").value.trim(),
    telefono: $("#hotel-telefono").value.trim(), email: $("#hotel-email").value.trim(),
    hora_checkin: $("#hotel-checkin").value, hora_checkout: $("#hotel-checkout").value,
    impuesto_porcentaje: Number($("#hotel-impuesto").value)
  };
  if (!datos.hotel_nombre || !datos.ubicacion || !datos.hora_checkin || !datos.hora_checkout) {
    $("#config-error").textContent = "Completa nombre, ubicación y horarios.";
    return;
  }
  if (datos.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(datos.email)) {
    $("#config-error").textContent = "Ingresa un correo de contacto válido.";
    return;
  }
  try {
    dibujar(await apiRequest("/configuracion/", { method: "PUT", body: jsonBody(datos) }));
    aviso("Configuración guardada.");
  } catch (error) { $("#config-error").textContent = mensajeError(error); }
});

await iniciarPagina({ activa: "configuracion", titulo: "Configuración del hotel" });
cargar().catch((error) => aviso(mensajeError(error), "error"));
