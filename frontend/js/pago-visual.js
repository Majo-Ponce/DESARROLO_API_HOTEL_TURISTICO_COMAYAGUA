// Insignias e iconos SVG locales para los mÃ©todos de pago.
const normalizar = (valor) => String(valor ?? "")
  .normalize("NFD")
  .replace(/[\u0300-\u036f]/g, "")
  .toLocaleLowerCase("es")
  .replace(/[^a-z0-9]/g, "");

export function insigniaMetodo(metodo, marca = "") {
  const oro = "#c9a46a";
  const oroClaro = "#e0c08a";
  const metodoClave = normalizar(metodo);
  const marcaClave = normalizar(marca);
  const esEfectivo = ["efectivo", "cash", "billete", "billetes"].includes(metodoClave);
  const esTransferencia = metodoClave.includes("transfer") || metodoClave.includes("banco");
  const esTarjeta = metodoClave.includes("tarjeta") || metodoClave.includes("creditcard")
    || metodoClave.includes("debitcard") || metodoClave.includes("credito")
    || metodoClave.includes("debito") || ["card", "visa", "mastercard"].includes(metodoClave);

  // Solo una tarjeta puede usar el badge de su marca.
  if (esTarjeta && marcaClave === "visa") return `<svg viewBox="0 0 84 32" role="img" aria-label="Tarjeta Visa" height="25"><rect x="1" y="1" width="82" height="30" rx="5" fill="#17181b" stroke="${oro}"/><text x="42" y="21" text-anchor="middle" fill="${oroClaro}" font-size="16" font-family="Arial,sans-serif" font-weight="700">VISA</text></svg>`;
  if (esTarjeta && marcaClave === "mastercard") return `<svg viewBox="0 0 100 32" role="img" aria-label="Tarjeta Mastercard" height="25"><rect x="1" y="1" width="98" height="30" rx="5" fill="#17181b" stroke="${oro}"/><circle cx="39" cy="16" r="9" fill="${oro}"/><circle cx="50" cy="16" r="9" fill="${oroClaro}" fill-opacity=".82"/><text x="72" y="19" text-anchor="middle" fill="${oroClaro}" font-size="7" font-family="Arial,sans-serif">MC</text></svg>`;
  if (esEfectivo) return `<svg viewBox="0 0 26 22" role="img" aria-label="Efectivo" height="20"><rect x="2" y="3" width="22" height="16" rx="2" fill="none" stroke="${oro}" stroke-width="1.6"/><path d="M5 6h16v10H5z" fill="none" stroke="${oroClaro}" stroke-width="1.2"/><circle cx="13" cy="11" r="3" fill="none" stroke="${oro}" stroke-width="1.5"/><path d="M3 7h2m16 8h2" stroke="${oro}" stroke-width="1.5"/></svg>`;
  if (esTransferencia) return `<svg viewBox="0 0 26 22" role="img" aria-label="Transferencia bancaria" height="20"><path d="M2 7 13 2l11 5H2Zm2 2v7m5-7v7m8-7v7m5-7v7M2 18h22" fill="none" stroke="${oro}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/><path d="M7 20h12" stroke="${oroClaro}" stroke-width="1.2"/></svg>`;
  if (esTarjeta) return `<svg viewBox="0 0 26 22" role="img" aria-label="Tarjeta" height="20"><rect x="2" y="3" width="22" height="16" rx="2" fill="none" stroke="${oro}" stroke-width="1.6"/><path d="M3 8h20" stroke="${oroClaro}" stroke-width="2"/><path d="M6 15h5" stroke="${oro}" stroke-width="1.5"/></svg>`;
  // Un método inesperado usa un recibo neutral, nunca el icono de tarjeta.
  return `<svg viewBox="0 0 26 22" role="img" aria-label="Otro método de pago" height="20"><path d="M5 2h12l4 4v14H5zM17 2v5h4M8 11h10M8 15h10" fill="none" stroke="${oro}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
}

export const nombreMetodo = (metodo, tipo = "") => {
  const clave = normalizar(metodo);
  const tipoClave = normalizar(tipo);
  if (tipoClave === "credito" || clave.includes("credito")) return "Tarjeta de cr\u00e9dito";
  if (tipoClave === "debito" || clave.includes("debito")) return "Tarjeta de d\u00e9bito";
  if (["efectivo", "cash", "billete", "billetes"].includes(clave)) return "Efectivo";
  if (clave.includes("transfer") || clave.includes("banco")) return "Transferencia";
  if (["tarjeta", "card", "visa", "mastercard"].includes(clave)) return "Tarjeta";
  return metodo || "—";
};
