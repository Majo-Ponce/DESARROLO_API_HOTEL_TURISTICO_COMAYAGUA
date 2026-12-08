import { apiRequest, clearToken, getToken } from "./api.js";

export const STORAGE_KEY = "hotel_reserva_checkout_v1";

export function dinero(value) {
  return new Intl.NumberFormat("es-HN", {
    style: "currency",
    currency: "HNL",
    maximumFractionDigits: 2,
  }).format(Number(value) || 0);
}

export function leerReserva() {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    sessionStorage.removeItem(STORAGE_KEY);
    return null;
  }
}

export function guardarReserva(reserva) {
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify(reserva));
}

export function limpiarReserva() {
  sessionStorage.removeItem(STORAGE_KEY);
}

export function rutaReserva(pagina) {
  const params = new URLSearchParams(window.location.search);
  const query = new URLSearchParams();
  if (params.get("servicio") === "transporte") {
    query.set("servicio", "transporte");
    query.set("destino", "hotel");
  }
  const suffix = query.toString();
  return `/${pagina}${suffix ? `?${suffix}` : ""}`;
}

export async function verificarTurista() {
  if (!getToken()) {
    window.location.replace(rutaReserva("reservar.html"));
    return null;
  }
  try {
    const usuario = await apiRequest("/auth/me");
    if (usuario.rol !== "turista") {
      clearToken();
      window.location.replace(rutaReserva("reservar.html"));
      return null;
    }
    return usuario;
  } catch (error) {
    if (error.status === 401) {
      clearToken();
      window.location.replace(rutaReserva("reservar.html"));
      return null;
    }
    throw error;
  }
}

export function buscarHabitaciones(entrada, salida, adultos, ninos) {
  const query = new URLSearchParams({
    entrada,
    salida,
    adultos: String(adultos),
    ninos: String(ninos),
  });
  return apiRequest(`/habitaciones/tipos-disponibles?${query}`, { auth: false });
}

export function buscarServicios() {
  return apiRequest("/servicios/?solo_activos=true", { auth: false });
}
