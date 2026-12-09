import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import { FinesPage } from "./FinesPage";
import { NotificationBell, NotificationsPage } from "./NotificationsPage";
import { RecommendationsPage } from "./RecommendationsPage";

function renderPage(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

function jsonResp(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

const page = <T,>(results: T[]) => ({ count: results.length, next: null, previous: null, results });

const ME = {
  uye: { id: 2, username: "ayse", roles: ["Üye"], member: { id: 10, name: "Ayşe", status: "ASKIDA" } },
  kutuphaneci: { id: 3, username: "kutup", roles: ["Kütüphaneci"], member: null },
  admin: { id: 1, username: "admin", roles: ["Admin"], member: null },
};

const FINE = {
  id: 7, loan: 4, member: 10, member_name: "Ayşe", book_title: "Dune", copy_barcode: "KB000005",
  type: "GECIKME", type_display: "Gecikme", amount: "60.00", status: "ODENMEDI", status_display: "Ödenmedi",
  created_at: "2026-12-01T10:00:00Z", paid_date: null, cancel_reason: "",
};

const DEBT = {
  member: 10, unpaid_fines: "60.00", accrued_late_fees: "4.00", total: "64.00", limit: "50", status: "ASKIDA", suspension_reason: "BORC",
};

describe("Taha modulleri arayuz testleri", () => {
  it("FinesPage uyeye borc ozetini ve cezalarini gosterir, tahsil butonu gostermez (C-1, C-3)", async () => {
    const fetchMock = vi.fn(async (url: URL) => {
      if (url.pathname.endsWith("/kimlik/me/")) return jsonResp(ME.uye);
      if (url.pathname.endsWith("/ceza/borc/")) return jsonResp(DEBT);
      return jsonResp(page([FINE]));
    });
    vi.stubGlobal("fetch", fetchMock);

    renderPage(<FinesPage />);
    expect(await screen.findByText("Cezalarım ve borcum")).toBeTruthy();
    expect(await screen.findByText("64,00 TL")).toBeTruthy();
    expect(screen.getByRole("status").textContent).toMatch(/otomatik olarak açılır/);
    expect(await screen.findByText("Dune")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Tahsil et" })).toBeNull();
    // uye borc isteginde member parametresi gondermez
    const borcCall = fetchMock.mock.calls.find(([u]) => (u as URL).pathname.endsWith("/ceza/borc/"));
    expect((borcCall![0] as URL).searchParams.has("member")).toBe(false);
  });

  it("FinesPage kutuphaneci tahsil eder, iptal butonu gormez (C-2)", async () => {
    document.cookie = "csrftoken=tok";
    const fetchMock = vi.fn(async (url: URL, init?: RequestInit) => {
      if (url.pathname.endsWith("/kimlik/me/")) return jsonResp(ME.kutuphaneci);
      if (url.pathname.endsWith("/ceza/7/tahsil/") && init?.method === "POST") {
        return jsonResp({ ...FINE, status: "ODENDI", status_display: "Ödendi", paid_date: "2026-12-09" });
      }
      return jsonResp(page([FINE]));
    });
    vi.stubGlobal("fetch", fetchMock);

    renderPage(<FinesPage />);
    expect(await screen.findByText("Cezalar ve tahsilat")).toBeTruthy();
    const listCall = fetchMock.mock.calls.find(([u]) => (u as URL).pathname === "/api/ceza/");
    expect((listCall![0] as URL).searchParams.get("status")).toBe("ODENMEDI");
    expect(screen.queryByRole("button", { name: "İptal" })).toBeNull();

    await userEvent.setup().click(await screen.findByRole("button", { name: "Tahsil et" }));
    expect(await screen.findByText(/60,00 TL tahsil edildi/)).toBeTruthy();
  });

  it("FinesPage admin gerekce yazarak iptal eder (C-4)", async () => {
    document.cookie = "csrftoken=tok";
    const fetchMock = vi.fn(async (url: URL, init?: RequestInit) => {
      if (url.pathname.endsWith("/kimlik/me/")) return jsonResp(ME.admin);
      if (url.pathname.endsWith("/ceza/7/iptal/") && init?.method === "POST") {
        return jsonResp({ ...FINE, status: "IPTAL", status_display: "İptal", cancel_reason: JSON.parse(String(init.body)).reason });
      }
      return jsonResp(page([FINE]));
    });
    vi.stubGlobal("fetch", fetchMock);

    renderPage(<FinesPage />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "İptal" }));
    const submit = screen.getByRole("button", { name: "İptal et" });
    expect((submit as HTMLButtonElement).disabled).toBe(true); // gerekce bos
    await user.type(screen.getByLabelText(/İptal gerekçesi/), "Sistem hatası");
    await user.click(submit);
    expect(await screen.findByText(/ceza iptal edildi/)).toBeTruthy();
    const call = fetchMock.mock.calls.find(([u]) => (u as URL).pathname.endsWith("/iptal/"));
    expect(JSON.parse(String(call![1]!.body))).toEqual({ reason: "Sistem hatası" });
  });

  it("RecommendationsPage stratejiyi ve kitaplari gosterir (ML-1)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: URL) => {
        if (url.pathname.endsWith("/kimlik/me/")) return jsonResp(ME.uye);
        return jsonResp({
          member: 10,
          strategy: "POPULERLIK",
          results: [{ id: 11, title: "The Little Prince", turkish_title: "Küçük Prens", author_names: ["Antoine de Saint-Exupéry"], year: 1943 }],
        });
      }),
    );

    renderPage(<RecommendationsPage />);
    const link = await screen.findByRole("link", { name: "Küçük Prens" });
    expect(link.getAttribute("href")).toBe("/kitap/11");
    expect(screen.getByText("Popüler")).toBeTruthy();
    expect(screen.getByText(/1943/)).toBeTruthy();
  });

  it("RecommendationsPage personel uye no girmeden istek atmaz", async () => {
    const fetchMock = vi.fn(async (url: URL) => {
      if (url.pathname.endsWith("/kimlik/me/")) return jsonResp(ME.kutuphaneci);
      return jsonResp({ member: 10, strategy: "ALS", results: [] });
    });
    vi.stubGlobal("fetch", fetchMock);

    renderPage(<RecommendationsPage />);
    const input = await screen.findByLabelText("Üye no");
    expect(fetchMock.mock.calls.some(([u]) => (u as URL).pathname === "/api/oneri/")).toBe(false);
    await userEvent.setup().type(input, "10");
    expect(await screen.findByText("Size özel")).toBeTruthy();
  });

  it("NotificationsPage bildirimleri listeler ve okundu yapar; rozet okunmamis sayisini gosterir (B-1)", async () => {
    document.cookie = "csrftoken=tok";
    let read = false;
    const fetchMock = vi.fn(async (url: URL, init?: RequestInit) => {
      if (url.pathname.endsWith("/bildirim/okunmamis/")) return jsonResp({ count: read ? 0 : 1 });
      if (url.pathname.endsWith("/bildirim/3/okundu/") && init?.method === "POST") {
        read = true;
        return jsonResp({});
      }
      return jsonResp(
        page([{ id: 3, type: "NUSHA_AYRILDI", type_display: "Rezervasyon hazır", message: "Rezervasyonunuz hazır: «Dune»", is_read: read, created_at: "2026-12-09T08:00:00Z" }]),
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    renderPage(
      <>
        <NotificationBell />
        <NotificationsPage />
      </>,
    );
    expect(await screen.findByRole("link", { name: "Bildirimler, 1 okunmamış" })).toBeTruthy();
    const item = (await screen.findByText(/Rezervasyonunuz hazır/)).closest("li")!;
    expect(within(item).getByRole("link", { name: "Git" }).getAttribute("href")).toBe("/rezervasyonlar");

    await userEvent.setup().click(within(item).getByRole("button", { name: "Okundu" }));
    expect(await screen.findByRole("link", { name: "Bildirimler" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Okundu" })).toBeNull();
  });
});
