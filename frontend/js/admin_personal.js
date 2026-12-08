// Directorio central de personal operativo y cuentas de recepción.
import { apiRequest, aviso, escapar, icono, iniciarPagina, jsonBody, mensajeError, pill } from "./admin-common.js";

const $ = (selector) => document.querySelector(selector);
const nombresArea = { RECEPCION: "Recepción", LIMPIEZA: "Limpieza", RESTAURANTE: "Restaurante", SPA: "Spa", TRANSPORTE: "Transporte" };
const nombresTurno = { MATUTINO: "Matutino", VESPERTINO: "Vespertino", NOCTURNO: "Nocturno", ROTATIVO: "Rotativo" };
let personal = [];

const tieneAcceso = (p) => p.area === "RECEPCION" && Boolean(p.id_usuario);

function dibujar() {
  const activos = personal.filter((p) => p.estado === "ACTIVO");
  $("#m-activos").textContent = activos.length;
  $("#m-acceso").textContent = activos.filter((p) => tieneAcceso(p)).length;
  $("#m-operativo").textContent = activos.filter((p) => p.area !== "RECEPCION").length;

  const q = $("#buscar").value.trim().toLocaleLowerCase("es");
  const area = $("#filtro-area").value;
  const acceso = $("#filtro-acceso").value;
  const estado = $("#filtro-estado").value;
  const filas = personal.filter((p) => (!area || p.area === area) && (!estado || p.estado === estado)
    && (!acceso || (acceso === "CUENTA" ? tieneAcceso(p) : !tieneAcceso(p)))
    && (!q || `${p.nombre} ${p.documento_identidad}`.toLocaleLowerCase("es").includes(q)));
  $("#tabla").innerHTML = filas.length ? filas.map((p) => `<tr>
    <td><b>${escapar(p.nombre)}</b><br><span class="hint">${escapar(p.documento_identidad || "Sin documento")}</span></td>
    <td><span class="pill">${escapar(nombresArea[p.area] || p.area)}</span></td>
    <td><span class="pill">${escapar(nombresTurno[p.turno] || p.turno)}</span></td>
    <td>${escapar(p.telefono || "—")}<br><span class="hint">${escapar(p.email_contacto || "Sin correo de contacto")}</span></td>
    <td>${tieneAcceso(p) ? `<span class="pill activo">Con cuenta</span><br><span class="hint">${escapar(p.email_sistema)}</span>` : '<span class="hint">Sin acceso</span>'}</td>
    <td>${pill(p.estado)}</td>
    <td><div class="actions"><button class="icon-btn" data-editar="${p.id_empleado}" title="Editar empleado">${icono("editar")}</button></div></td>
  </tr>`).join("") : '<tr><td class="empty" colspan="7">No hay empleados que coincidan con los filtros.</td></tr>';
}

async function cargar() { personal = await apiRequest("/personal/"); dibujar(); }

function actualizarAcceso() {
  const recepcion = $("#f-area").value === "RECEPCION";
  const bloque = $("#f-acceso-section");
  bloque.hidden = !recepcion;
  bloque.style.setProperty("display", recepcion ? "grid" : "none", recepcion ? "" : "important");
  $("#f-email-sistema").required = recepcion;
  $("#f-email-sistema").disabled = !recepcion;
  const tieneCuenta = $("#dialogo").dataset.tieneCuenta === "true";
  const clave = $("#f-password-temporal");
  clave.disabled = !recepcion;
  clave.required = recepcion && !tieneCuenta;
  $("#f-password-mark").hidden = tieneCuenta;
  if (recepcion) {
    $("#f-acceso-info").textContent = tieneCuenta
      ? "Actualiza el correo si es necesario. Deja la contraseña vacía para conservar la actual o escribe una nueva (12 caracteres mínimo)."
      : "Recepción requiere una cuenta propia. Define una contraseña temporal de 12 caracteres o más.";
  }
}

