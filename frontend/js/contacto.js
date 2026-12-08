import { apiRequest, jsonBody } from "./api.js";

const form = document.querySelector("#contact-form");
const feedback = document.querySelector("#contact-message");
const submitButton = form.querySelector('button[type="submit"]');

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!form.reportValidity()) return;

  submitButton.disabled = true;
  feedback.textContent = "Enviando consulta...";
  try {
    const datos = Object.fromEntries(new FormData(form));
    await apiRequest("/contacto/consultas/", {
      method: "POST",
      auth: false,
      body: jsonBody(datos),
    });
    form.reset();
    feedback.textContent =
      "Consulta enviada correctamente. Nuestro equipo de recepción te responderá pronto";
  } catch (error) {
    feedback.textContent = error.message;
  } finally {
    submitButton.disabled = false;
  }
});
