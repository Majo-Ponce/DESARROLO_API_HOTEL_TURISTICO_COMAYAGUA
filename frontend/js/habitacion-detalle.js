import { apiRequest } from "./api.js";

const shell = document.querySelector("#detalle-shell");

const CATEGORIAS = {
  Suite: {
    foto: "/static/img/habitaciones/habitacion-suite.jpg",
    descripcion: "Nuestra categoría más amplia, con mobiliario colonial tallado a mano, área de estar propia y vistas al patio interior. Ideal para una estadía especial.",
    camas: "Cama king + área de estar",
    amenidades: ["Wi-Fi gratuito", "Aire acondicionado", "TV por cable", "Área de estar privada", "Ropa de cama de alta calidad", "Limpieza diaria"]
  },
  Sencilla: {
    foto: "/static/img/habitaciones/habitacion-sencilla.png",
    descripcion: "Habitación individual con decoración colonial sobria, perfecta para viajeros que buscan comodidad y autenticidad sin excesos.",
    camas: "Cama sencilla o matrimonial",
    amenidades: ["Wi-Fi gratuito", "Aire acondicionado", "TV por cable", "Escritorio", "Limpieza diaria"]
  },
  Doble: {
    foto: "/static/img/habitaciones/habitacion-doble.png",
    descripcion: "Dos camas individuales en un mismo espacio, pensada para parejas o grupos pequeños que viajan juntos.",
    camas: "Dos camas individuales",
    amenidades: ["Wi-Fi gratuito", "Aire acondicionado", "TV por cable", "Ropa de cama de alta calidad", "Limpieza diaria"]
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

async function cargar() {
  const tipo = new URLSearchParams(window.location.search).get("tipo");
  const info = tipo ? CATEGORIAS[tipo] : null;
  if (!tipo || !info) {
    shell.innerHTML = '<p class="loading">No se indicó qué categoría mostrar. <a href="/habitaciones.html" style="color:var(--gold-pale)">Volver al catálogo</a></p>';
    return;
  }
  document.querySelector("#breadcrumb-actual").textContent = tipo;
  document.title = `${tipo} | Hotel Real de Nueva Valladolid`;

  try {
    const rooms = await apiRequest("/habitaciones/", { auth: false });
    const deEstaCategoria = rooms.filter((r) => r.tipo === tipo);
    const precioDesde = deEstaCategoria.length ? Math.min(...deEstaCategoria.map((r) => r.precio_noche)) : null;
    const capacidadMax = deEstaCategoria.length ? Math.max(...deEstaCategoria.map((r) => r.capacidad)) : null;

    shell.innerHTML = `
      <div class="detalle-photo"><img src="${info.foto}" alt="Habitación tipo ${escapeHTML(tipo)}"></div>
      <div>
        <p class="eyebrow">Categoría · ${escapeHTML(info.camas)}</p>
        <h1 style="font:500 clamp(30px,4vw,42px)/1.1 var(--serif);margin:10px 0 16px;">${escapeHTML(tipo)}</h1>
        <p style="color:var(--muted);font-size:13px;line-height:1.8;margin-bottom:20px;">${escapeHTML(info.descripcion)}</p>
        <ul class="detalle-amenidades">
          ${info.amenidades.map((a) => `<li>${escapeHTML(a)}</li>`).join("")}
        </ul>
        ${precioDesde !== null ? `
        <div class="room-meta" style="border:none;padding:0;margin-bottom:22px;">
          <span>Hasta ${escapeHTML(capacidadMax)} huéspedes</span>
          <strong>Desde ${money(precioDesde)} <small>/ noche</small></strong>
        </div>` : '<p class="loading" style="margin-bottom:22px;">Por el momento no hay disponibilidad para mostrar precio.</p>'}
        <a class="button" href="/reservar.html?tipo=${encodeURIComponent(tipo)}">Reservar esta categoría</a>
      </div>`;
  } catch (error) {
    shell.innerHTML = `<p class="loading">${escapeHTML(error.message)}</p>`;
  }
}

cargar();

