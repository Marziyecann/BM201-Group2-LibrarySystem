import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";

import { hasRole, useMe } from "@/auth/auth";
import { ErrorAlert, Pager, SuccessAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";
import type { Book, Category } from "@/lib/types";

import { BookFormCard } from "./catalog/BookFormCard";
import { CategoriesTab } from "./catalog/CategoriesTab";
import { NamedEntityTab } from "./catalog/NamedEntityTab";

type Tab = "books" | "authors" | "publishers" | "categories";

const EMPTY_FILTERS = {
  search: "",
  category: "",
  year_min: "",
  year_max: "",
  available: "",
  include_inactive: "",
  page: 1,
};

/** KT-1..KT-6 Katalog ekrani: arama, gelismis filtreleme, kitap/yazar/yayinevi/kategori yonetimi ve kapak yukleme. */
export function CatalogPage() {
  const qc = useQueryClient();
  const { data: me } = useMe();
  const isStaff = hasRole(me, "Admin", "Kütüphaneci");
  const [searchParams, setSearchParams] = useSearchParams();
  const initialQ = searchParams.get("q") ?? "";

  const [tab, setTab] = useState<Tab>("books");
  const [notice, setNotice] = useState("");

  const [searchInput, setSearchInput] = useState(initialQ);
  const [filters, setFilters] = useState({ ...EMPTY_FILTERS, search: initialQ });

  useEffect(() => {
    const q = searchParams.get("q") ?? "";
    setSearchInput(q);
    setFilters((prev) => (prev.search === q ? prev : { ...prev, search: q, page: 1 }));
  }, [searchParams]);

  const [showBookForm, setShowBookForm] = useState(false);
  const [editingBook, setEditingBook] = useState<Book | null>(null);

  const categories = useQuery({
    queryKey: ["katalog-categories"],
    queryFn: () => api<Category[]>("/katalog/categories/"),
  });

  const books = useQuery({
    queryKey: ["katalog-books", filters],
    queryFn: () => api<Page<Book>>("/katalog/books/", { params: filters }),
    placeholderData: keepPreviousData,
  });

  const toggleBookActive = useMutation({
    mutationFn: async ({ id, active }: { id: number; active: boolean }) => {
      if (active) await api<void>(`/katalog/books/${id}/`, { method: "DELETE" });
      else await api<Book>(`/katalog/books/${id}/aktiflestir/`, { method: "POST" });
    },
    onSuccess: (_res, { active }) => {
      setNotice(active ? "Kitap hizmet dışı bırakıldı." : "Kitap tekrar aktifleştirildi.");
      qc.invalidateQueries({ queryKey: ["katalog-books"] });
    },
  });

  function switchTab(next: Tab) {
    setTab(next);
    setNotice("");
    toggleBookActive.reset();
  }

  function submitSearch(e: FormEvent) {
    e.preventDefault();
    const q = searchInput.trim();
    if (q) setSearchParams({ q });
    else setSearchParams({});
    setFilters((prev) => ({ ...prev, search: q, page: 1 }));
  }

  function openNewBook() {
    setEditingBook(null);
    setShowBookForm(true);
    setNotice("");
    toggleBookActive.reset();
  }

  function startEditBook(book: Book) {
    setEditingBook(book);
    setShowBookForm(true);
    setNotice("");
    toggleBookActive.reset();
  }

  function closeBookForm() {
    setShowBookForm(false);
    setEditingBook(null);
  }

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-semibold">Katalog</h1>
        {isStaff && (
          <div className="flex flex-wrap gap-2" role="tablist">
            {(
              [
                ["books", "Kitaplar"],
                ["authors", "Yazarlar"],
                ["publishers", "Yayınevleri"],
                ["categories", "Kategoriler"],
              ] as [Tab, string][]
            ).map(([key, label]) => (
              <Button key={key} variant={tab === key ? "default" : "outline"} size="sm" onClick={() => switchTab(key)}>
                {label}
              </Button>
            ))}
          </div>
        )}
      </div>

      {notice && <SuccessAlert>{notice}</SuccessAlert>}

      {tab === "books" && (
        <>
          <ErrorAlert error={books.error || toggleBookActive.error} />

          {isStaff && (
            <div className="flex justify-end">
              <Button
                size="sm"
                variant={showBookForm ? "outline" : "default"}
                onClick={showBookForm ? closeBookForm : openNewBook}
              >
                {showBookForm ? "Formu kapat" : "Yeni kitap ekle"}
              </Button>
            </div>
          )}

          {isStaff && showBookForm && (
            <BookFormCard
              key={editingBook?.id ?? "new"}
              editingBook={editingBook}
              categories={categories.data}
              onClose={closeBookForm}
              onNotice={setNotice}
            />
          )}

          <Card>
            <CardHeader>
              <CardTitle>Kitap arama ve filtreleme</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-4">
              <form className="flex flex-wrap items-end gap-3" onSubmit={submitSearch}>
                <Label className="min-w-60 flex-1">
                  Başlık, Türkçe başlık, yazar veya ISBN
                  <Input
                    placeholder="Örn. Uçurtma Avcısı, Orwell, 978..."
                    value={searchInput}
                    onChange={(e) => setSearchInput(e.target.value)}
                  />
                </Label>
                <Button type="submit">Ara</Button>
              </form>

              <div className="flex flex-wrap items-end gap-3">
                <Label>
                  Kategori
                  <Select
                    aria-label="Kategori filtresi"
                    value={filters.category}
                    onChange={(e) => setFilters({ ...filters, category: e.target.value, page: 1 })}
                  >
                    <option value="">Tüm kategoriler</option>
                    {categories.data?.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </Select>
                </Label>

                <Label>
                  En az yıl
                  <Input
                    type="number"
                    placeholder="1950"
                    className="w-24"
                    value={filters.year_min}
                    onChange={(e) => setFilters({ ...filters, year_min: e.target.value, page: 1 })}
                  />
                </Label>

                <Label>
                  En fazla yıl
                  <Input
                    type="number"
                    placeholder="2026"
                    className="w-24"
                    value={filters.year_max}
                    onChange={(e) => setFilters({ ...filters, year_max: e.target.value, page: 1 })}
                  />
                </Label>

                <Label>
                  Müsaitlik
                  <Select
                    aria-label="Müsaitlik filtresi"
                    value={filters.available}
                    onChange={(e) => setFilters({ ...filters, available: e.target.value, page: 1 })}
                  >
                    <option value="">Tümü</option>
                    <option value="1">Yalnızca müsait olanlar</option>
                    <option value="0">Müsait nüshası olmayanlar</option>
                  </Select>
                </Label>

                {isStaff && (
                  <label className="flex h-9 items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={filters.include_inactive === "1"}
                      onChange={(e) => setFilters({ ...filters, include_inactive: e.target.checked ? "1" : "", page: 1 })}
                    />
                    Hizmet dışı kitapları göster
                  </label>
                )}

                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setSearchInput("");
                    setSearchParams({});
                    setFilters(EMPTY_FILTERS);
                  }}
                >
                  Filtreleri temizle
                </Button>
              </div>

              <Table>
                <thead>
                  <tr>
                    <Th>Kitap</Th>
                    <Th>Yazarlar</Th>
                    <Th>Kategoriler</Th>
                    <Th>Yıl</Th>
                    <Th>Müsaitlik</Th>
                    <Th />
                  </tr>
                </thead>
                <tbody>
                  {books.data?.results.map((b) => (
                    <tr key={b.id} className={!b.is_active ? "opacity-60" : ""}>
                      <Td>
                        <div className="flex items-center gap-3">
                          {b.cover_image ? (
                            <img src={b.cover_image} alt={b.title} className="h-12 w-8 shrink-0 rounded border object-cover" />
                          ) : (
                            <div className="flex h-12 w-8 shrink-0 items-center justify-center rounded border bg-muted text-xs font-medium text-muted-foreground">
                              {b.title.slice(0, 1).toUpperCase()}
                            </div>
                          )}
                          <div className="grid gap-0.5">
                            <Link to={`/kitap/${b.id}`} className="font-medium text-primary hover:underline">
                              {b.turkish_title || b.title}
                            </Link>
                            {b.turkish_title && <span className="text-xs text-muted-foreground">{b.title}</span>}
                            {b.isbn && <span className="text-xs text-muted-foreground">ISBN: {b.isbn}</span>}
                          </div>
                        </div>
                      </Td>
                      <Td>{b.author_names.join(", ") || "—"}</Td>
                      <Td>
                        <div className="flex flex-wrap gap-1">
                          {b.category_names.map((name) => (
                            <Badge key={name}>{name}</Badge>
                          ))}
                        </div>
                      </Td>
                      <Td>{b.year ?? "—"}</Td>
                      <Td>
                        <div className="flex flex-wrap gap-1">
                          <Badge tone={b.available_copies > 0 ? "success" : "neutral"}>
                            {b.available_copies > 0 ? `${b.available_copies} müsait` : "Müsait yok"}
                          </Badge>
                          {!b.is_active && <Badge tone="danger">Hizmet dışı</Badge>}
                        </div>
                      </Td>
                      <Td className="text-right">
                        <div className="flex justify-end gap-2">
                          <Link
                            to={`/kitap/${b.id}`}
                            className="inline-flex h-8 items-center rounded-md border px-2.5 text-xs font-medium hover:bg-muted"
                          >
                            Detay
                          </Link>
                          {isStaff && (
                            <>
                              <Button size="sm" variant="outline" onClick={() => startEditBook(b)}>
                                Düzenle
                              </Button>
                              <Button
                                size="sm"
                                variant={b.is_active ? "outline" : "default"}
                                disabled={toggleBookActive.isPending}
                                onClick={() => toggleBookActive.mutate({ id: b.id, active: b.is_active })}
                              >
                                {b.is_active ? "Hizmet dışı" : "Aktifleştir"}
                              </Button>
                            </>
                          )}
                        </div>
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </Table>

              {books.data && books.data.results.length === 0 && (
                <p className="text-sm text-muted-foreground">Arama veya filtrelere uyan kitap bulunamadı.</p>
              )}

              {books.data && (
                <Pager page={filters.page} count={books.data.count} onChange={(page) => setFilters({ ...filters, page })} />
              )}
            </CardContent>
          </Card>
        </>
      )}

      {tab === "authors" && isStaff && (
        <NamedEntityTab
          endpoint="/katalog/authors/"
          queryKey="katalog-authors"
          pickerQueryKey="katalog-authors-picker"
          title="Yazar yönetimi (KT-2)"
          entityLabel="Yazar"
          searchPlaceholder="Yazar ara..."
          onNotice={setNotice}
        />
      )}

      {tab === "publishers" && isStaff && (
        <NamedEntityTab
          endpoint="/katalog/publishers/"
          queryKey="katalog-publishers"
          pickerQueryKey="katalog-publishers-picker"
          title="Yayınevi yönetimi (KT-2)"
          entityLabel="Yayınevi"
          searchPlaceholder="Yayınevi ara..."
          onNotice={setNotice}
        />
      )}

      {tab === "categories" && isStaff && <CategoriesTab categories={categories.data} onNotice={setNotice} />}
    </>
  );
}
