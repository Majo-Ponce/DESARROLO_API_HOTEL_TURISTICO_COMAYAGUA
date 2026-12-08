import { apiRequest, clearToken, getToken, jsonBody, saveToken } from "./api.js";

const form = document.querySelector("#staff-login");
const message = document.querySelector("#login-message");
const STAFF_ROLES = ["administrador", "recepcionista"];
const REMEMBER_KEY = "hotel_remember_email";

function redirigirPorRol(rol) {
  const destino = rol === "administrador"
    ? "/admin_dashboard.html"
    : "/recepcion_dashboard.html";
  window.location.assign(destino);
}

// ---- Mejoras de UI: mostrar/ocultar contraseña y "Recordarme" ----
const togglePassword = document.querySelector("#toggle-password");
const passwordInput = document.querySelector("#login-password");
if (togglePassword && passwordInput) {
  togglePassword.addEventListener("click", () => {
    const isHidden = passwordInput.type === "password";
    passwordInput.type = isHidden ? "text" : "password";
    togglePassword.setAttribute("aria-label", isHidden ? "Ocultar contraseña" : "Mostrar contraseña");
    togglePassword.textContent = isHidden ? "🙈" : "👁";
  });
}

const rememberCheckbox = document.querySelector("#remember-me");
const rememberedEmail = localStorage.getItem(REMEMBER_KEY);
if (rememberedEmail && form) {
  form.elements.email.value = rememberedEmail;
  if (rememberCheckbox) rememberCheckbox.checked = true;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  message.textContent = "Validando acceso...";
  const payload = Object.fromEntries(new FormData(form));
  try {
    const result = await apiRequest("/auth/login", {
      method: "POST",
      auth: false,
      body: jsonBody(payload)
    });
    if (!STAFF_ROLES.includes(result.usuario.rol)) {
      throw new Error("Este acceso es solo para administrador y recepción.");
    }
    if (rememberCheckbox?.checked) {
      localStorage.setItem(REMEMBER_KEY, payload.email);
    } else {
      localStorage.removeItem(REMEMBER_KEY);
    }
    saveToken(result.access_token);
    if (result.requiere_cambiar_password) {
      sessionStorage.setItem("hotel_pending_user", JSON.stringify(result.usuario));
      window.location.assign("/cambiar_password.html");
      return;
    }
    sessionStorage.removeItem("hotel_pending_user");
    redirigirPorRol(result.usuario.rol);
  } catch (error) {
    clearToken();
    message.textContent = error.message;
  }
});

if (getToken()) {
  const pending = sessionStorage.getItem("hotel_pending_user");
  if (pending) {
    window.location.assign("/cambiar_password.html");
  } else {
    apiRequest("/auth/me").then((user) => {
      if (STAFF_ROLES.includes(user.rol)) redirigirPorRol(user.rol);
      else clearToken();
    }).catch(() => clearToken());
  }
}