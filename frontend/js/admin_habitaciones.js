// Módulo "Habitaciones": tipos, disponibilidad por fechas y CRUD del inventario.
import {
  apiRequest, aviso, dinero, escapar, hoyISO, icono, iniciarPagina, jsonBody, mensajeError, pill
} from "./admin-common.js";

const $ = (selector) => document.querySelector(selector);
let habitaciones = [];
let situaciones = new Map();

// ---------- Lectura ----------
async function cargar() {
  const fechaConsulta = $("#fecha-situacion").value || hoyISO();
  const [lista, tipos, situacion] = await Promise.all([
    apiRequest("/habitaciones/", { auth: false }),
    apiRequest("/habitaciones/tipos", { auth: false }),
    apiRequest(`/habitaciones/disponibilidad?fecha=${fechaConsulta}`, { auth: false })
  ]);
  habitaciones = lista;
  situaciones = new Map(situacion.map((s) => [s.id_habitacion, s.situacion]));
  dibujarTipos(tipos);
  dibujarTabla();
}

function dibujarTipos(tipos) {
  $("#lista-tipos").innerHTML = tipos.map((t) => `<option value="${escapar(t.tipo)}">`).join("");
  $("#tipos").innerHTML = tipos.length ? tipos.map((t) => `
    <article class="type-card">
      <h3>${escapar(t.tipo)}</h3>
      <p><b>${t.total}</b> habitación(es) · hasta ${t.capacidad_maxima} pers.</p>
      <p>${dinero(t.precio_minimo)}${t.precio_minimo !== t.precio_maximo ? ` – ${dinero(t.precio_maximo)}` : ""} / noche</p>
      <p>${t.disponibles} disponible(s) · ${t.ocupadas} ocupada(s) · ${t.mantenimiento} en mant.</p>
    </article>`).join("") : '<p class="loading">No hay tipos registrados.</p>';
}

function dibujarTabla() {
  const texto = $("#buscar").value.trim().toLowerCase();
  const estado = $("#filtro-estado").value;
  const filtradas = habitaciones.filter((h) =>
    (!estado || h.estado === estado)
    && (!texto || `${h.numero_habitacion} ${h.tipo}`.toLowerCase().includes(texto)));
  $("#tabla").innerHTML = filtradas.length ? filtradas.map((h) => `
    <tr>
      <td><b>${escapar(h.numero_habitacion)}</b></td>
      <td>${escapar(h.tipo)}</td>
      <td>${h.capacidad} pers.</td>
      <td class="num">${dinero(h.precio_noche)}</td>
      <td>${pill(h.estado)}</td>
      <td>${pill(situaciones.get(h.id_habitacion) || h.estado)}</td>
      <td><div class="actions">
        <button class="icon-btn" data-accion="editar" data-id="${h.id_habitacion}" title="Editar">${icono("editar")}</button>
        <button class="icon-btn danger" data-accion="eliminar" data-id="${h.id_habitacion}" title="Eliminar">${icono("borrar")}</button>
      </div></td>
    </tr>`).join("")
    : '<tr><td class="empty" colspan="7">No hay habitaciones que coincidan.</td></tr>';
}

// ---------- Crear / editar ----------
const dialogo = $("#dialogo");

function abrirFormulario(habitacion = null) {
  $("#form").reset();
  $("#f-error").textContent = "";
  $("#dialogo-titulo").textContent = habitacion ? `Editar habitación ${habitacion.numero_habitacion}` : "Nueva habitación";
  $("#f-id").value = habitacion?.id_habitacion ?? "";
  if (habitacion) {
    $("#f-numero").value = habitacion.numero_habitacion;
    $("#f-tipo").value = habitacion.tipo;
    $("#f-precio").value = habitacion.precio_noche;
    $("#f-capacidad").value = habitacion.capacidad;
    $("#f-estado").value = habitacion.estado;
  }
  dialogo.showModal();
}

function leerFormulario() {
  return {
    numero_habitacion: $("#f-numero").value.trim(),
    tipo: $("#f-tipo").value.trim(),
    precio_noche: Number($("#f-precio").value),
    capacidad: Number($("#f-capacidad").value),
    estado: $("#f-estado").value
  };
}

