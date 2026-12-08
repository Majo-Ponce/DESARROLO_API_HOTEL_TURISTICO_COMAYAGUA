import { apiRequest } from "./api.js";

const roomGrid = document.querySelector("#room-grid");

// Catálogo de categorías de habitación: una foto representativa por tipo.
const CATEGORIAS = {
  Suite: {
    foto: "/static/img/habitaciones/habitacion-suite.jpg",
    descripcion: "Nuestra categoría más amplia: mobiliario colonial tallado a mano, área de estar propia y vistas al patio interior."
  },
  Sencilla: {
    foto: "/static/img/habitaciones/habitacion-sencilla.png",
    descripcion: "Habitación individual con decoración colonial sobria, ideal para viajeros que buscan comodidad sin excesos."
  },
  Doble: {
    foto: "/static/img/habitaciones/habitacion-doble.png",
    descripcion: "Dos camas individuales en un mismo espacio, pensada para parejas o grupos pequeños que viajan juntos."
  }
};

const money = (amount) => new Intl.NumberFormat("es-HN", {
  style: "currency", currency: "HNL", maximumFractionDigits: 2
}).format(amount);

function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[c]);
}

function agruparPorTipo(rooms) {
  const grupos = new Map();
  for (const room of rooms) {
    if (!grupos.has(room.tipo)) grupos.set(room.tipo, []);
    grupos.get(room.tipo).push(room);
  }
  return [...grupos.entries()].map(([tipo, lista]) => ({
    tipo,
    precioDesde: Math.min(...lista.map((r) => r.precio_noche)),
    capacidadMax: Math.max(...lista.map((r) => r.capacidad)),
    hayDisponibles: lista.some((r) => r.estado === "DISPONIBLE")
  }));
}

async function loadRooms() {
  try {
    const rooms = await apiRequest("/habitaciones/", { auth: false });
    const categorias = agruparPorTipo(rooms);
    roomGrid.innerHTML = categorias.length
      ? categorias.map((cat, index) => {
          const info = CATEGORIAS[cat.tipo] || { foto: "/static/img/habitaciones/habitacion-sencilla.png", descripcion: "" };
          return `
        <article class="room-card" style="--card-order:${index}">
          <div class="room-photo has-photo"><img src="${info.foto}" alt="Habitación tipo ${escapeHTML(cat.tipo)}" loading="lazy"></div>
          <div class="room-info">
            <div><p class="eyebrow">Categoría</p><h3>${escapeHTML(cat.tipo)}</h3></div>
            <p class="room-description">${escapeHTML(info.descripcion)}</p>
            <div class="room-meta"><span>Hasta ${escapeHTML(cat.capacidadMax)} huéspedes</span><strong>Desde ${money(cat.precioDesde)} <small>/ noche</small></strong></div>
            ${cat.hayDisponibles ? "" : '<p class="loading" style="margin-top:6px;">Sin disponibilidad inmediata</p>'}
          </div>
          <div class="room-card-foot">
            <a class="button-outline" href="/habitacion-detalle.html?tipo=${encodeURIComponent(cat.tipo)}">Ver detalles</a>
            <a class="button" href="/reservar.html?tipo=${encodeURIComponent(cat.tipo)}">Reservar habitación</a>
          </div>
        </article>`;
        }).join("")
      : '<p class="loading">Por el momento no hay habitaciones publicadas.</p>';
  } catch (error) {
    roomGrid.innerHTML = `<p class="form-message">${escapeHTML(error.message)}. Intenta de nuevo más tarde.</p>`;
  }
}

loadRooms();

