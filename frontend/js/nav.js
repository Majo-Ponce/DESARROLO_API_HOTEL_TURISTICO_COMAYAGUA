export function initNav() {
  const toggle = document.querySelector("#menu-toggle");
  const links = document.querySelector("#nav-links");
  if (toggle && links) {
    toggle.addEventListener("click", (event) => {
      const open = links.classList.toggle("open");
      event.currentTarget.setAttribute("aria-expanded", String(open));
    });
    links.querySelectorAll("a").forEach((link) => link.addEventListener("click", () => {
      links.classList.remove("open");
      toggle.setAttribute("aria-expanded", "false");
    }));
  }

  // Marca como activo el enlace del menú que corresponde a la página actual.
  const aqui = window.location.pathname.replace(/\/$/, "") || "/";
  document.querySelectorAll(".nav-links a").forEach((link) => {
    const destino = new URL(link.href, window.location.origin).pathname.replace(/\/$/, "") || "/";
    if (destino === aqui) link.classList.add("active");
  });

  const year = document.querySelector("#year");
  if (year) year.textContent = new Date().getFullYear();
}

initNav();
