import { getToken } from "./api.js";
import { apiRequest, aviso, dinero, escapar, iniciarPagina, mensajeError } from "./admin-common.js";

const $ = (selector) => document.querySelector(selector);
const hoy = new Date();
const iso = (d) => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
$("#reporte-hasta").value = iso(hoy);
$("#reporte-desde").value = iso(new Date(hoy.getFullYear(), hoy.getMonth(), 1));

function filas(selector, datos, columnas, empty) {
  $(selector).innerHTML = datos.length ? datos.map((fila) => "<tr>" + columnas.map((col) =>
    "<td" + (col.num ? ' class="num"' : "") + ">" + col.render(fila) + "</td>").join("") + "</tr>").join("")
    : '<tr><td class="empty" colspan="' + columnas.length + '">' + empty + "</td></tr>";
}

function pintar(r) {
  $("#r-ocupacion").textContent = r.ocupacion.porcentaje + "%";
  $("#r-noches").textContent = r.ocupacion.noches_ocupadas + " noches ocupadas";
  $("#r-disponibles").textContent = r.ocupacion.noches_disponibles;
  const cobrado = r.metodos_pago.filter((p) => p.estado === "PAGADO").reduce((sum, p) => sum + p.monto, 0);
  $("#r-cobrado").textContent = dinero(cobrado);
  filas("#tabla-habitaciones", r.habitaciones, [
    { render: (x) => escapar(x.numero_habitacion) }, { render: (x) => escapar(x.tipo) },
    { num: true, render: (x) => dinero(x.ingreso_estimado) }
  ], "Sin noches reservadas en el rango.");
  filas("#tabla-servicios", r.servicios, [
    { render: (x) => escapar(x.nombre_servicio) }, { render: (x) => escapar(x.categoria) },
    { num: true, render: (x) => dinero(x.ingreso) }
  ], "Sin servicios solicitados en el rango.");
  filas("#tabla-metodos", r.metodos_pago, [
    { render: (x) => escapar(x.metodo_pago + (x.tipo_tarjeta ? " · " + x.tipo_tarjeta : "") + (x.marca_tarjeta ? " · " + x.marca_tarjeta : "")) },
    { render: (x) => escapar(x.estado) }, { render: (x) => x.cantidad },
    { num: true, render: (x) => dinero(x.monto) }
  ], "Sin pagos en el rango.");
  filas("#tabla-origenes", r.origenes, [
    { render: (x) => x.origen === "WEB" ? "Web" : "Presencial" },
    { render: (x) => x.reservas }, { render: (x) => x.abonos },
    { num: true, render: (x) => dinero(x.cobrado) }
  ], "Sin movimientos para comparar.");
  filas("#tabla-estados", r.estados_reserva, [
    { render: (x) => escapar(x.estado) }, { render: (x) => x.cantidad }
  ], "Sin reservas creadas en el período.");
}

function query() {
  const params = new URLSearchParams({ desde: $("#reporte-desde").value, hasta: $("#reporte-hasta").value });
  return params;
}

async function cargar() {
  $("#reporte-error").textContent = "";
  const desde = $("#reporte-desde").value;
  const hasta = $("#reporte-hasta").value;
  if (!desde || !hasta || desde > hasta) { $("#reporte-error").textContent = "Revisa el rango de fechas."; return; }
  try { pintar(await apiRequest("/reportes/operativo?" + query())); }
  catch (error) { $("#reporte-error").textContent = mensajeError(error); }
}

$("#filtro-fechas").addEventListener("submit", (event) => { event.preventDefault(); cargar(); });
$("#btn-csv").addEventListener("click", async () => {
  try {
    const response = await fetch("/reportes/operativo/csv?" + query(), { headers: { Authorization: "Bearer " + getToken() } });
    if (!response.ok) throw new Error("No se pudo exportar el reporte (HTTP " + response.status + ").");
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a"); link.href = url; link.download = "reporte_operativo.csv"; link.click();
    URL.revokeObjectURL(url); aviso("Reporte CSV compatible con Excel descargado.");
  } catch (error) { aviso(mensajeError(error), "error"); }
});
$("#btn-imprimir").addEventListener("click", () => { document.body.classList.add("print-report"); window.print(); });
window.addEventListener("afterprint", () => document.body.classList.remove("print-report"));

await iniciarPagina({ activa: "reportes", titulo: "Reportes del hotel" });
cargar();
