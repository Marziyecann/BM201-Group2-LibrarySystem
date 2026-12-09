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
import type { Author, Book, Category, Publisher } from "@/lib/types";

type Tab = "books" | "authors" | "publishers" | "categories";

type BookFormState = {
  id: number | null;
  title: string;
  turkish_title: string;
  isbn: string;
  year: string;
  description: string;
  publisher: string;
  authors: number[];
  categories: number[];
  coverFile: File | null;
  existingCover: string | null;
};

const EMPTY_BOOK_FORM: BookFormState = {
  id: null,
  title: "",
  turkish_title: "",
  isbn: "",
  year: "",
  description: "",
  publisher: "",
  authors: [],
  categories: [],
  coverFile: null,
  existingCover: null,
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

  // Kitap arama ve filtre state'i
  const [searchInput, setSearchInput] = useState(initialQ);
  const [filters, setFilters] = useState({
    search: initialQ,
    category: "",
    year_min: "",
    year_max: "",
    available: "",
    include_inactive: "",
    page: 1,
  });

  useEffect(() => {
    const q = searchParams.get("q") ?? "";
    setSearchInput(q);
    setFilters((prev) => (prev.search === q ? prev : { ...prev, search: q, page: 1 }));
  }, [searchParams]);

  // Kitap ekleme/duzenleme formu
  const [showBookForm, setShowBookForm] = useState(false);
  const [bookForm, setBookForm] = useState<BookFormState>(EMPTY_BOOK_FORM);
  const [authorPickFilter, setAuthorPickFilter] = useState("");

  // Yazar / Yayinevi / Kategori yonetimi state'leri
  const [authorSearch, setAuthorSearch] = useState("");
  const [authorPage, setAuthorPage] = useState(1);
  const [authorEdit, setAuthorEdit] = useState<{ id: number | null; name: string }>({ id: null, name: "" });

  const [pubSearch, setPubSearch] = useState("");
  const [pubPage, setPubPage] = useState(1);
  const [pubEdit, setPubEdit] = useState<{ id: number | null; name: string }>({ id: null, name: "" });

  const [catEdit, setCatEdit] = useState<{ id: number | null; name: string; parent: string }>({ id: null, name: "", parent: "" });

  const categories = useQuery({
    queryKey: ["katalog-categories"],
    queryFn: () => api<Category[]>("/katalog/categories/"),
  });

  const books = useQuery({
    queryKey: ["katalog-books", filters],
    queryFn: () => api<Page<Book>>("/katalog/books/", { params: filters }),
    placeholderData: keepPreviousData,
  });

  const authorPicker = useQuery({
    queryKey: ["katalog-authors-picker", authorPickFilter],
    queryFn: () => api<Page<Author>>("/katalog/authors/", { params: { search: authorPickFilter.trim() } }),
    enabled: showBookForm,
    placeholderData: keepPreviousData,
  });

  const publisherPicker = useQuery({
    queryKey: ["katalog-publishers-picker"],
    queryFn: () => api<Page<Publisher>>("/katalog/publishers/"),
    enabled: showBookForm,
  });

  const authorsList = useQuery({
    queryKey: ["katalog-authors", authorSearch, authorPage],
    queryFn: () => api<Page<Author>>("/katalog/authors/", { params: { search: authorSearch.trim(), page: authorPage } }),
    enabled: tab === "authors",
    placeholderData: keepPreviousData,
  });

  const publishersList = useQuery({
    queryKey: ["katalog-publishers", pubSearch, pubPage],
    queryFn: () => api<Page<Publisher>>("/katalog/publishers/", { params: { search: pubSearch.trim(), page: pubPage } }),
    enabled: tab === "publishers",
    placeholderData: keepPreviousData,
  });

  const refreshBooks = () => qc.invalidateQueries({ queryKey: ["katalog-books"] });

  const saveBook = useMutation({
    mutationFn: async () => {
      const path = bookForm.id ? `/katalog/books/${bookForm.id}/` : "/katalog/books/";
      const method = bookForm.id ? "PATCH" : "POST";
      if (bookForm.coverFile) {
        const fd = new FormData();
        fd.append("title", bookForm.title.trim());
        fd.append("turkish_title", bookForm.turkish_title.trim());
        fd.append("isbn", bookForm.isbn.trim());
        if (bookForm.year.trim()) fd.append("year", bookForm.year.trim());
        fd.append("description", bookForm.description.trim());
        if (bookForm.publisher) fd.append("publisher", bookForm.publisher);
        for (const aid of bookForm.authors) fd.append("authors", String(aid));
        for (const cid of bookForm.categories) fd.append("categories", String(cid));
        fd.append("cover_image", bookForm.coverFile);
        return api<Book>(path, { method, body: fd });
      }
      return api<Book>(path, {
        method,
        body: {
          title: bookForm.title.trim(),
          turkish_title: bookForm.turkish_title.trim(),
          isbn: bookForm.isbn.trim(),
          year: bookForm.year.trim() ? Number(bookForm.year.trim()) : null,
          description: bookForm.description.trim(),
          publisher: bookForm.publisher ? Number(bookForm.publisher) : null,
          authors: bookForm.authors,
          categories: bookForm.categories,
        },
      });
    },
    onSuccess: (saved) => {
      setNotice(bookForm.id ? `"${saved.title}" güncellendi.` : `"${saved.title}" kataloğa eklendi.`);
      setBookForm(EMPTY_BOOK_FORM);
      setShowBookForm(false);
      refreshBooks();
    },
  });

  const removeCover = useMutation({
    mutationFn: (bookId: number) => api<void>(`/katalog/books/${bookId}/cover/`, { method: "DELETE" }),
    onSuccess: () => {
      setBookForm((prev) => ({ ...prev, existingCover: null, coverFile: null }));
      setNotice("Kapak görseli kaldırıldı.");
      refreshBooks();
    },
  });

  const toggleBookActive = useMutation({
    mutationFn: async ({ id, active }: { id: number; active: boolean }) => {
      if (active) await api<void>(`/katalog/books/${id}/`, { method: "DELETE" });
      else await api<Book>(`/katalog/books/${id}/aktiflestir/`, { method: "POST" });
    },
    onSuccess: (_res, { active }) => {
      setNotice(active ? "Kitap hizmet dışı bırakıldı." : "Kitap tekrar aktifleştirildi.");
      refreshBooks();
    },
  });

  const saveAuthor = useMutation({
    mutationFn: () =>
      authorEdit.id
        ? api<Author>(`/katalog/authors/${authorEdit.id}/`, { method: "PATCH", body: { name: authorEdit.name.trim() } })
        : api<Author>("/katalog/authors/", { method: "POST", body: { name: authorEdit.name.trim() } }),
    onSuccess: (a) => {
      setNotice(authorEdit.id ? `Yazar "${a.name}" güncellendi.` : `Yazar "${a.name}" eklendi.`);
      setAuthorEdit({ id: null, name: "" });
      qc.invalidateQueries({ queryKey: ["katalog-authors"] });
      qc.invalidateQueries({ queryKey: ["katalog-authors-picker"] });
    },
  });

  const deleteAuthor = useMutation({
    mutationFn: (id: number) => api<void>(`/katalog/authors/${id}/`, { method: "DELETE" }),
    onSuccess: () => {
      setNotice("Yazar silindi.");
      qc.invalidateQueries({ queryKey: ["katalog-authors"] });
    },
  });

  const savePublisher = useMutation({
    mutationFn: () =>
      pubEdit.id
        ? api<Publisher>(`/katalog/publishers/${pubEdit.id}/`, { method: "PATCH", body: { name: pubEdit.name.trim() } })
        : api<Publisher>("/katalog/publishers/", { method: "POST", body: { name: pubEdit.name.trim() } }),
    onSuccess: (p) => {
      setNotice(pubEdit.id ? `Yayınevi "${p.name}" güncellendi.` : `Yayınevi "${p.name}" eklendi.`);
      setPubEdit({ id: null, name: "" });
      qc.invalidateQueries({ queryKey: ["katalog-publishers"] });
      qc.invalidateQueries({ queryKey: ["katalog-publishers-picker"] });
    },
  });

  const deletePublisher = useMutation({
    mutationFn: (id: number) => api<void>(`/katalog/publishers/${id}/`, { method: "DELETE" }),
    onSuccess: () => {
      setNotice("Yayınevi silindi.");
      qc.invalidateQueries({ queryKey: ["katalog-publishers"] });
    },
  });

  const saveCategory = useMutation({
    mutationFn: () =>
      catEdit.id
        ? api<Category>(`/katalog/categories/${catEdit.id}/`, {
            method: "PATCH",
            body: { name: catEdit.name.trim(), parent: catEdit.parent ? Number(catEdit.parent) : null },
          })
        : api<Category>("/katalog/categories/", {
            method: "POST",
            body: { name: catEdit.name.trim(), parent: catEdit.parent ? Number(catEdit.parent) : null },
          }),
    onSuccess: (c) => {
      setNotice(catEdit.id ? `Kategori "${c.name}" güncellendi.` : `Kategori "${c.name}" eklendi.`);
      setCatEdit({ id: null, name: "", parent: "" });
      qc.invalidateQueries({ queryKey: ["katalog-categories"] });
    },
  });

  const deleteCategory = useMutation({
    mutationFn: (id: number) => api<void>(`/katalog/categories/${id}/`, { method: "DELETE" }),
    onSuccess: () => {
      setNotice("Kategori silindi.");
      qc.invalidateQueries({ queryKey: ["katalog-categories"] });
    },
  });

  function submitSearch(e: FormEvent) {
    e.preventDefault();
    const q = searchInput.trim();
    if (q) setSearchParams({ q });
    else setSearchParams({});
    setFilters((prev) => ({ ...prev, search: q, page: 1 }));
  }

  function startEditBook(book: Book) {
    setBookForm({
      id: book.id,
      title: book.title,
      turkish_title: book.turkish_title,
      isbn: book.isbn,
      year: book.year ? String(book.year) : "",
      description: book.description,
      publisher: book.publisher ? String(book.publisher) : "",
      authors: book.authors,
      categories: book.categories,
      coverFile: null,
      existingCover: book.cover_image,
    });
    setShowBookForm(true);
    setNotice("");
  }

  function toggleId(list: number[], id: number): number[] {
    return list.includes(id) ? list.filter((x) => x !== id) : [...list, id];
  }

  const activeError =
    books.error ||
    saveBook.error ||
    toggleBookActive.error ||
    removeCover.error ||
    saveAuthor.error ||
    deleteAuthor.error ||
    savePublisher.error ||
    deletePublisher.error ||
    saveCategory.error ||
    deleteCategory.error;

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
              <Button key={key} variant={tab === key ? "default" : "outline"} size="sm" onClick={() => setTab(key)}>
                {label}
              </Button>
            ))}
          </div>
        )}
      </div>

      {notice && <SuccessAlert>{notice}</SuccessAlert>}
      <ErrorAlert error={activeError} />

      {tab === "books" && (
        <>
          {isStaff && (
            <div className="flex justify-end">
              <Button
                size="sm"
                variant={showBookForm ? "outline" : "default"}
                onClick={() => {
                  if (showBookForm) {
                    setShowBookForm(false);
                    setBookForm(EMPTY_BOOK_FORM);
                  } else {
                    setBookForm(EMPTY_BOOK_FORM);
                    setShowBookForm(true);
                  }
                }}
              >
                {showBookForm ? "Formu kapat" : "Yeni kitap ekle"}
              </Button>
            </div>
          )}

          {isStaff && showBookForm && (
            <Card>
              <CardHeader>
                <CardTitle>{bookForm.id ? "Kitap düzenle" : "Yeni kitap ekle"}</CardTitle>
              </CardHeader>
              <CardContent>
                <form
                  className="grid gap-4"
                  onSubmit={(e) => {
                    e.preventDefault();
                    setNotice("");
                    saveBook.mutate();
                  }}
                >
                  <div className="grid gap-3 md:grid-cols-2">
                    <Label>
                      Başlık
                      <Input required value={bookForm.title} onChange={(e) => setBookForm({ ...bookForm, title: e.target.value })} />
                    </Label>
                    <Label>
                      Türkçe başlık
                      <Input value={bookForm.turkish_title} onChange={(e) => setBookForm({ ...bookForm, turkish_title: e.target.value })} />
                    </Label>
                    <Label>
                      ISBN (10 veya 13 hane)
                      <Input value={bookForm.isbn} onChange={(e) => setBookForm({ ...bookForm, isbn: e.target.value })} />
                    </Label>
                    <Label>
                      Yayın yılı
                      <Input type="number" value={bookForm.year} onChange={(e) => setBookForm({ ...bookForm, year: e.target.value })} />
                    </Label>
                    <Label>
                      Yayınevi
                      <Select value={bookForm.publisher} onChange={(e) => setBookForm({ ...bookForm, publisher: e.target.value })}>
                        <option value="">Seçiniz (isteğe bağlı)</option>
                        {publisherPicker.data?.results.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.name}
                          </option>
                        ))}
                      </Select>
                    </Label>
                    <Label>
                      Kapak görseli (JPG, PNG, WebP · en fazla 2 MB)
                      <Input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        onChange={(e) => setBookForm({ ...bookForm, coverFile: e.target.files?.[0] ?? null })}
                      />
                    </Label>
                  </div>

                  {bookForm.existingCover && (
                    <div className="flex items-center gap-3 text-sm">
                      <img src={bookForm.existingCover} alt="Mevcut kapak" className="h-14 w-10 rounded border object-cover" />
                      <Button type="button" variant="outline" size="sm" onClick={() => bookForm.id && removeCover.mutate(bookForm.id)}>
                        Kapağı kaldır
                      </Button>
                    </div>
                  )}

                  <Label>
                    Açıklama
                    <textarea
                      rows={2}
                      className="w-full rounded-md border bg-card p-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      value={bookForm.description}
                      onChange={(e) => setBookForm({ ...bookForm, description: e.target.value })}
                    />
                  </Label>

                  <div className="grid gap-4 md:grid-cols-2">
                    <div className="grid gap-2">
                      <span className="text-sm font-medium">Yazarlar ({bookForm.authors.length} seçili)</span>
                      <Input
                        placeholder="Yazar filtrele..."
                        value={authorPickFilter}
                        onChange={(e) => setAuthorPickFilter(e.target.value)}
                      />
                      <div className="grid max-h-36 gap-1 overflow-y-auto rounded-md border p-2 text-sm">
                        {authorPicker.data?.results.map((a) => (
                          <label key={a.id} className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              checked={bookForm.authors.includes(a.id)}
                              onChange={() => setBookForm({ ...bookForm, authors: toggleId(bookForm.authors, a.id) })}
                            />
                            <span>{a.name}</span>
                          </label>
                        ))}
                      </div>
                    </div>

                    <div className="grid gap-2">
                      <span className="text-sm font-medium">Kategoriler ({bookForm.categories.length} seçili)</span>
                      <div className="grid max-h-44 grid-cols-2 gap-1 overflow-y-auto rounded-md border p-2 text-sm">
                        {categories.data?.map((c) => (
                          <label key={c.id} className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              checked={bookForm.categories.includes(c.id)}
                              onChange={() => setBookForm({ ...bookForm, categories: toggleId(bookForm.categories, c.id) })}
                            />
                            <span>{c.name}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="flex gap-2">
                    <Button type="submit" disabled={saveBook.isPending}>
                      {saveBook.isPending ? "Kaydediliyor..." : bookForm.id ? "Güncelle" : "Kaydet"}
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => {
                        setShowBookForm(false);
                        setBookForm(EMPTY_BOOK_FORM);
                      }}
                    >
                      İptal
                    </Button>
                  </div>
                </form>
              </CardContent>
            </Card>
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
                    setFilters({ search: "", category: "", year_min: "", year_max: "", available: "", include_inactive: "", page: 1 });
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
        <Card>
          <CardHeader>
            <CardTitle>Yazar yönetimi (KT-2)</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4">
            <form
              className="flex flex-wrap items-end gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                setNotice("");
                saveAuthor.mutate();
              }}
            >
              <Label className="min-w-60 flex-1">
                {authorEdit.id ? "Yazar adını düzenle" : "Yeni yazar adı"}
                <Input required value={authorEdit.name} onChange={(e) => setAuthorEdit({ ...authorEdit, name: e.target.value })} />
              </Label>
              <Button type="submit" disabled={saveAuthor.isPending}>
                {authorEdit.id ? "Güncelle" : "Ekle"}
              </Button>
              {authorEdit.id && (
                <Button type="button" variant="outline" onClick={() => setAuthorEdit({ id: null, name: "" })}>
                  İptal
                </Button>
              )}
            </form>

            <Input
              placeholder="Yazar ara..."
              value={authorSearch}
              onChange={(e) => {
                setAuthorSearch(e.target.value);
                setAuthorPage(1);
              }}
            />

            <Table>
              <thead>
                <tr>
                  <Th>Yazar</Th>
                  <Th>Kitap sayısı</Th>
                  <Th />
                </tr>
              </thead>
              <tbody>
                {authorsList.data?.results.map((a) => (
                  <tr key={a.id}>
                    <Td>{a.name}</Td>
                    <Td>{a.book_count ?? 0}</Td>
                    <Td className="text-right">
                      <div className="flex justify-end gap-2">
                        <Button size="sm" variant="outline" onClick={() => setAuthorEdit({ id: a.id, name: a.name })}>
                          Düzenle
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => deleteAuthor.mutate(a.id)}>
                          Sil
                        </Button>
                      </div>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            {authorsList.data && <Pager page={authorPage} count={authorsList.data.count} onChange={setAuthorPage} />}
          </CardContent>
        </Card>
      )}

      {tab === "publishers" && isStaff && (
        <Card>
          <CardHeader>
            <CardTitle>Yayınevi yönetimi (KT-2)</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4">
            <form
              className="flex flex-wrap items-end gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                setNotice("");
                savePublisher.mutate();
              }}
            >
              <Label className="min-w-60 flex-1">
                {pubEdit.id ? "Yayınevi adını düzenle" : "Yeni yayınevi adı"}
                <Input required value={pubEdit.name} onChange={(e) => setPubEdit({ ...pubEdit, name: e.target.value })} />
              </Label>
              <Button type="submit" disabled={savePublisher.isPending}>
                {pubEdit.id ? "Güncelle" : "Ekle"}
              </Button>
              {pubEdit.id && (
                <Button type="button" variant="outline" onClick={() => setPubEdit({ id: null, name: "" })}>
                  İptal
                </Button>
              )}
            </form>

            <Input
              placeholder="Yayınevi ara..."
              value={pubSearch}
              onChange={(e) => {
                setPubSearch(e.target.value);
                setPubPage(1);
              }}
            />

            <Table>
              <thead>
                <tr>
                  <Th>Yayınevi</Th>
                  <Th>Kitap sayısı</Th>
                  <Th />
                </tr>
              </thead>
              <tbody>
                {publishersList.data?.results.map((p) => (
                  <tr key={p.id}>
                    <Td>{p.name}</Td>
                    <Td>{p.book_count ?? 0}</Td>
                    <Td className="text-right">
                      <div className="flex justify-end gap-2">
                        <Button size="sm" variant="outline" onClick={() => setPubEdit({ id: p.id, name: p.name })}>
                          Düzenle
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => deletePublisher.mutate(p.id)}>
                          Sil
                        </Button>
                      </div>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            {publishersList.data && <Pager page={pubPage} count={publishersList.data.count} onChange={setPubPage} />}
          </CardContent>
        </Card>
      )}

      {tab === "categories" && isStaff && (
        <Card>
          <CardHeader>
            <CardTitle>Kategori yönetimi (KT-4)</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4">
            <form
              className="flex flex-wrap items-end gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                setNotice("");
                saveCategory.mutate();
              }}
            >
              <Label className="min-w-52 flex-1">
                {catEdit.id ? "Kategori adını düzenle" : "Yeni kategori adı"}
                <Input required value={catEdit.name} onChange={(e) => setCatEdit({ ...catEdit, name: e.target.value })} />
              </Label>
              <Label>
                Üst kategori (isteğe bağlı)
                <Select value={catEdit.parent} onChange={(e) => setCatEdit({ ...catEdit, parent: e.target.value })}>
                  <option value="">Yok (ana kategori)</option>
                  {categories.data
                    ?.filter((c) => c.id !== catEdit.id)
                    .map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                </Select>
              </Label>
              <Button type="submit" disabled={saveCategory.isPending}>
                {catEdit.id ? "Güncelle" : "Ekle"}
              </Button>
              {catEdit.id && (
                <Button type="button" variant="outline" onClick={() => setCatEdit({ id: null, name: "", parent: "" })}>
                  İptal
                </Button>
              )}
            </form>

            <Table>
              <thead>
                <tr>
                  <Th>Kategori</Th>
                  <Th>Üst kategori</Th>
                  <Th>Kitap sayısı</Th>
                  <Th />
                </tr>
              </thead>
              <tbody>
                {categories.data?.map((c) => (
                  <tr key={c.id}>
                    <Td className="font-medium">{c.name}</Td>
                    <Td>{c.parent_name ?? "—"}</Td>
                    <Td>{c.book_count ?? 0}</Td>
                    <Td className="text-right">
                      <div className="flex justify-end gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setCatEdit({ id: c.id, name: c.name, parent: c.parent ? String(c.parent) : "" })}
                        >
                          Düzenle
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => deleteCategory.mutate(c.id)}>
                          Sil
                        </Button>
                      </div>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </CardContent>
        </Card>
      )}
    </>
  );
}
