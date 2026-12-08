import { apiRequest, getToken, jsonBody, saveToken } from "./api.js";

const loginForm = document.querySelector("#login-form");
const loginMessage = document.querySelector("#login-message");

function destinoDespuesDeAutenticar() {
  const destino = new URLSearchParams(window.location.search).get("next");
  if (!destino) return "/mis_reservas.html";

  try {
    const url = new URL(destino, window.location.origin);
    if (url.origin !== window.location.origin
      || !["/reservar.html", "/mis_reservas.html"].includes(url.pathname)) {
      return "/mis_reservas.html";
    }
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return "/mis_reservas.html";
  }
}

function irAlDestinoDespuesDeAutenticar() {
  window.location.assign(destinoDespuesDeAutenticar());
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginMessage.textContent = "Validando acceso...";
  const payload = Object.fromEntries(new FormData(loginForm));
  try {
    const result = await apiRequest("/auth/login", {
      method: "POST",
      auth: false,
      body: jsonBody(payload)
    });
    if (result.usuario.rol !== "turista") {
      throw new Error("Esta cuenta no es de turista; usa el acceso del personal.");
    }
    saveToken(result.access_token);
    irAlDestinoDespuesDeAutenticar();
  } catch (error) {
    loginMessage.textContent = error.message;
  }
});

if (getToken()) {
  apiRequest("/auth/me").then((user) => {
    if (user.rol === "turista") irAlDestinoDespuesDeAutenticar();
  }).catch(() => {});
}
