import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { describe, expect, it, vi } from "vitest";

import { AssistantPage } from "./AssistantPage";
import { BookDetailPage } from "./BookDetailPage";
import { CatalogPage } from "./CatalogPage";
import { ModelStatusPage } from "./ModelStatusPage";
import { RulesPage } from "./RulesPage";

vi.mock("recharts", async () => {
  const actual = await vi.importActual<typeof import("recharts")>("recharts");
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: ReactNode }) => <div style={{ width: 600, height: 300 }}>{children}</div>,
  };
});

function renderPage(ui: ReactNode, initialEntry = "/") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <Routes>
          <Route path="*" element={ui} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function jsonResp(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

describe("Enes modulleri arayuz testleri (KT-1..KT-6, ML-5, ML-6)", () => {
  it("CatalogPage ?q= parametresini okur, filtreler ve personel kategori ekler", async () => {
    document.cookie = "csrftoken=tok";
    const categories = [{ id: 1, name: "Klasik", parent: null, parent_name: null, book_count: 1 }];
    const fetchMock = vi.fn(async (url: URL, init?: RequestInit) => {
      if (url.pathname.endsWith("/kimlik/me/")) {
        return jsonResp({ id: 1, username: "admin", roles: ["Admin"], member: null });
      }
      if (url.pathname.endsWith("/katalog/categories/")) {
        if (init?.method === "POST") {
          return jsonResp({ id: 2, name: "Bilim Kurgu", parent: null, parent_name: null, book_count: 0 }, 201);
        }
        return jsonResp(categories);
      }
      if (url.pathname.endsWith("/katalog/books/")) {
        return jsonResp({
          count: 1,
          next: null,
          previous: null,
          results: [
            {
              id: 11,
              title: "The Kite Runner",
              turkish_title: "Uçurtma Avcısı",
              isbn: "9781594631931",
              year: 2003,
              description: "",
              publisher: null,
              publisher_name: null,
              authors: [1],
              author_names: ["Khaled Hosseini"],
              categories: [1],
              category_names: ["Klasik"],
              cover_image: null,
              is_active: true,
              created_at: "2024-01-01T00:00:00Z",
              available_copies: 2,
            },
          ],
        });
      }
      return jsonResp({ count: 0, next: null, previous: null, results: [] });
    });
    vi.stubGlobal("fetch", fetchMock);

    renderPage(<CatalogPage />, "/katalog?q=u%C3%A7urtma");
    expect(await screen.findByText("Uçurtma Avcısı")).toBeTruthy();
    expect(screen.getByText("2 müsait")).toBeTruthy();

    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText("Müsaitlik filtresi"), "1");
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("available=1"))).toBe(true);

    await user.click(screen.getByRole("button", { name: "Kategoriler" }));
    await user.type(await screen.findByLabelText(/Yeni kategori adı/i), "Bilim Kurgu");
    await user.click(screen.getByRole("button", { name: "Ekle" }));
    expect(await screen.findByText(/Kategori "Bilim Kurgu" eklendi/i)).toBeTruthy();
  });

  it("BookDetailPage kitap detayini, nushalari ve benzer kitaplari gosterir", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: URL) => {
        if (url.pathname.endsWith("/kimlik/me/")) {
          return jsonResp({ id: 2, username: "uye", roles: ["Üye"], member: { id: 5, name: "Ayşe", status: "AKTIF" } });
        }
        if (url.pathname.endsWith("/katalog/books/11/")) {
          return jsonResp({
            id: 11,
            title: "The Kite Runner",
            turkish_title: "Uçurtma Avcısı",
            isbn: "9781594631931",
            year: 2003,
            description: "Roman özeti.",
            publisher: 1,
            publisher_name: "Everest",
            authors: [1],
            author_names: ["Khaled Hosseini"],
            categories: [1],
            category_names: ["Klasik"],
            cover_image: null,
            is_active: true,
            created_at: "2024-01-01T00:00:00Z",
            available_copies: 1,
          });
        }
        if (url.pathname.endsWith("/katalog/copies/")) {
          return jsonResp({
            count: 1,
            next: null,
            previous: null,
            results: [{ id: 1, book: 11, book_title: "The Kite Runner", barcode: "KB000011", status: "MUSAIT", status_display: "Müsait", acquired_date: "2024-01-01" }],
          });
        }
        if (url.pathname.endsWith("/oneri/benzer/11/")) {
          return jsonResp({
            book: 11,
            results: [{ id: 67, title: "A Thousand Splendid Suns", turkish_title: "Bin Muhteşem Güneş", author_names: ["Khaled Hosseini"], year: 2007 }],
          });
        }
        return jsonResp({});
      }),
    );

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={["/kitap/11"]}>
          <Routes>
            <Route path="/kitap/:id" element={<BookDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(await screen.findByText("Uçurtma Avcısı")).toBeTruthy();
    expect(await screen.findByText("KB000011")).toBeTruthy();
    expect(await screen.findByText("Bin Muhteşem Güneş")).toBeTruthy();
    expect(await screen.findByText(/2007/)).toBeTruthy();
  });

  it("AssistantPage soru sorar, kitap onerilerini ve kapsam disi seceneklerini gosterir (ML-5)", async () => {
    document.cookie = "csrftoken=tok";
    let callCount = 0;
    const fetchMock = vi.fn(async (_url: URL, _init?: RequestInit) => {
      callCount += 1;
      if (callCount === 1) {
        return jsonResp({
          model_loaded: true,
          understood: true,
          intent: "musaitlik",
          confidence: 0.91,
          reply: "Hangi kitabın müsaitliğini sordunuz?",
          redirect_url: null,
          needs_clarification: true,
          book_suggestions: [
            { id: 24, title: "Harry Potter and the Goblet of Fire", turkish_title: "Harry Potter ve Ateş Kadehi", score: 90, available_copies: 2, total_copies: 3, url: "/kitap/24" },
          ],
          options: [],
        });
      }
      return jsonResp({
        model_loaded: true,
        understood: false,
        intent: "kapsam_disi",
        confidence: 0.25,
        reply: "Sorunuzu tam anlayamadım.",
        redirect_url: null,
        needs_clarification: false,
        book_suggestions: [],
        options: [{ label: "Kitap ara", url: "/katalog", sample_query: "Kitap ara" }],
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    renderPage(<AssistantPage />, "/asistan");
    const user = userEvent.setup();
    const input = screen.getByLabelText("Asistana sor");
    await user.type(input, "harry potter müsait mi");
    await user.click(screen.getByRole("button", { name: "Gönder" }));
    expect(await screen.findByText("Harry Potter ve Ateş Kadehi")).toBeTruthy();

    await user.type(input, "hava nasıl");
    await user.click(screen.getByRole("button", { name: "Gönder" }));
    expect(await screen.findByRole("button", { name: "Kitap ara" })).toBeTruthy();
  });

  it("RulesPage kurallari listeler", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResp({
          rules: [{ key: "loan_period_days", label: "Ödünç süresi", unit: "gün", value_type: "int", default: "14", value: "14" }],
        }),
      ),
    );
    renderPage(<RulesPage />, "/kurallar");
    expect(await screen.findByText("Ödünç süresi")).toBeTruthy();
    expect(await screen.findByText("14 gün")).toBeTruthy();
  });

  it("ModelStatusPage metrikleri gosterir ve yeniden egitimi tetikler (ML-6)", async () => {
    document.cookie = "csrftoken=tok";
    const fetchMock = vi.fn(async (url: URL, init?: RequestInit) => {
      if (url.pathname.endsWith("/asistan/model-durumu/yeniden-egit/") && init?.method === "POST") {
        return jsonResp({
          als: { id: 3, model_name: "ALS", model_display: "ALS", version: 2, trained_at: "2026-12-09T17:00:00Z", params: {}, metrics: { decision: "Doğrulama NDCG@10 0.1100 >= aktif v1 0.1000; aktif yapıldı." }, is_active: true },
          item_knn: { id: 4, model_name: "ITEM_KNN", model_display: "Item-kNN", version: 2, trained_at: "2026-12-09T17:00:00Z", params: {}, metrics: { decision: "Doğrulama NDCG@10 0.1200 >= aktif v1 0.1100; aktif yapıldı." }, is_active: true },
          recommendation_count: 30000,
          similar_book_count: 19847,
        });
      }
      return jsonResp({
        recommender: {
          active_runs: {
            ALS: { id: 1, model_name: "ALS", model_display: "ALS", version: 1, trained_at: "2026-12-01T10:00:00Z", params: {}, metrics: { loans: 50361, decision: "Karşılaştırılacak aktif model yok; aktif yapıldı." }, is_active: true },
          },
          history: [
            { id: 1, model_name: "ALS", model_display: "ALS", version: 1, trained_at: "2026-12-01T10:00:00Z", params: {}, metrics: { loans: 50361, decision: "Karşılaştırılacak aktif model yok; aktif yapıldı." }, is_active: true },
          ],
          recommendation_count: 30000,
          similar_book_count: 19847,
          comparison: {
            date: "2026-11-29",
            data: { members: 3000, books: 1985, loans: 50361, train: 35253, val: 5072, test: 10036 },
            final: {
              "Item-kNN": {
                params: { k_neighbors: 200 },
                validation: { "precision@10": 0.031, "recall@10": 0.184, "ndcg@10": 0.1138, coverage: 0.77, fit_seconds: 0.04 },
                test: { "precision@10": 0.0448, "recall@10": 0.1338, "ndcg@10": 0.1019, coverage: 0.726, fit_seconds: 0.08 },
              },
            },
          },
        },
        assistant: {
          model_loaded: true,
          active_model: "berturk_onnx",
          threshold: 0.42,
          version: 1,
          trained_at: "2026-12-09T17:00:00Z",
          authors_included: ["enes", "marziye"],
          comparison: {
            date: "2026-12-09",
            data: { train_count: 2002, free_total: 280, val_count: 120, test_count: 160, authors: ["enes", "marziye"] },
            selected: { active_model: "berturk_onnx", threshold: 0.42 },
            models: {
              "TF-IDF + LogisticRegression": {
                param_summary: "C=10.0",
                threshold: 0.28,
                fit_seconds: 0.5,
                validation_raw: { accuracy: 0.6, macro_f1: 0.57, per_intent_f1: { kitap_arama: 0.7 } },
                test_raw: { accuracy: 0.65, macro_f1: 0.64, per_intent_f1: { kitap_arama: 0.72 } },
                test_thresholded: { accuracy: 0.65, macro_f1: 0.64, per_intent_f1: { kitap_arama: 0.72 } },
              },
            },
          },
        },
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    renderPage(<ModelStatusPage />, "/modeller");
    expect(await screen.findByText("berturk_onnx")).toBeTruthy();
    expect(await screen.findByText("0.1019")).toBeTruthy();
    expect(await screen.findByText(/Karşılaştırılacak aktif model yok/)).toBeTruthy();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Öneri Modellerini Yeniden Eğit" }));
    expect(await screen.findByText(/Öneri modelleri yeniden eğitildi: ALS v2.*Doğrulama NDCG@10 0\.1100/i)).toBeTruthy();
  });

  it("CatalogPage duzenlemede ilk 20 disindaki yazar chip ve yayinevini gorunur tutar", async () => {
    document.cookie = "csrftoken=tok";
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: URL) => {
        if (url.pathname.endsWith("/kimlik/me/")) {
          return jsonResp({ id: 1, username: "admin", roles: ["Admin"], member: null });
        }
        if (url.pathname.endsWith("/katalog/categories/")) {
          return jsonResp([]);
        }
        if (url.pathname.endsWith("/katalog/authors/")) {
          return jsonResp({ count: 1, next: null, previous: null, results: [{ id: 1, name: "Başka Yazar", book_count: 1 }] });
        }
        if (url.pathname.endsWith("/katalog/publishers/")) {
          return jsonResp({ count: 1, next: null, previous: null, results: [{ id: 1, name: "Başka Yayınevi", book_count: 1 }] });
        }
        if (url.pathname.endsWith("/katalog/books/")) {
          return jsonResp({
            count: 1,
            next: null,
            previous: null,
            results: [
              {
                id: 99,
                title: "Dune",
                turkish_title: "Dune",
                isbn: "",
                year: 1965,
                description: "",
                publisher: 55,
                publisher_name: "İthaki",
                authors: [42],
                author_names: ["Frank Herbert"],
                categories: [],
                category_names: [],
                cover_image: null,
                is_active: true,
                created_at: "2024-01-01T00:00:00Z",
                available_copies: 1,
              },
            ],
          });
        }
        return jsonResp({ count: 0, next: null, previous: null, results: [] });
      }),
    );

    renderPage(<CatalogPage />, "/katalog");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Düzenle" }));
    expect(await screen.findByText(/Frank Herbert ×/)).toBeTruthy();
    expect(screen.getByRole("option", { name: "İthaki" })).toBeTruthy();
  });

  it("BookDetailPage kitap 404 dondugunde nushalar ve benzer kitap kartlarini gizler", async () => {
    const fetchMock = vi.fn(async (url: URL) => {
      if (url.pathname.endsWith("/kimlik/me/")) {
        return jsonResp({ id: 2, username: "uye", roles: ["Üye"], member: { id: 5, name: "Ayşe", status: "AKTIF" } });
      }
      if (url.pathname.endsWith("/katalog/books/11/")) {
        return jsonResp({ detail: "Kitap bulunamadı." }, 404);
      }
      return jsonResp({ results: [] });
    });
    vi.stubGlobal("fetch", fetchMock);

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={["/kitap/11"]}>
          <Routes>
            <Route path="/kitap/:id" element={<BookDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(await screen.findByText("Kitap bulunamadı.")).toBeTruthy();
    expect(screen.queryByText("Nüshalar")).toBeNull();
    expect(screen.queryByText("Bu kitabı alanlar şunları da aldı")).toBeNull();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/katalog/copies/"))).toBe(false);
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/oneri/benzer/"))).toBe(false);
  });
});
