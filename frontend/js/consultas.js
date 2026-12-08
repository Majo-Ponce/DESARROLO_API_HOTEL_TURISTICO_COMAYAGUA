import {
  apiRequest,
  escapar,
  iniciarPagina,
  jsonBody,
  mensajeError,
  pill,
} from "./admin-common.js";
import { clearToken } from "./api.js";

const rol = document.body.dataset.consultasRol;
const esRecepcion = rol === "recepcionista";
const tabla = document.querySelector("#consultas-tabla");
const mensaje = document.querySelector("#consultas-mensaje");
const filtro = document.querySelector("#consultas-filtro");
let solicitud = 0;

function renderizar(consultas) {
  tabla.innerHTML = consultas.length
    ? consultas.map((consulta) => {
      const accion = esRecepcion && consulta.estado === "PENDIENTE"
        ? `<button class="btn btn-gold" data-atendida="${consulta.id_consulta}" type="button">Marcar atendida</button>`
        : "—";
      return `<tr>
        <td>${escapar(consulta.fecha_creacion)}</td>
        <td>${escapar(consulta.nombre_completo)}</td>
        <td>${escapar(consulta.motivo)}</td>
        <td>${escapar(consulta.email)}</td>
        <td>${escapar(consulta.telefono)}</td>
        <td class="wrap">${escapar(consulta.mensaje)}</td>
        <td>${pill(consulta.estado)}</td>
        <td>${accion}</td>
      </tr>`;
    }).join("")
    : '<tr><td class="empty" colspan="8">No hay consultas para este filtro.</td></tr>';
}

async function cargarConsultas() {
  const actual = ++solicitud;
  mensaje.textContent = "";
  mensaje.classList.remove("form-error");
  tabla.innerHTML = '<tr><td class="empty" colspan="8">Cargando consultas…</td></tr>';
  try {
    const parametros = new URLSearchParams();
    if (filtro.value) parametros.set("estado", filtro.value);
    const query = parametros.toString();
    const consultas = await apiRequest(`/contacto/consultas/${query ? `?${query}` : ""}`);
    if (actual === solicitud) renderizar(consultas);
    return actual === solicitud;
  } catch (error) {
    if (actual !== solicitud) return false;
    tabla.innerHTML = '<tr><td class="empty" colspan="8">No se pudieron cargar las consultas.</td></tr>';
    mensaje.textContent = mensajeError(error);
    mensaje.classList.add("form-error");
    return false;
  }
}

filtro.addEventListener("change", () => cargarConsultas());
tabla.addEventListener("click", async (event) => {
  const boton = event.target.closest("[data-atendida]");
  if (!boton || !esRecepcion) return;
  boton.disabled = true;
  mensaje.textContent = "";
  try {
    await apiRequest(`/contacto/consultas/${boton.dataset.atendida}`, {
      method: "PATCH",
      body: jsonBody({ estado: "ATENDIDA" }),
    });
    if (await cargarConsultas()) {
      mensaje.textContent = "La consulta se marcó como atendida.";
    }
  } catch (error) {
    boton.disabled = false;
    mensaje.textContent = mensajeError(error);
    mensaje.classList.add("form-error");
  }
});

async function iniciar() {
  if (!["administrador", "recepcionista"].includes(rol)) {
    throw new Error("Rol de panel no válido.");
  }
  await iniciarPagina({
    activa: "consultas",
    titulo: rol === "recepcionista" ? "Recepción · Consultas" : "Administración · Consultas",
    rol,
  });
  await cargarConsultas();
}

iniciar().catch((error) => {
  clearToken();
  console.error(error);
  window.location.assign("/login.html");
});
