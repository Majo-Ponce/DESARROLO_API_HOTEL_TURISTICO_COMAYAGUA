// Módulo "Resumen / Inicio": indicadores, reservas recientes y actividad del día.
import { getToken } from "./api.js";
import {
  apiRequest, aviso, dinero, escapar, fecha, icono, iniciarPagina,
  jsonBody, marcarPendientes, mensajeError, pill
} from "./admin-common.js";

let panel = null;

function filaReciente(r) {
  const confirmar = r.estado === "PENDIENTE"
    ? `<button class="icon-btn" data-accion="confirmar" data-id="${r.id_reserva}" title="Confirmar">${icono("ok")}</button>` : "";
  return `<tr>
    <td>#${r.id_reserva}</td>
    <td>${escapar(r.nombre_huesped || `Huésped #${r.id_huesped}`)}</td>
    <td>${escapar(r.numero_habitacion || "—")} · ${escapar(r.tipo_habitacion || "")}</td>
    <td>${fecha(r.fecha_checkin)}</td><td>${fecha(r.fecha_checkout)}</td>
    <td>${pill(r.estado)}</td>
    <td><div class="actions">${confirmar}
      <a class="icon-btn" href="/admin_reservas.html?editar=${r.id_reserva}" title="Editar">${icono("editar")}</a>
      <button class="icon-btn danger" data-accion="eliminar" data-id="${r.id_reserva}" title="Eliminar">${icono("borrar")}</button>
    </div></td></tr>`;
}

function dibujar() {
  document.querySelector("#m-ocupacion").textContent = `${panel.ocupacion_porcentaje}%`;
  document.querySelector("#m-ocupacion-detalle").textContent =
    `${panel.habitaciones_ocupadas} de ${panel.total_habitaciones} habitaciones`;
  document.querySelector("#m-llegadas").textContent = panel.llegadas_hoy;
  document.querySelector("#m-pendientes").textContent = panel.reservas_pendientes;
  document.querySelector("#m-ingresos").textContent = dinero(panel.ingresos_estimados);
  marcarPendientes(panel.reservas_pendientes);

  document.querySelector("#tabla-recientes").innerHTML = panel.reservas_recientes.length
    ? panel.reservas_recientes.map(filaReciente).join("")
    : '<tr><td class="empty" colspan="7">Aún no hay reservas registradas.</td></tr>';

  document.querySelector("#tabla-actividad").innerHTML = panel.actividad_hoy.length
    ? panel.actividad_hoy.map((m) => {
      const movimiento = m.fecha_checkin === panel.fecha ? "Entrada (check-in)" : "Salida (check-out)";
      return `<tr><td>#${m.id_reserva}</td><td>${escapar(m.nombre_huesped || "—")}</td>
        <td>${escapar(m.numero_habitacion || "—")}</td><td>${movimiento}</td><td>${pill(m.estado)}</td></tr>`;
    }).join("")
    : '<tr><td class="empty" colspan="5">No hay entradas ni salidas programadas para hoy.</td></tr>';
}

async function cargar() {
  panel = await apiRequest("/reportes/panel");
  dibujar();
}

document.querySelector("#tabla-recientes").addEventListener("click", async (evento) => {
  const boton = evento.target.closest("button[data-accion]");
  if (!boton) return;
  const id = boton.dataset.id;
  try {
    if (boton.dataset.accion === "confirmar") {
      await apiRequest(`/reservas/${id}/estado`, { method: "PATCH", body: jsonBody({ estado: "CONFIRMADA" }) });
      aviso(`Reserva #${id} confirmada.`);
    } else {
      if (!confirm(`¿Eliminar definitivamente la reserva #${id}?`)) return;
      await apiRequest(`/reservas/${id}`, { method: "DELETE" });
      aviso(`Reserva #${id} eliminada.`);
    }
    await cargar();
  } catch (error) {
    aviso(mensajeError(error), "error");
  }
});

async function cargarOcupacion() {
  const meses = await apiRequest("/reportes/ocupacion-mensual?meses=6");
  document.querySelector("#tabla-ocupacion").innerHTML = meses.map((m) => `
    <tr><td>${escapar(m.etiqueta)}</td><td class="num">${m.noches_reservadas}</td>
      <td class="num">${m.noches_disponibles}</td><td class="num">${m.ocupacion_porcentaje}%</td></tr>`).join("");
}

// El CSV requiere el token, así que se descarga con fetch y no con un enlace simple.
document.querySelector("#btn-csv").addEventListener("click", async () => {
  try {
    const respuesta = await fetch("/reportes/resumen/csv", {
      headers: { Authorization: `Bearer ${getToken()}` }
    });
    if (!respuesta.ok) throw new Error(`No se pudo exportar (HTTP ${respuesta.status}).`);
    const enlace = document.createElement("a");
    enlace.href = URL.createObjectURL(await respuesta.blob());
    enlace.download = "reporte_hotel.csv";
    enlace.click();
    URL.revokeObjectURL(enlace.href);
    aviso("Reporte exportado.");
  } catch (error) {
    aviso(mensajeError(error), "error");
  }
});

document.querySelector("#btn-respaldo").addEventListener("click", async () => {
  try {
    const resultado = await apiRequest("/reportes/respaldo", { method: "POST" });
    aviso(`${resultado.mensaje} ${resultado.archivo || ""}`);
  } catch (error) {
    aviso(mensajeError(error), "error");
  }
});

await iniciarPagina({ activa: "inicio", titulo: "Hotel Real de Nueva Valladolid - Comayagua, Honduras" });
Promise.all([cargar(), cargarOcupacion()]).catch((error) => aviso(mensajeError(error), "error"));
