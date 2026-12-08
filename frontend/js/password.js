import { apiRequest, clearToken, getToken, jsonBody, saveToken } from "./api.js";

const pendingUser = JSON.parse(sessionStorage.getItem("hotel_pending_user") || "null");
const form = document.querySelector("#password-form");
const message = document.querySelector("#password-message");

if (!getToken() || !pendingUser || !["administrador", "recepcionista"].includes(pendingUser.rol)) {
  clearToken();
  window.location.replace("/login.html");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(form));
  if (values.password_nueva !== values.confirmar_password) {
    message.textContent = "Las contraseñas no coinciden.";
    return;
  }

  message.textContent = "Actualizando contraseña...";
  try {
    const result = await apiRequest("/auth/cambiar-password", {
      method: "POST",
      body: jsonBody(values)
    });
    if (result.requiere_cambiar_password) {
      throw new Error("La cuenta aún requiere cambiar su contraseña.");
    }
    saveToken(result.access_token);
    sessionStorage.removeItem("hotel_pending_user");
    const destination = result.usuario.rol === "administrador"
      ? "/admin_dashboard.html"
      : "/recepcion_dashboard.html";
    window.location.assign(destination);
  } catch (error) {
    message.textContent = error.message;
  }
});