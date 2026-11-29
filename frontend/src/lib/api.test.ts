import { describe, expect, it, vi } from "vitest";

import { api, ApiError, errorMessage } from "./api";

function mockFetch(status: number, body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(new Response(status === 204 ? null : JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("api", () => {
  it("yazma isteginde CSRF token'i cerezden basliga koyar", async () => {
    document.cookie = "csrftoken=abc123";
    const fetchMock = mockFetch(201, { id: 1 });
    await api("/odunc/loans/", { method: "POST", body: { member: 5, barcode: "KB000001" } });
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toContain("/api/odunc/loans/");
    expect(init.headers["X-CSRFToken"]).toBe("abc123");
    expect(init.credentials).toBe("same-origin");
    expect(JSON.parse(init.body)).toEqual({ member: 5, barcode: "KB000001" });
  });

  it("okuma isteginde CSRF basligi gondermez, bos parametreleri atar", async () => {
    document.cookie = "csrftoken=abc123";
    const fetchMock = mockFetch(200, { results: [] });
    await api("/uyelik/members/", { params: { search: "ayşe", status: "", page: 2 } });
    const [url, init] = fetchMock.mock.calls[0];
    expect(init.headers["X-CSRFToken"]).toBeUndefined();
    expect(new URL(url).searchParams.toString()).toBe("search=ay%C5%9Fe&page=2");
  });

  it("DRF hatasini okunur mesajli ApiError'a cevirir", async () => {
    mockFetch(400, { detail: "Askıdaki üye ödünç alamaz." });
    await expect(api("/odunc/loans/", { method: "POST", body: {} })).rejects.toMatchObject({
      status: 400,
      message: "Askıdaki üye ödünç alamaz.",
    });
  });

  it("204 yanitinda govde beklemez", async () => {
    mockFetch(204, null);
    await expect(api("/kimlik/logout/", { method: "POST" })).resolves.toBeUndefined();
  });
});

describe("errorMessage", () => {
  it("alan hatalarini birlestirir", () => {
    expect(errorMessage({ email: ["Giriş hesabı için e-posta zorunlu."] })).toBe("email: Giriş hesabı için e-posta zorunlu.");
    expect(errorMessage(new ApiError(429, { detail: "İstek limiti aşıldı." }))).toBe("İstek limiti aşıldı.");
  });
});
