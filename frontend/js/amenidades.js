import { apiRequest } from "./api.js";

const grid = document.querySelector("#amenity-grid");

const CATEGORIA_ETIQUETAS = {
  HOSPEDAJE: "Hospedaje",
  TOUR: "Tour",
  TRANSPORTE: "Transporte",
  RECREACION: "Recreación"
};

const money = (amount) => new Intl.NumberFormat("es-HN", {
  style: "currency",
  currency: "HNL",
  maximumFractionDigits: 2
}).format(amount);

function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);
}

async function loadAmenities() {
  try {
    const todos = await apiRequest("/servicios/?solo_activos=true", { auth: false });
    // HOSPEDAJE ya se muestra arriba como amenidad incluida, y no se ofrecen
    // tours (TOUR queda fuera); solo transporte, recreación (masajes, etc.) y similares.
    const servicios = todos.filter((s) => s.categoria !== "HOSPEDAJE" && s.categoria !== "TOUR");
    grid.innerHTML = servicios.length
      ? servicios.map((servicio) => `
        <article class="amenity-card">
          <p class="eyebrow">${escapeHTML(CATEGORIA_ETIQUETAS[servicio.categoria] || servicio.categoria)}</p>
          <h3>${escapeHTML(servicio.nombre_servicio)}</h3>
          <p>${escapeHTML(servicio.descripcion || "Disponible para agregar a tu reserva.")}</p>
          <strong>${money(servicio.precio)}</strong>
        </article>`).join("")
      : '<p class="loading">Por el momento no hay servicios turísticos publicados.</p>';
  } catch (error) {
    grid.innerHTML = `<p class="form-message">${escapeHTML(error.message)}</p>`;
  }
}

loadAmenities();
