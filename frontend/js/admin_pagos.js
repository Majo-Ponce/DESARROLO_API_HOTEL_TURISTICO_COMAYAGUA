import { apiRequest, aviso, dinero, escapar, fecha, icono, iniciarPagina, jsonBody, mensajeError, pill } from "./admin-common.js";
import { insigniaMetodo, nombreMetodo } from "./pago-visual.js";

const $ = (selector) => document.querySelector(selector);
let pagos = [];
let saldos = [];

function estadoMovimiento(p) {
  if (p.estado_visual === "PENDIENTE") return '<span class="pill pendiente" title="Abono asociado a una reserva pendiente de aprobación">Reserva pendiente</span>';
  return pill(p.estado_visual || p.estado);
}

function filtrosPagos() {
  const params = new URLSearchParams();
  [["metodo", "#filtro-metodo"], ["estado", "#filtro-estado"], ["origen", "#filtro-origen"], ["desde", "#filtro-desde"], ["hasta", "#filtro-hasta"]]
    .forEach(([key, selector]) => { if ($(selector).value) params.set(key, $(selector).value); });
  return params;
}

function dibujarPagos() {
  const pagados = pagos.filter((p) => p.estado === "PAGADO");
  const anulados = pagos.filter((p) => p.estado === "ANULADO");
  $("#m-cobrado").textContent = dinero(pagados.reduce((sum, p) => sum + p.monto_total, 0));
  $("#m-cantidad").textContent = pagados.length + " abono(s) aplicado(s)";
  $("#m-anulado").textContent = dinero(anulados.reduce((sum, p) => sum + p.monto_total, 0));
  $("#m-presencial").textContent = dinero(pagados.filter((p) => p.origen === "PRESENCIAL").reduce((sum, p) => sum + p.monto_total, 0));
  $("#tabla-pagos").innerHTML = pagos.length ? pagos.map((p) => "<tr>" +
    "<td><b>PAG-" + String(p.id_pago).padStart(6, "0") + "</b></td><td>#" + p.id_reserva + "</td>" +
    "<td>" + escapar(p.nombre_huesped || "—") + "</td><td><span class=\"pill\">" + (p.origen === "WEB" ? "Web" : "Presencial") + "</span></td>" +
    "<td>" + insigniaMetodo(p.metodo_pago, p.marca_tarjeta) + " " + escapar(nombreMetodo(p.metodo_pago, p.tipo_tarjeta)) + "</td>" +
    "<td>" + fecha(p.fecha_transaccion) + "</td><td>" + estadoMovimiento(p) + "</td><td class=\"num\">" + dinero(p.monto_total) + "</td>" +
    "<td><div class=\"actions\"><button class=\"icon-btn\" data-comprobante=\"" + p.id_pago + "\" title=\"Ver comprobante\">" + icono("ver") + "</button>" +
    (p.estado === "PAGADO" ? "<button class=\"icon-btn danger\" data-anular=\"" + p.id_pago + "\" title=\"Anular abono\">" + icono("cancelar") + "</button>" : "") +
    "</div></td></tr>").join("") : '<tr><td class="empty" colspan="9">No hay pagos con esos filtros.</td></tr>';
}

function dibujarSaldos() {
  const q = $("#buscar-saldo").value.trim().toLocaleLowerCase("es");
  const origen = $("#saldo-origen").value;
  const lista = saldos.filter((s) => (!origen || s.origen === origen)
    && (!q || (s.id_reserva + " " + s.nombre_huesped + " " + s.numero_habitacion).toLocaleLowerCase("es").includes(q)));
  $("#m-saldo").textContent = dinero(saldos.reduce((sum, s) => sum + s.saldo_pendiente, 0));
  $("#tabla-saldos").innerHTML = lista.length ? lista.map((s) => "<tr>" +
    "<td>#" + s.id_reserva + " · " + escapar(s.nombre_huesped || "Huésped") + "</td>" +
    "<td><span class=\"pill\">" + (s.origen === "WEB" ? "Web" : "Presencial") + "</span></td>" +
    "<td>" + escapar(s.numero_habitacion || "—") + " · " + pill(s.estado_reserva) + "</td>" +
    "<td>" + dinero(s.total) + "</td><td>" + dinero(s.pagado) + "</td><td><b>" + dinero(s.saldo_pendiente) + "</b></td>" +
    '<td><button class="btn btn-gold" type="button" data-registrar="' + s.id_reserva + '">Registrar abono</button></td></tr>').join("")
    : '<tr><td class="empty" colspan="7">No hay saldos pendientes.</td></tr>';
}

async function cargarPagos() {
  pagos = await apiRequest("/pagos/?" + filtrosPagos());
  dibujarPagos();
}
async function cargarSaldos() {
  const params = new URLSearchParams({ q: $("#buscar-saldo").value.trim(), origen: $("#saldo-origen").value });
  saldos = await apiRequest("/pagos/saldos?" + params);
  dibujarSaldos();
}
async function refrescar() { await Promise.all([cargarPagos(), cargarSaldos()]); }

