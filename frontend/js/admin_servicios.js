// Módulo "Servicios": CRUD del catálogo de servicios turísticos.
import {
  apiRequest, aviso, dinero, escapar, icono, iniciarPagina, jsonBody, mensajeError, pill
} from "./admin-common.js";

const $ = (selector) => document.querySelector(selector);
const NOMBRE_CATEGORIA = { HOSPEDAJE: "Hospedaje", TRANSPORTE: "Transporte", RECREACION: "Recreación" };
const CATEGORIAS_BASE = Object.keys(NOMBRE_CATEGORIA);
let servicios = [];

async function cargar() {
  servicios = await apiRequest("/servicios/");
  actualizarFiltroCategorias();
  dibujarTabla();
}

function actualizarFiltroCategorias() {
  const filtro = $("#filtro-categoria");
  const seleccionado = filtro.value;
  filtro.querySelectorAll("option[data-dinamica]").forEach((opcion) => opcion.remove());
  [...new Set(servicios.map((servicio) => servicio.categoria))]
    .filter((categoria) => !CATEGORIAS_BASE.includes(categoria))
    .sort((a, b) => a.localeCompare(b, "es"))
    .forEach((categoria) => {
      const opcion = new Option(categoria, categoria);
      opcion.dataset.dinamica = "true";
      filtro.add(opcion);
    });
  filtro.value = seleccionado;
}

function dibujarTabla() {
  const texto = $("#buscar").value.trim().toLowerCase();
  const categoria = $("#filtro-categoria").value;
  const filtrados = servicios.filter((s) =>
    (!categoria || s.categoria === categoria)
    && (!texto || `${s.nombre_servicio} ${s.descripcion}`.toLowerCase().includes(texto)));
  $("#tabla").innerHTML = filtrados.length ? filtrados.map((s) => `
    <tr>
      <td class="wrap"><b>${escapar(s.nombre_servicio)}</b><br><span class="hint">${escapar(s.descripcion)}</span></td>
      <td>${NOMBRE_CATEGORIA[s.categoria] || escapar(s.categoria)}</td>
      <td class="num">${dinero(s.precio)}</td>
      <td>${pill(s.estado)}</td>
      <td><div class="actions">
        <button class="icon-btn" data-accion="editar" data-id="${s.id_servicio}" title="Editar">${icono("editar")}</button>
        <button class="icon-btn danger" data-accion="eliminar" data-id="${s.id_servicio}" title="Eliminar">${icono("borrar")}</button>
      </div></td>
    </tr>`).join("")
    : '<tr><td class="empty" colspan="5">No hay servicios que coincidan.</td></tr>';
}

const dialogo = $("#dialogo");

function abrirFormulario(servicio = null) {
  $("#form").reset();
  $("#f-error").textContent = "";
  $("#dialogo-titulo").textContent = servicio ? "Editar servicio" : "Nuevo servicio";
  $("#f-id").value = servicio?.id_servicio ?? "";
  if (servicio) {
    $("#f-nombre").value = servicio.nombre_servicio;
    $("#f-categoria").value = CATEGORIAS_BASE.includes(servicio.categoria)
      ? servicio.categoria : "__NUEVA__";
    $("#f-categoria-nueva").value = CATEGORIAS_BASE.includes(servicio.categoria)
      ? "" : servicio.categoria;
    $("#f-precio").value = servicio.precio;
    $("#f-estado").value = servicio.estado;
    $("#f-descripcion").value = servicio.descripcion || "";
  }
  actualizarCampoCategoria();
  dialogo.showModal();
}

function actualizarCampoCategoria() {
  const nueva = $("#f-categoria").value === "__NUEVA__";
  $("#f-categoria-nueva-wrap").hidden = !nueva;
  $("#f-categoria-nueva").required = nueva;
}

$("#form").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const categoriaSeleccionada = $("#f-categoria").value;
  const categoria = categoriaSeleccionada === "__NUEVA__"
    ? $("#f-categoria-nueva").value.trim()
    : categoriaSeleccionada;
  const datos = {
    nombre_servicio: $("#f-nombre").value.trim(),
    categoria,
    descripcion: $("#f-descripcion").value.trim(),
    precio: Number($("#f-precio").value),
    estado: $("#f-estado").value
  };
  if (datos.nombre_servicio.length < 2) {
    $("#f-error").textContent = "El nombre debe tener al menos 2 caracteres.";
    return;
  }
  if (datos.categoria.length < 2) {
    $("#f-error").textContent = "Escribe una categoría de al menos 2 caracteres.";
    return;
  }
  const id = $("#f-id").value;
  try {
    await apiRequest(id ? `/servicios/${id}` : "/servicios/", {
      method: id ? "PUT" : "POST", body: jsonBody(datos)
    });
    dialogo.close();
    aviso(id ? "Servicio actualizado." : "Servicio creado.");
    await cargar();
  } catch (error) {
    $("#f-error").textContent = mensajeError(error);
  }
});

$("#tabla").addEventListener("click", async (evento) => {
  const boton = evento.target.closest("button[data-accion]");
  if (!boton) return;
  const servicio = servicios.find((s) => s.id_servicio === Number(boton.dataset.id));
  if (!servicio) return;
  if (boton.dataset.accion === "editar") {
    abrirFormulario(servicio);
    return;
  }
  if (!confirm(`¿Eliminar el servicio "${servicio.nombre_servicio}"?`)) return;
  try {
    const respuesta = await apiRequest(`/servicios/${servicio.id_servicio}`, { method: "DELETE" });
    aviso(respuesta.mensaje);
    await cargar();
  } catch (error) {
    aviso(mensajeError(error), "error");
  }
});

$("#f-cancelar").addEventListener("click", () => dialogo.close());
$("#f-categoria").addEventListener("change", actualizarCampoCategoria);
$("#btn-nuevo").addEventListener("click", () => abrirFormulario());
$("#buscar").addEventListener("input", dibujarTabla);
$("#filtro-categoria").addEventListener("change", dibujarTabla);

await iniciarPagina({ activa: "servicios", titulo: "Servicios turísticos" });
cargar().catch((error) => aviso(mensajeError(error), "error"));
