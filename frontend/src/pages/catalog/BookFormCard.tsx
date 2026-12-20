import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ErrorAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { api, type Page } from "@/lib/api";
import type { Author, Book, Category, Publisher } from "@/lib/types";

type SelectedAuthor = { id: number; name: string };

type Props = {
  editingBook: Book | null;
  categories: Category[] | undefined;
  onClose: () => void;
  onNotice: (message: string) => void;
};

function initialAuthors(book: Book | null): SelectedAuthor[] {
  if (!book) return [];
  return book.authors.map((id, idx) => ({ id, name: book.author_names[idx] ?? `Yazar #${id}` }));
}

function toggleId(list: number[], id: number): number[] {
  return list.includes(id) ? list.filter((x) => x !== id) : [...list, id];
}

/** KT-1 / KT-6 Kitap ekleme ve duzenleme formu (secili yazar chip'leri ve kapak yukleme ile). */
export function BookFormCard({ editingBook, categories, onClose, onNotice }: Props) {
  const qc = useQueryClient();
  const [title, setTitle] = useState(editingBook?.title ?? "");
  const [turkishTitle, setTurkishTitle] = useState(editingBook?.turkish_title ?? "");
  const [isbn, setIsbn] = useState(editingBook?.isbn ?? "");
  const [year, setYear] = useState(editingBook?.year ? String(editingBook.year) : "");
  const [description, setDescription] = useState(editingBook?.description ?? "");
  const [publisher, setPublisher] = useState(editingBook?.publisher ? String(editingBook.publisher) : "");
  const [selectedAuthors, setSelectedAuthors] = useState<SelectedAuthor[]>(() => initialAuthors(editingBook));
  const [selectedCategories, setSelectedCategories] = useState<number[]>(editingBook?.categories ?? []);
  const [coverFile, setCoverFile] = useState<File | null>(null);
  const [existingCover, setExistingCover] = useState<string | null>(editingBook?.cover_image ?? null);
  const [authorPickFilter, setAuthorPickFilter] = useState("");

  const authorPicker = useQuery({
    queryKey: ["katalog-authors-picker", authorPickFilter],
    queryFn: () => api<Page<Author>>("/katalog/authors/", { params: { search: authorPickFilter.trim() } }),
    placeholderData: keepPreviousData,
  });

  const publisherPicker = useQuery({
    queryKey: ["katalog-publishers-picker"],
    queryFn: () => api<Page<Publisher>>("/katalog/publishers/"),
  });

  const refreshBooks = () => qc.invalidateQueries({ queryKey: ["katalog-books"] });

  const saveBook = useMutation({
    mutationFn: async () => {
      const path = editingBook ? `/katalog/books/${editingBook.id}/` : "/katalog/books/";
      const method = editingBook ? "PATCH" : "POST";
      const authorIds = selectedAuthors.map((a) => a.id);
      if (coverFile) {
        const fd = new FormData();
        fd.append("title", title.trim());
        fd.append("turkish_title", turkishTitle.trim());
        fd.append("isbn", isbn.trim());
        fd.append("year", year.trim());
        fd.append("description", description.trim());
        fd.append("publisher", publisher);
        for (const aid of authorIds) fd.append("authors", String(aid));
        for (const cid of selectedCategories) fd.append("categories", String(cid));
        fd.append("cover_image", coverFile);
        return api<Book>(path, { method, body: fd });
      }
      return api<Book>(path, {
        method,
        body: {
          title: title.trim(),
          turkish_title: turkishTitle.trim(),
          isbn: isbn.trim(),
          year: year.trim() ? Number(year.trim()) : null,
          description: description.trim(),
          publisher: publisher ? Number(publisher) : null,
          authors: authorIds,
          categories: selectedCategories,
        },
      });
    },
    onSuccess: (saved) => {
      onNotice(editingBook ? `"${saved.title}" güncellendi.` : `"${saved.title}" kataloğa eklendi.`);
      refreshBooks();
      onClose();
    },
  });

  const removeCover = useMutation({
    mutationFn: (bookId: number) => api<void>(`/katalog/books/${bookId}/cover/`, { method: "DELETE" }),
    onSuccess: () => {
      setExistingCover(null);
      setCoverFile(null);
      onNotice("Kapak görseli kaldırıldı.");
      refreshBooks();
    },
  });

  function toggleAuthor(author: SelectedAuthor) {
    setSelectedAuthors((prev) =>
      prev.some((a) => a.id === author.id) ? prev.filter((a) => a.id !== author.id) : [...prev, author],
    );
  }

  const missingPublisher =
    editingBook?.publisher != null &&
    editingBook.publisher_name &&
    !publisherPicker.data?.results.some((p) => p.id === editingBook.publisher);

  return (
    <Card>
      <CardHeader>
        <CardTitle>{editingBook ? "Kitap düzenle" : "Yeni kitap ekle"}</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            onNotice("");
            removeCover.reset();
            saveBook.mutate();
          }}
        >
          <ErrorAlert error={saveBook.error || removeCover.error} />

          <div className="grid gap-3 md:grid-cols-2">
            <Label>
              Başlık
              <Input required value={title} onChange={(e) => setTitle(e.target.value)} />
            </Label>
            <Label>
              Türkçe başlık
              <Input value={turkishTitle} onChange={(e) => setTurkishTitle(e.target.value)} />
            </Label>
            <Label>
              ISBN (10 veya 13 hane)
              <Input value={isbn} onChange={(e) => setIsbn(e.target.value)} />
            </Label>
            <Label>
              Yayın yılı
              <Input type="number" value={year} onChange={(e) => setYear(e.target.value)} />
            </Label>
            <Label>
              Yayınevi
              <Select value={publisher} onChange={(e) => setPublisher(e.target.value)}>
                <option value="">Seçiniz (isteğe bağlı)</option>
                {missingPublisher && (
                  <option value={editingBook.publisher!}>{editingBook.publisher_name}</option>
                )}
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
                onChange={(e) => setCoverFile(e.target.files?.[0] ?? null)}
              />
            </Label>
          </div>

          {existingCover && (
            <div className="flex items-center gap-3 text-sm">
              <img src={existingCover} alt="Mevcut kapak" className="h-14 w-10 rounded border object-cover" />
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={removeCover.isPending}
                onClick={() => editingBook && removeCover.mutate(editingBook.id)}
              >
                Kapağı kaldır
              </Button>
            </div>
          )}

          <Label>
            Açıklama
            <textarea
              rows={2}
              className="w-full rounded-md border bg-card p-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </Label>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="grid gap-2">
              <span className="text-sm font-medium">Yazarlar ({selectedAuthors.length} seçili)</span>
              {selectedAuthors.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {selectedAuthors.map((a) => (
                    <button
                      key={a.id}
                      type="button"
                      onClick={() => toggleAuthor(a)}
                      title="Seçimden çıkar"
                      className="inline-flex items-center gap-1"
                    >
                      <Badge tone="info">{a.name} ×</Badge>
                    </button>
                  ))}
                </div>
              )}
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
                      checked={selectedAuthors.some((s) => s.id === a.id)}
                      onChange={() => toggleAuthor({ id: a.id, name: a.name })}
                    />
                    <span>{a.name}</span>
                  </label>
                ))}
              </div>
            </div>

            <div className="grid gap-2">
              <span className="text-sm font-medium">Kategoriler ({selectedCategories.length} seçili)</span>
              <div className="grid max-h-44 grid-cols-2 gap-1 overflow-y-auto rounded-md border p-2 text-sm">
                {categories?.map((c) => (
                  <label key={c.id} className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={selectedCategories.includes(c.id)}
                      onChange={() => setSelectedCategories((prev) => toggleId(prev, c.id))}
                    />
                    <span>{c.name}</span>
                  </label>
                ))}
              </div>
            </div>
          </div>

          <div className="flex gap-2">
            <Button type="submit" disabled={saveBook.isPending}>
              {saveBook.isPending ? "Kaydediliyor..." : editingBook ? "Güncelle" : "Kaydet"}
            </Button>
            <Button type="button" variant="outline" onClick={onClose}>
              İptal
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
