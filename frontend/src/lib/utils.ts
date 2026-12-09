import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** "2026-11-29" -> "29.11.2026" */
export function formatDate(iso: string | null | undefined) {
  if (!iso) return "—";
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}.${m}.${y}`;
}

/** "2026-11-29T14:35:00Z" -> "29.11.2026 17:35" (yerel saat) */
export function formatDateTime(iso: string | null | undefined) {
  if (!iso) return "—";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return formatDate(iso);
  const d = String(dt.getDate()).padStart(2, "0");
  const m = String(dt.getMonth() + 1).padStart(2, "0");
  const y = dt.getFullYear();
  const h = String(dt.getHours()).padStart(2, "0");
  const min = String(dt.getMinutes()).padStart(2, "0");
  return `${d}.${m}.${y} ${h}:${min}`;
}

/** "200.00" -> "200,00 TL" */
export function formatCurrency(value: string | number | null | undefined) {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return "0,00 TL";
  return `${num.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} TL`;
}

/** API export URL'si olusturur (filtre parametreleriyle). */
export function buildExportUrl(path: string, params: Record<string, string | number | undefined | null> = {}) {
  const url = new URL(`/api${path}`, window.location.origin);
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  }
  return `${url.pathname}${url.search}`;
}
