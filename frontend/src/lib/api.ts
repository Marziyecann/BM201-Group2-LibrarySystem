/**
 * API istemcisi. Butun istekler /api altina gider; gelistirmede Vite proxy'si Django'ya iletir.
 * Oturum cerezle tasinir; yazma isteklerinde CSRF token cerezden okunup X-CSRFToken basligiyla
 * gonderilir (oneri raporu 6.4).
 */
export class ApiError extends Error {
  constructor(
    public status: number,
    public data: unknown,
  ) {
    super(errorMessage(data) || `İstek başarısız (${status})`);
  }
}

type Params = Record<string, string | number | undefined | null>;

function getCookie(name: string): string | undefined {
  const row = document.cookie.split("; ").find((r) => r.startsWith(`${name}=`));
  return row ? decodeURIComponent(row.slice(name.length + 1)) : undefined;
}

export async function api<T>(path: string, options: { method?: string; body?: unknown; params?: Params } = {}): Promise<T> {
  const method = options.method ?? "GET";
  const url = new URL(`/api${path}`, window.location.origin);
  for (const [key, value] of Object.entries(options.params ?? {})) {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
  }
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.body !== undefined && !isFormData) headers["Content-Type"] = "application/json";
  if (method !== "GET") {
    const token = getCookie("csrftoken");
    if (token) headers["X-CSRFToken"] = token;
  }
  const res = await fetch(url, {
    method,
    headers,
    credentials: "same-origin",
    body: options.body === undefined ? undefined : isFormData ? (options.body as FormData) : JSON.stringify(options.body),
  });
  if (res.status === 204) return undefined as T;
  const data: unknown = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

/** Giris oncesi bir kez: csrftoken cerezi yoksa Django'dan alinir. */
export async function ensureCsrf() {
  if (!getCookie("csrftoken")) await api("/kimlik/csrf/");
}

/** DRF hata yanitini okunur tek metne cevirir: {"detail": "..."} ya da {"alan": ["..."]}. */
export function errorMessage(data: unknown): string {
  if (data instanceof Error) return data.message;
  if (typeof data === "string") return data;
  if (Array.isArray(data)) return data.map(errorMessage).join(" ");
  if (data && typeof data === "object") {
    const entries = Object.entries(data as Record<string, unknown>);
    return entries
      .map(([key, value]) => (key === "detail" || key === "non_field_errors" ? errorMessage(value) : `${key}: ${errorMessage(value)}`))
      .join(" ");
  }
  return "";
}

export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };
