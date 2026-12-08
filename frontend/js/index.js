import { apiRequest } from "./api.js";

const roomGrid = document.querySelector("#room-grid");

const CATEGORIAS = {
  Suite: {
    foto: "/static/img/habitaciones/habitacion-suite.jpg",
    descripcion: "Mobiliario colonial tallado a mano y área de estar propia."
  },
  Sencilla: {
    foto: "/static/img/habitaciones/habitacion-sencilla.png",
    descripcion: "Decoración colonial sobria, comodidad sin excesos."
  },
  Doble: {
    foto: "/static/img/habitaciones/habitacion-doble.png",
    descripcion: "Dos camas individuales, ideal para parejas o grupos."
  }
};

const ORDEN = ["Suite", "Doble", "Sencilla"];

function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[c]);
}

async function loadCategorias() {
  try {
    const rooms = await apiRequest("/habitaciones/", { auth: false });
    const tiposPresentes = [...new Set(rooms.map((r) => r.tipo))];
    const categorias = ORDEN.filter((tipo) => tiposPresentes.includes(tipo));

    roomGrid.innerHTML = categorias.length
      ? categorias.map((tipo, index) => {
          const info = CATEGORIAS[tipo];
          return `
        <article class="room-card" style="--card-order:${index}">
          <div class="room-photo has-photo"><img src="${info.foto}" alt="Habitación tipo ${escapeHTML(tipo)}" loading="lazy"></div>
          <div class="room-info">
            <div><p class="eyebrow">Categoría</p><h3>${escapeHTML(tipo)}</h3></div>
            <p class="room-description">${escapeHTML(info.descripcion)}</p>
          </div>
        </article>`;
        }).join("")
      : '<p class="loading">Por el momento no hay habitaciones publicadas.</p>';
  } catch (error) {
    roomGrid.innerHTML = `<p class="form-message">${escapeHTML(error.message)}. Intenta de nuevo más tarde.</p>`;
  }
}

loadCategorias();
