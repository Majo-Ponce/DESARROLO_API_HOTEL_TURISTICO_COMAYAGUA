// Módulo "Huéspedes": directorio con búsqueda, CRUD y ficha con historial de reservas.
// Las validaciones definitivas (documento y correo únicos, formato) las hace el backend.
import {
  apiRequest, aviso, escapar, fecha, icono, iniciarPagina, jsonBody, mensajeError, pill
} from "./admin-common.js";

const $ = (selector) => document.querySelector(selector);
let huespedes = [];
let temporizador = null;

// ---------- Lectura ----------
async function cargar() {
  const q = encodeURIComponent($("#buscar").value.trim());
  huespedes = await apiRequest(`/huespedes/?q=${q}`);
  $("#conteo").textContent = `${huespedes.length} huésped(es)`;
  $("#tabla").innerHTML = huespedes.length ? huespedes.map((h) => `
    <tr>
      <td><b>${escapar(h.nombre_completo)}</b></td>
      <td>${escapar(h.documento_identidad)}</td>
      <td>${escapar(h.nacionalidad || "—")}</td>
      <td>${escapar(h.email || "—")}</td>
      <td>${escapar(h.telefono || "—")}</td>
      <td>${h.total_reservas} <span class="hint">(${h.reservas_activas} activa(s))</span></td>
      <td>${h.tiene_cuenta ? '<span class="pill activo">Con cuenta</span>' : '<span class="hint">Sin cuenta</span>'}</td>
      <td><div class="actions">
        <button class="icon-btn" data-accion="ficha" data-id="${h.id_huesped}" title="Ver ficha e historial">${icono("ver")}</button>
        <button class="icon-btn" data-accion="editar" data-id="${h.id_huesped}" title="Editar">${icono("editar")}</button>
        <button class="icon-btn danger" data-accion="eliminar" data-id="${h.id_huesped}" title="Eliminar">${icono("borrar")}</button>
      </div></td>
    </tr>`).join("")
    : '<tr><td class="empty" colspan="8">No hay huéspedes que coincidan.</td></tr>';
}

// ---------- Crear / editar ----------
const dialogo = $("#dialogo");

function abrirFormulario(huesped = null) {
  $("#form").reset();
  $("#f-error").textContent = "";
  $("#dialogo-titulo").textContent = huesped ? `Editar huésped #${huesped.id_huesped}` : "Nuevo huésped";
  $("#f-id").value = huesped?.id_huesped ?? "";
  if (huesped) {
    $("#f-nombre").value = huesped.nombre_completo;
    $("#f-documento").value = huesped.documento_identidad;
    $("#f-nacionalidad").value = huesped.nacionalidad || "";
    $("#f-email").value = huesped.email || "";
    $("#f-telefono").value = huesped.telefono || "";
    $("#f-direccion").value = huesped.direccion || "";
  }
  dialogo.showModal();
}

$("#form").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const datos = {
    nombre_completo: $("#f-nombre").value.trim(),
    documento_identidad: $("#f-documento").value.trim(),
    nacionalidad: $("#f-nacionalidad").value.trim(),
    email: $("#f-email").value.trim() || null,
    telefono: $("#f-telefono").value.trim(),
    direccion: $("#f-direccion").value.trim()
  };
  if (!datos.nombre_completo || !datos.documento_identidad || !datos.telefono) {
    $("#f-error").textContent = "Nombre, documento y teléfono son obligatorios.";
    return;
  }
  const id = $("#f-id").value;
  try {
    await apiRequest(id ? `/huespedes/${id}` : "/huespedes/", {
      method: id ? "PUT" : "POST", body: jsonBody(datos)
    });
    dialogo.close();
    aviso(id ? "Huésped actualizado." : "Huésped registrado.");
    await cargar();
  } catch (error) {
    $("#f-error").textContent = mensajeError(error);
  }
});

$("#f-cancelar").addEventListener("click", () => dialogo.close());
$("#btn-nuevo").addEventListener("click", () => abrirFormulario());

// ---------- Ficha con historial ----------
async function verFicha(huesped) {
  const reservas = await apiRequest(`/huespedes/${huesped.id_huesped}/reservas`);
  $("#ficha-titulo").textContent = huesped.nombre_completo;
  $("#ficha-contenido").innerHTML = `
    <p class="hint">${escapar(huesped.documento_identidad)} · ${escapar(huesped.nacionalidad || "—")} ·
      ${escapar(huesped.telefono || "—")} · ${escapar(huesped.email || "sin correo")}</p>
    <p class="hint">${escapar(huesped.direccion || "Sin dirección registrada")}</p>
    <div class="table-wrap" style="margin-top:12px"><table>
      <thead><tr><th>Reserva</th><th>Habitación</th><th>Entrada</th><th>Salida</th><th>Estado</th></tr></thead>
      <tbody>${reservas.length ? reservas.map((r) => `
        <tr><td>#${r.id_reserva}</td><td>${escapar(r.numero_habitacion || "—")} · ${escapar(r.tipo_habitacion || "")}</td>
        <td>${fecha(r.fecha_checkin)}</td><td>${fecha(r.fecha_checkout)}</td><td>${pill(r.estado)}</td></tr>`).join("")
        : '<tr><td class="empty" colspan="5">Este huésped aún no tiene reservas.</td></tr>'}</tbody>
    </table></div>`;
  $("#dialogo-ficha").showModal();
}
$("#ficha-cerrar").addEventListener("click", () => $("#dialogo-ficha").close());

// ---------- Acciones de la tabla ----------
$("#tabla").addEventListener("click", async (evento) => {
  const boton = evento.target.closest("button[data-accion]");
  if (!boton) return;
  const huesped = huespedes.find((h) => h.id_huesped === Number(boton.dataset.id));
  if (!huesped) return;
  try {
    if (boton.dataset.accion === "ficha") return await verFicha(huesped);
    if (boton.dataset.accion === "editar") return abrirFormulario(huesped);
    if (!confirm(`¿Eliminar a ${huesped.nombre_completo}?`)) return;
    const respuesta = await apiRequest(`/huespedes/${huesped.id_huesped}`, { method: "DELETE" });
    aviso(respuesta.mensaje);
    await cargar();
  } catch (error) {
    aviso(mensajeError(error), "error");
  }
});

// Búsqueda en el servidor, con una pequeña espera mientras se escribe.
$("#buscar").addEventListener("input", () => {
  clearTimeout(temporizador);
  temporizador = setTimeout(() => cargar().catch((e) => aviso(mensajeError(e), "error")), 300);
});

await iniciarPagina({ activa: "huespedes", titulo: "Huéspedes" });
cargar().catch((error) => aviso(mensajeError(error), "error"));
