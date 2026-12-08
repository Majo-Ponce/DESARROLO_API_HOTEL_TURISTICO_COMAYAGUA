import { apiRequest, clearToken, getToken, jsonBody, saveToken } from "./api.js";

const loginForm = document.querySelector("#booking-login-form");
const registerForm = document.querySelector("#booking-register-form");
const loginTab = document.querySelector("#booking-login-tab");
const registerTab = document.querySelector("#booking-register-tab");
const pageMessage = document.querySelector("#booking-access-message");

function seleccionarFormulario(registro) {
  loginForm.hidden = registro;
  registerForm.hidden = !registro;
  loginTab.classList.toggle("button-outline", registro);
  registerTab.classList.toggle("button-outline", !registro);
  loginTab.classList.toggle("active", !registro);
  registerTab.classList.toggle("active", registro);
  loginTab.setAttribute("aria-pressed", String(!registro));
  registerTab.setAttribute("aria-pressed", String(registro));
}

function urlEstadia() {
  const source = new URLSearchParams(window.location.search);
  const next = new URLSearchParams();
  if (source.get("servicio") === "transporte") {
    next.set("servicio", "transporte");
    next.set("destino", "hotel");
  }
  const tipo = source.get("tipo");
  if (tipo) next.set("tipo", tipo);
  const query = next.toString();
  return `/reservar_estadia.html${query ? `?${query}` : ""}`;
}

function continuarReserva() {
  window.location.replace(urlEstadia());
}

async function aceptarAutenticacion(result, feedback) {
  if (result.usuario.rol !== "turista") {
    throw new Error("Este acceso requiere una cuenta de turista.");
  }
  saveToken(result.access_token);
  feedback.textContent = "Acceso correcto. Continuando a los datos de la estadía...";
  continuarReserva();
}

loginTab.addEventListener("click", () => seleccionarFormulario(false));
registerTab.addEventListener("click", () => seleccionarFormulario(true));

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const feedback = document.querySelector("#booking-login-message");
  feedback.textContent = "Validando acceso...";
  try {
    const result = await apiRequest("/auth/login", {
      method: "POST",
      auth: false,
      body: jsonBody(Object.fromEntries(new FormData(loginForm))),
    });
    await aceptarAutenticacion(result, feedback);
  } catch (error) {
    feedback.textContent = error.message;
  }
});

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const feedback = document.querySelector("#booking-register-message");
  feedback.textContent = "Creando cuenta...";
  try {
    const result = await apiRequest("/auth/registro", {
      method: "POST",
      auth: false,
      body: jsonBody(Object.fromEntries(new FormData(registerForm))),
    });
    await aceptarAutenticacion(result, feedback);
  } catch (error) {
    feedback.textContent = error.message;
  }
});

async function iniciar() {
  if (!getToken()) return;
  try {
    const usuario = await apiRequest("/auth/me");
    if (usuario.rol === "turista") {
      continuarReserva();
      return;
    }
    pageMessage.textContent = "La sesión actual pertenece al personal. Inicia sesión con una cuenta de turista.";
  } catch (error) {
    if (error.status === 401) clearToken();
    else pageMessage.textContent = error.message;
  }
}

iniciar();