$("#form").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const datos = leerFormulario();
  if (!datos.numero_habitacion || !datos.tipo) {
    $("#f-error").textContent = "El número y el tipo son obligatorios.";
    return;
  }
  const id = $("#f-id").value;
  try {
    await apiRequest(id ? `/habitaciones/${id}` : "/habitaciones/", {
      method: id ? "PUT" : "POST", body: jsonBody(datos)
    });
    dialogo.close();
    aviso(id ? "Habitación actualizada." : "Habitación creada.");
    await cargar();
  } catch (error) {
    $("#f-error").textContent = mensajeError(error);
  }
});

$("#f-cancelar").addEventListener("click", () => dialogo.close());
$("#btn-nueva").addEventListener("click", () => abrirFormulario());

// ---------- Editar / eliminar desde la tabla ----------
$("#tabla").addEventListener("click", async (evento) => {
  const boton = evento.target.closest("button[data-accion]");
  if (!boton) return;
  const habitacion = habitaciones.find((h) => h.id_habitacion === Number(boton.dataset.id));
  if (!habitacion) return;
  if (boton.dataset.accion === "editar") {
    abrirFormulario(habitacion);
    return;
  }
  if (!confirm(`¿Eliminar la habitación ${habitacion.numero_habitacion}?`)) return;
  try {
    const respuesta = await apiRequest(`/habitaciones/${habitacion.id_habitacion}`, { method: "DELETE" });
    aviso(respuesta.mensaje);
    await cargar();
  } catch (error) {
    aviso(mensajeError(error), "error");
  }
});

$("#buscar").addEventListener("input", dibujarTabla);
$("#filtro-estado").addEventListener("change", dibujarTabla);
$("#fecha-situacion").addEventListener("change", () => cargar().catch((e) => aviso(mensajeError(e), "error")));
$("#fecha-situacion").value = hoyISO();

// ---------- Disponibilidad por fechas ----------
$("#form-disponibilidad").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const entrada = $("#disp-entrada").value;
  const salida = $("#disp-salida").value;
  const resultado = $("#disp-resultado");
  resultado.textContent = "Consultando disponibilidad…";
  try {
    const libres = await apiRequest(
      `/habitaciones/disponibles?entrada=${entrada}&salida=${salida}`, { auth: false }
    );
    if (!libres.length) {
      resultado.textContent = "No hay habitaciones disponibles en esas fechas.";
      return;
    }
    const ordenTipo = { Sencilla: 0, Doble: 1, Suite: 2 };
    const grupos = new Map();
    libres.forEach((habitacion) => {
      if (!grupos.has(habitacion.tipo)) grupos.set(habitacion.tipo, []);
      grupos.get(habitacion.tipo).push(habitacion);
    });
    const listaOrdenada = [...grupos.entries()].sort(([a], [b]) =>
      (ordenTipo[a] ?? 99) - (ordenTipo[b] ?? 99) || a.localeCompare(b, "es"));
    resultado.innerHTML = `<p class="disp-result-title">${libres.length} habitación(es) disponible(s)</p><div class="disp-groups">${listaOrdenada.map(([tipo, habitacionesTipo]) => `
      <section class="disp-group"><h3>${escapar(tipo)} <span>${habitacionesTipo.length}</span></h3>
        <ul>${habitacionesTipo.sort((a, b) => String(a.numero_habitacion).localeCompare(String(b.numero_habitacion), "es", { numeric: true })).map((h) =>
          `<li><b>#${escapar(h.numero_habitacion)}</b><span>${h.capacidad} pers.</span><span>${dinero(h.precio_noche)} / noche</span></li>`).join("")}</ul>
      </section>`).join("")}</div>`;
  } catch (error) {
    resultado.textContent = mensajeError(error);
  }
});

await iniciarPagina({ activa: "habitaciones", titulo: "Habitaciones" });
cargar().catch((error) => aviso(mensajeError(error), "error"));