function abrirAbono(saldo) {
  if (!saldo) return;
  $("#form-pago").reset(); $("#pago-error").textContent = "";
  $("#pago-id-reserva").value = saldo.id_reserva;
  $("#pago-monto").max = saldo.saldo_pendiente;
  $("#pago-monto").placeholder = "Saldo disponible " + dinero(saldo.saldo_pendiente);
  $("#pago-contexto").textContent = "Reserva #" + saldo.id_reserva + " · " + saldo.nombre_huesped +
    " · " + (saldo.origen === "WEB" ? "Web" : "Presencial") + " · Saldo " + dinero(saldo.saldo_pendiente);
  actualizarMarca(); $("#dialogo-pago").showModal();
}

function actualizarMarca() {
  const visible = $("#pago-metodo").value === "TARJETA";
  const campo = $("#pago-tarjeta-wrap");
  campo.hidden = !visible;
  campo.style.setProperty("display", visible ? "grid" : "none", visible ? "" : "important");
}

function verComprobante(p) {
  if (!p) return;
  const rows = [
    ["Referencia", "PAG-" + String(p.id_pago).padStart(6, "0")], ["Reserva", "#" + p.id_reserva],
    ["Huésped", p.nombre_huesped || "—"], ["Origen", p.origen === "WEB" ? "Web" : "Presencial"],
    ["Fecha", fecha(p.fecha_transaccion)], ["Método", nombreMetodo(p.metodo_pago, p.tipo_tarjeta) + " · " + (p.marca_tarjeta || "")],
    ["Monto", dinero(p.monto_total)], ["Estado", p.estado_visual === "PENDIENTE" ? "Reserva pendiente de aprobación" : p.estado_visual || p.estado], ["Referencia de operación", p.referencia || "—"]
  ];
  $("#comprobante-datos").innerHTML = rows.map(([label, value]) =>
    "<tr><th>" + escapar(label) + "</th><td>" + escapar(value) + "</td></tr>").join("");
  $("#comprobante-datos").insertAdjacentHTML("afterbegin",
    "<tr><th>Método aceptado</th><td>" + insigniaMetodo(p.metodo_pago, p.marca_tarjeta) +
    " " + escapar(nombreMetodo(p.metodo_pago, p.tipo_tarjeta)) + "</td></tr>");
  $("#dialogo-comprobante").showModal();
}

$("#form-pago").addEventListener("submit", async (event) => {
  event.preventDefault();
  const metodo = $("#pago-metodo").value;
  const monto = Number($("#pago-monto").value);
  const id = Number($("#pago-id-reserva").value);
  if (!Number.isFinite(monto) || monto <= 0 || monto > Number($("#pago-monto").max)) {
    $("#pago-error").textContent = "El monto debe ser mayor a cero y no superar el saldo pendiente."; return;
  }
  try {
    const result = await apiRequest("/pagos/reservas/" + id, { method: "POST", body: jsonBody({
      monto_total: monto, metodo_pago: metodo,
      tipo_tarjeta: metodo === "TARJETA" ? $("#pago-tipo").value : null,
      marca_tarjeta: metodo === "TARJETA" ? $("#pago-marca").value : null,
      referencia: $("#pago-referencia").value.trim()
    }) });
    $("#dialogo-pago").close();
    aviso("Abono PAG-" + String(result.pago.id_pago).padStart(6, "0") + " registrado. Saldo " + dinero(result.saldo_pendiente) + ".");
    await refrescar();
    verComprobante(result.pago);
  } catch (error) { $("#pago-error").textContent = mensajeError(error); }
});

$("#tabla-saldos").addEventListener("click", (event) => {
  const button = event.target.closest("[data-registrar]");
  if (button) abrirAbono(saldos.find((s) => s.id_reserva === Number(button.dataset.registrar)));
});
$("#tabla-pagos").addEventListener("click", async (event) => {
  const receipt = event.target.closest("[data-comprobante]");
  const voidButton = event.target.closest("[data-anular]");
  if (receipt) verComprobante(pagos.find((p) => p.id_pago === Number(receipt.dataset.comprobante)));
  if (voidButton && confirm("¿Anular este abono simulado? El saldo volverá a quedar pendiente.")) {
    try {
      await apiRequest("/pagos/" + voidButton.dataset.anular + "/anular", {
        method: "PATCH", body: jsonBody({ estado: "ANULADO" })
      });
      aviso("Abono anulado y saldo recalculado."); await refrescar();
    } catch (error) { aviso(mensajeError(error), "error"); }
  }
});

$("#pago-metodo").addEventListener("change", actualizarMarca);
$("#pago-cancelar").addEventListener("click", () => $("#dialogo-pago").close());
$("#comprobante-cerrar").addEventListener("click", () => $("#dialogo-comprobante").close());
$("#comprobante-imprimir").addEventListener("click", () => { document.body.classList.add("print-payment-receipt"); window.print(); });
window.addEventListener("afterprint", () => document.body.classList.remove("print-payment-receipt"));
$("#buscar-saldo").addEventListener("input", () => cargarSaldos().catch((e) => aviso(mensajeError(e), "error")));
$("#saldo-origen").addEventListener("change", () => cargarSaldos().catch((e) => aviso(mensajeError(e), "error")));
["#filtro-metodo", "#filtro-estado", "#filtro-origen", "#filtro-desde", "#filtro-hasta"].forEach((selector) =>
  $(selector).addEventListener("change", () => cargarPagos().catch((e) => aviso(mensajeError(e), "error"))));

await iniciarPagina({ activa: "pagos", titulo: "Pagos y saldos" });
refrescar().catch((error) => aviso(mensajeError(error), "error"));
