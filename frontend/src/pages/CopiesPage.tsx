import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ErrorAlert, Pager, SuccessAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";
import type { BookSummary, CopyItem, CopyStatus } from "@/lib/types";
import { formatDate } from "@/lib/utils";

const STATUS_TONE: Record<CopyStatus, "success" | "info" | "warning" | "danger" | "neutral"> = {
  MUSAIT: "success",
  ODUNCTE: "info",
  AYRILDI: "warning",
  KAYIP: "danger",
  HASARLI: "danger",
  HIZMET_DISI: "neutral",
};

type CopyAction = "kayip" | "bulundu" | "hasar" | "onarildi" | "hizmet-disi";

/** N-1 barkodlu nusha ekleme, N-2 durum takibi, N-3 kayip/hasar/bulundu, N-4 hizmet disi birakma. */
export function CopiesPage() {
  const qc = useQueryClient();
  const [bookSearch, setBookSearch] = useState("");
  const [createForm, setCreateForm] = useState({ book: "", barcode: "", acquired_date: "" });
  const [searchInput, setSearchInput] = useState("");
  const [query, setQuery] = useState({ search: "", status: "", book: "", page: 1 });
  const [notice, setNotice] = useState("");

  const books = useQuery({
    queryKey: ["books-picker", bookSearch],
    queryFn: () => api<Page<BookSummary>>("/katalog/books/", { params: { search: bookSearch.trim() } }),
    placeholderData: keepPreviousData,
  });

  const list = useQuery({
    queryKey: ["copies", query],
    queryFn: () => api<Page<CopyItem>>("/katalog/copies/", { params: query }),
    placeholderData: keepPreviousData,
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["copies"] });

  const create = useMutation({
    mutationFn: () =>
      api<CopyItem>("/katalog/copies/", {
        method: "POST",
        body: {
          book: Number(createForm.book),
          ...(createForm.barcode.trim() ? { barcode: createForm.barcode.trim() } : {}),
          ...(createForm.acquired_date ? { acquired_date: createForm.acquired_date } : {}),
        },
      }),
    onSuccess: (copy) => {
      setNotice(`${copy.book_title} için ${copy.barcode} barkodlu nüsha eklendi.`);
      setCreateForm({ ...createForm, barcode: "" });
      refresh();
    },
  });

  const transition = useMutation({
    mutationFn: ({ id, action }: { id: number; action: CopyAction }) =>
      api<CopyItem>(`/katalog/copies/${id}/${action}/`, { method: "POST" }),
    onSuccess: (copy, { action }) => {
      const fines = copy.created_fines?.length
        ? ` (${copy.created_fines.map((f) => `${f.type}: ${f.amount} TL`).join(", ")})`
        : "";
      const assigned = copy.assigned_reservation_id ? " Sıradaki rezervasyona ayrıldı." : "";
      const labels: Record<CopyAction, string> = {
        kayip: "kayıp olarak işaretlendi",
        bulundu: "bulundu olarak işaretlendi",
        hasar: "hasarlı olarak işaretlendi",
        onarildi: "onarıldı ve dolaşıma alındı",
        "hizmet-disi": "hizmet dışı bırakıldı",
      };
      setNotice(`${copy.barcode} ${labels[action]}.${fines}${assigned}`);
      refresh();
    },
  });

  function submitCreate(e: FormEvent) {
    e.preventDefault();
    setNotice("");
    create.mutate();
  }

  function submitFilter(e: FormEvent) {
    e.preventDefault();
    setQuery({ ...query, search: searchInput.trim(), page: 1 });
  }

  return (
    <>
      <h1 className="text-xl font-semibold">Nüshalar</h1>

      <Card>
        <CardHeader>
          <CardTitle>Yeni nüsha ekle</CardTitle>
          <p className="text-sm text-muted-foreground">
            Barkod boş bırakılırsa sıradaki barkod (ör. KB003401) otomatik üretilir.
          </p>
        </CardHeader>
        <CardContent className="grid gap-4">
          <form className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={submitCreate}>
            <Label>
              Kitap ara
              <Input
                id="copy-book-search"
                placeholder="Başlık, yazar veya ISBN"
                value={bookSearch}
                onChange={(e) => setBookSearch(e.target.value)}
              />
            </Label>
            <Label>
              Kitap
              <Select
                id="copy-book"
                required
                value={createForm.book}
                onChange={(e) => setCreateForm({ ...createForm, book: e.target.value })}
              >
                <option value="">Kitap seçin…</option>
                {books.data?.results.map((b) => (
                  <option key={b.id} value={b.id}>
                    #{b.id} · {b.turkish_title || b.title}
                  </option>
                ))}
              </Select>
            </Label>
            <Label>
              Barkod (isteğe bağlı)
              <Input
                id="copy-barcode"
                placeholder="Otomatik"
                value={createForm.barcode}
                onChange={(e) => setCreateForm({ ...createForm, barcode: e.target.value })}
              />
            </Label>
            <Label>
              Edinme tarihi
              <Input
                id="copy-acquired"
                type="date"
                value={createForm.acquired_date}
                onChange={(e) => setCreateForm({ ...createForm, acquired_date: e.target.value })}
              />
            </Label>
            <div className="sm:col-span-2 lg:col-span-4">
              <Button type="submit" disabled={create.isPending}>
                Nüsha ekle
              </Button>
            </div>
          </form>
          <ErrorAlert error={create.error ?? transition.error} />
          {notice && <SuccessAlert>{notice}</SuccessAlert>}
        </CardContent>
      </Card>

      <Card>
        <CardContent className="grid gap-4">
          <form className="flex flex-wrap items-end gap-3" onSubmit={submitFilter}>
            <Label className="min-w-52 flex-1">
              Barkod ara
              <Input
                id="copy-filter-search"
                placeholder="KB000001"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </Label>
            <Label>
              Kitap no
              <Input
                id="copy-filter-book"
                inputMode="numeric"
                className="w-28"
                value={query.book}
                onChange={(e) => setQuery({ ...query, book: e.target.value.replace(/\D/g, ""), page: 1 })}
              />
            </Label>
            <Label>
              Durum
              <Select
                id="copy-filter-status"
                value={query.status}
                onChange={(e) => setQuery({ ...query, status: e.target.value, page: 1 })}
              >
                <option value="">Tümü</option>
                <option value="MUSAIT">Müsait</option>
                <option value="ODUNCTE">Ödünçte</option>
                <option value="AYRILDI">Ayrıldı</option>
                <option value="KAYIP">Kayıp</option>
                <option value="HASARLI">Hasarlı</option>
                <option value="HIZMET_DISI">Hizmet dışı</option>
              </Select>
            </Label>
            <Button type="submit" variant="outline">
              Filtrele
            </Button>
          </form>

          <ErrorAlert error={list.error} />

          {!list.data?.results.length ? (
            <p className="py-6 text-center text-sm text-muted-foreground">Kayıt yok.</p>
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Barkod</Th>
                  <Th>Kitap</Th>
                  <Th>Edinme</Th>
                  <Th>Durum</Th>
                  <Th className="text-right">İşlem</Th>
                </tr>
              </thead>
              <tbody>
                {list.data.results.map((c) => (
                  <tr key={c.id}>
                    <Td className="font-mono text-xs font-medium">{c.barcode}</Td>
                    <Td className="max-w-72 truncate" title={c.book_title}>
                      {c.book_title} <span className="text-muted-foreground">#{c.book}</span>
                    </Td>
                    <Td className="tabular-nums">{formatDate(c.acquired_date)}</Td>
                    <Td>
                      <Badge tone={STATUS_TONE[c.status]}>{c.status_display}</Badge>
                    </Td>
                    <Td>
                      <div className="flex flex-wrap justify-end gap-1">
                        {(c.status === "ODUNCTE" || c.status === "MUSAIT" || c.status === "AYRILDI") && (
                          <>
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={transition.isPending}
                              onClick={() => transition.mutate({ id: c.id, action: "kayip" })}
                            >
                              Kayıp
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={transition.isPending}
                              onClick={() => transition.mutate({ id: c.id, action: "hasar" })}
                            >
                              Hasarlı
                            </Button>
                          </>
                        )}
                        {c.status === "KAYIP" && (
                          <Button
                            size="sm"
                            disabled={transition.isPending}
                            onClick={() => transition.mutate({ id: c.id, action: "bulundu" })}
                          >
                            Bulundu
                          </Button>
                        )}
                        {c.status === "HASARLI" && (
                          <Button
                            size="sm"
                            disabled={transition.isPending}
                            onClick={() => transition.mutate({ id: c.id, action: "onarildi" })}
                          >
                            Onarıldı
                          </Button>
                        )}
                        {c.status !== "ODUNCTE" && c.status !== "HIZMET_DISI" && (
                          <Button
                            variant="ghost"
                            size="sm"
                            disabled={transition.isPending}
                            onClick={() => transition.mutate({ id: c.id, action: "hizmet-disi" })}
                          >
                            Hizmet dışı
                          </Button>
                        )}
                      </div>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
          <Pager page={query.page} count={list.data?.count ?? 0} onChange={(page) => setQuery({ ...query, page })} />
        </CardContent>
      </Card>
    </>
  );
}
