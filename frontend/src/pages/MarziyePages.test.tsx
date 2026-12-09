import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { AuditLogsPage } from "./AuditLogsPage";
import { CopiesPage } from "./CopiesPage";
import { ReportsPage } from "./ReportsPage";
import { ReservationsPage } from "./ReservationsPage";
import { SettingsPage } from "./SettingsPage";

// Recharts ResponsiveContainer jsdom'da genislik olcemedigi icin basit sarmalayici.
vi.mock("recharts", async () => {
  const actual = await vi.importActual<typeof import("recharts")>("recharts");
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: ReactNode }) => <div style={{ width: 600, height: 300 }}>{children}</div>,
  };
});

function renderWithQuery(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

function jsonResp(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

describe("Marziye modulleri arayuz testleri", () => {
  it("CopiesPage nushalari listeler ve kayip aksiyonunu cagirir (N-1..N-4)", async () => {
    document.cookie = "csrftoken=tok";
    const fetchMock = vi.fn(async (url: URL, init?: RequestInit) => {
      if (url.pathname.endsWith("/katalog/books/")) {
        return jsonResp({ count: 1, next: null, previous: null, results: [{ id: 1, title: "Dune", turkish_title: "Dune", available_copies: 1 }] });
      }
      if (url.pathname.endsWith("/katalog/copies/5/kayip/") && init?.method === "POST") {
        return jsonResp({ id: 5, book: 1, book_title: "Dune", barcode: "KB000005", status: "KAYIP", status_display: "Kayıp", acquired_date: "2026-11-01", created_fines: [{ id: 1, type: "KAYIP", amount: "200.00" }] });
      }
      return jsonResp({
        count: 1,
        next: null,
        previous: null,
        results: [{ id: 5, book: 1, book_title: "Dune", barcode: "KB000005", status: "ODUNCTE", status_display: "Ödünçte", acquired_date: "2026-11-01" }],
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithQuery(<CopiesPage />);
    expect(await screen.findByText("KB000005")).toBeTruthy();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Kayıp" }));
    expect(await screen.findByText(/kayıp olarak işaretlendi/i)).toBeTruthy();
  });

  it("ReservationsPage uye icin rezervasyonlari gosterir ve iptal eder (R-1..R-3)", async () => {
    document.cookie = "csrftoken=tok";
    const fetchMock = vi.fn(async (url: URL, init?: RequestInit) => {
      if (url.pathname.endsWith("/kimlik/me/")) {
        return jsonResp({ id: 2, username: "ayse@test.com", roles: ["Üye"], member: { id: 10, name: "Ayşe", status: "AKTIF" } });
      }
      if (url.pathname.endsWith("/katalog/books/")) {
        return jsonResp({ count: 1, next: null, previous: null, results: [{ id: 1, title: "Dune", turkish_title: "", available_copies: 0 }] });
      }
      if (url.pathname.endsWith("/rezervasyon/7/iptal/") && init?.method === "POST") {
        return jsonResp({ id: 7, book: 1, book_title: "Dune", member: 10, member_name: "Ayşe", copy: null, copy_barcode: null, status: "IPTAL", status_display: "İptal", created_at: "2026-12-01T10:00:00Z", pickup_deadline: null, queue_position: null });
      }
      return jsonResp({
        count: 1,
        next: null,
        previous: null,
        results: [{ id: 7, book: 1, book_title: "Dune", member: 10, member_name: "Ayşe", copy: null, copy_barcode: null, status: "BEKLIYOR", status_display: "Bekliyor", created_at: "2026-12-01T10:00:00Z", pickup_deadline: null, queue_position: 1 }],
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithQuery(<ReservationsPage />);
    expect(await screen.findByText("1.")).toBeTruthy();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "İptal et" }));
    expect(await screen.findByText(/iptal edildi/i)).toBeTruthy();
  });

  it("SettingsPage ayarlari yukler ve PATCH ile kaydeder (Y-1)", async () => {
    document.cookie = "csrftoken=tok";
    const items = [
      { key: "loan_period_days", label: "Ödünç süresi", unit: "gün", value_type: "int", default: "14", value: "14" },
      { key: "debt_limit", label: "Borç limiti", unit: "TL", value_type: "decimal", default: "50", value: "50" },
    ];
    const fetchMock = vi.fn(async (_url: URL, init?: RequestInit) => {
      if (init?.method === "PATCH") return jsonResp(items);
      return jsonResp(items);
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithQuery(<SettingsPage />);
    const input = await screen.findByLabelText(/Ödünç süresi/i);
    const user = userEvent.setup();
    await user.clear(input);
    await user.type(input, "21");
    await user.click(screen.getByRole("button", { name: "Değişiklikleri kaydet" }));
    expect(await screen.findByText(/Ayarlar kaydedildi/i)).toBeTruthy();
  });

  it("AuditLogsPage kayitlari gosterir ve export baglantilari sunar (Y-2, Y-3)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: URL) => {
        if (url.pathname.endsWith("/filters/")) {
          return jsonResp({ actions: ["AYAR_DEGISTIRILDI"], entities: ["Setting"], users: [{ id: 1, username: "admin" }] });
        }
        return jsonResp({
          count: 1,
          next: null,
          previous: null,
          results: [{ id: 1, user: 1, username: "admin", action: "AYAR_DEGISTIRILDI", entity: "Setting", entity_id: "debt_limit", detail: "50 → 75", timestamp: "2026-12-01T10:00:00Z" }],
        });
      }),
    );

    renderWithQuery(<AuditLogsPage />);
    expect(await screen.findByText("50 → 75")).toBeTruthy();
    expect(screen.getByRole("link", { name: "CSV indir" }).getAttribute("href")).toContain("/api/yonetim/audit-logs/export/csv/");
    expect(screen.getByRole("link", { name: "PDF indir" }).getAttribute("href")).toContain("/api/yonetim/audit-logs/export/pdf/");
  });

  it("ReportsPage dashboard kartlarini ve sekmelerini render eder (RP-1..RP-5)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: URL) => {
        if (url.pathname.endsWith("/rapor/dashboard/")) {
          return jsonResp({
            total_books: 2000, active_books: 1995, total_copies: 4784, available_copies: 4700, borrowed_copies: 80, reserved_copies: 4,
            lost_copies: 0, damaged_copies: 0, inactive_copies: 0, total_members: 3000, active_members: 2990, suspended_members: 10,
            total_loans: 50361, active_loans: 80, overdue_loans: 5, active_reservations: 12, waiting_reservations: 8, ready_reservations: 4,
            unpaid_fines_count: 3, unpaid_fines_total: "260.00", paid_fines_total: "120.00",
            copy_status_distribution: [{ status: "MUSAIT", label: "Müsait", count: 4700 }],
            monthly_loans: [{ month: "2026-12", count: 42 }],
          });
        }
        if (url.pathname.endsWith("/rapor/populer/")) {
          return jsonResp({
            filters: { date_from: null, date_to: null, limit: 10 },
            top_books: [{ book_id: 1, title: "Dune", turkish_title: "Dune", authors: "Frank Herbert", loan_count: 55, available_copies: 2 }],
            top_categories: [{ category_id: 1, name: "Bilim Kurgu", loan_count: 120 }],
          });
        }
        return jsonResp({});
      }),
    );

    renderWithQuery(<ReportsPage />);
    expect(await screen.findByText("4784")).toBeTruthy();
    expect(screen.getByRole("link", { name: "CSV indir" }).getAttribute("href")).toContain("/api/rapor/export/dashboard/csv/");

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Popüler Kitap ve Kategoriler" }));
    expect(await screen.findByText("Frank Herbert")).toBeTruthy();
  });
});