function abrir(persona = null) {
  $("#form").reset(); $("#f-error").textContent = "";
  $("#credencial").hidden = true;
  $("#credencial-email").value = "";
  $("#credencial-password").value = "";
  $("#f-id").value = persona?.id_empleado || "";
  $("#dialogo").dataset.tieneCuenta = String(Boolean(persona?.id_usuario));
  $("#dialogo-titulo").textContent = persona ? `Editar ${persona.nombre}` : "Registrar personal";
  $("#f-nombre").value = persona?.nombre || "";
  $("#f-area").value = persona?.area || "RECEPCION";
  $("#f-turno").value = persona?.turno || "ROTATIVO";
  $("#f-documento").value = persona?.documento_identidad || "";
  $("#f-telefono").value = persona?.telefono || "";
  $("#f-email-contacto").value = persona?.email_contacto || "";
  $("#f-email-sistema").value = persona?.email_sistema || "";
  $("#f-estado").value = persona?.estado || "ACTIVO";
  $("#f-estado-wrap").hidden = !persona;
  actualizarAcceso();
  $("#dialogo").showModal();
}

$("#form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const id = $("#f-id").value;
  const area = $("#f-area").value;
  const emailSistema = $("#f-email-sistema").value.trim();
  const passwordTemporal = $("#f-password-temporal").value;
  const emailContacto = $("#f-email-contacto").value.trim();
  const telefono = $("#f-telefono").value.trim();
  const datos = {
    nombre: $("#f-nombre").value.trim(), area, turno: $("#f-turno").value,
    documento_identidad: $("#f-documento").value.trim(), telefono,
    email_contacto: emailContacto,
    email_sistema: area === "RECEPCION" ? emailSistema : null,
    password_temporal: area === "RECEPCION" && passwordTemporal ? passwordTemporal : null,
    ...(id ? { estado: $("#f-estado").value } : {})
  };
  if (datos.nombre.length < 2) { $("#f-error").textContent = "Escribe el nombre completo."; return; }
  if (datos.documento_identidad.length < 3) { $("#f-error").textContent = "Indica un documento válido."; return; }
  if ((telefono.match(/\d/g) || []).length < 7) { $("#f-error").textContent = "El teléfono debe tener al menos 7 dígitos."; return; }
  if (area === "RECEPCION" && !emailSistema) { $("#f-error").textContent = "El correo de ingreso es obligatorio para Recepción."; return; }
  if (area === "RECEPCION" && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(emailSistema)) { $("#f-error").textContent = "Ingresa un correo válido para iniciar sesión."; return; }
  if (area === "RECEPCION" && (!id || $("#dialogo").dataset.tieneCuenta !== "true") && passwordTemporal.length < 12) { $("#f-error").textContent = "Define una contraseña temporal de al menos 12 caracteres."; return; }
  if (area === "RECEPCION" && passwordTemporal && passwordTemporal.length < 12) { $("#f-error").textContent = "La contraseña temporal debe tener al menos 12 caracteres."; return; }
  if (emailContacto && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(emailContacto)) { $("#f-error").textContent = "Ingresa un correo de contacto válido."; return; }
  try {
    const persona = await apiRequest(id ? `/personal/${id}` : "/personal/", {
      method: id ? "PUT" : "POST", body: jsonBody(datos)
    });
    $("#dialogo").close();
    if (persona.password_temporal) {
      $("#credencial-email").value = persona.email_sistema;
      $("#credencial-password").value = persona.password_temporal;
      $("#credencial").hidden = false;
    } else aviso(id ? "Empleado actualizado." : "Personal registrado.");
    await cargar();
  } catch (error) { $("#f-error").textContent = mensajeError(error); }
});

$("#tabla").addEventListener("click", (event) => {
  const boton = event.target.closest("button[data-editar]");
  if (boton) abrir(personal.find((p) => p.id_empleado === Number(boton.dataset.editar)));
});
$("#btn-nuevo").addEventListener("click", () => abrir());
$("#f-cancelar").addEventListener("click", () => $("#dialogo").close());
$("#f-area").addEventListener("change", actualizarAcceso);
$("#credencial-cerrar").addEventListener("click", () => {
  $("#credencial").hidden = true;
  $("#credencial-email").value = "";
  $("#credencial-password").value = "";
});
$("#buscar").addEventListener("input", dibujar);
["#filtro-area", "#filtro-acceso", "#filtro-estado"].forEach((selector) => $(selector).addEventListener("change", dibujar));

await iniciarPagina({ activa: "personal", titulo: "Personal del hotel" });
cargar().catch((error) => aviso(mensajeError(error), "error"));
