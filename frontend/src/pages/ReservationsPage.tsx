import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { hasRole, useMe } from "@/auth/auth";
import { ErrorAlert, Pager, SuccessAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";
import type { BookSummary, Reservation, ReservationStatus } from "@/lib/types";
import { formatDateTime } from "@/lib/utils";

const STATUS_TONE: Record<ReservationStatus, "info" | "success" | "neutral" | "danger" | "warning"> = {
  BEKLIYOR: "info",
  HAZIR: "success",
  TAMAMLANDI: "neutral",
  IPTAL: "neutral",
  SURESI_DOLDU: "warning",
};

/** R-1 rezervasyon yapma, R-2 sira takibi ve hazir durum, R-3 rezervasyon iptali. */
export function ReservationsPage() {
  const qc = useQueryClient();
  const { data: me } = useMe();
  const isStaff = hasRole(me, "Admin", "Kütüphaneci");

  const [bookSearch, setBookSearch] = useState("");
  const [form, setForm] = useState({ book: "", member: "" });
  const [query, setQuery] = useState({ status: "", book: "", member: "", page: 1 });
  const [notice, setNotice] = useState("");

  const books = useQuery({
    queryKey: ["reservation-books", bookSearch],
    queryFn: () => api<Page<BookSummary>>("/katalog/books/", { params: { search: bookSearch.trim() } }),
    placeholderData: keepPreviousData,
  });

  const list = useQuery({
    queryKey: ["reservations", query],
    queryFn: () =>
      api<Page<Reservation>>("/rezervasyon/", {
        params: isStaff ? query : { status: query.status, page: query.page },
      }),
    placeholderData: keepPreviousData,
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["reservations"] });

  const create = useMutation({
    mutationFn: () =>
      api<Reservation>("/rezervasyon/", {
        method: "POST",
        body: {
          book: Number(form.book),
          ...(isStaff && form.member ? { member: Number(form.member) } : {}),
        },
      }),
    onSuccess: (res) => {
      setNotice(
        `${res.book_title} için rezervasyon oluşturuldu.${res.queue_position ? ` Sıranız: ${res.queue_position}.` : ""}`,
      );
      setForm({ ...form, book: "" });
      refresh();
    },
  });

  const cancel = useMutation({
    mutationFn: (id: number) => api<Reservation>(`/rezervasyon/${id}/iptal/`, { method: "POST" }),
    onSuccess: (res) => {
      setNotice(`${res.book_title} rezervasyonu iptal edildi.`);
      refresh();
    },
  });

  function submitCreate(e: FormEvent) {
    e.preventDefault();
    setNotice("");
    create.mutate();
  }

  return (
    <>
      <h1 className="text-xl font-semibold">Rezervasyonlar</h1>

      <Card>
        <CardHeader>
          <CardTitle>Yeni rezervasyon</CardTitle>
          <p className="text-sm text-muted-foreground">
            Yalnızca müsait nüshası kalmayan kitaplar rezerve edilebilir. Sıra ilk gelen önce kuralıyla işler.
          </p>
        </CardHeader>
        <CardContent className="grid gap-4">
          <form className="grid gap-3 sm:grid-cols-3" onSubmit={submitCreate}>
            <Label>
              Kitap ara
              <Input
                id="res-book-search"
                placeholder="Başlık, yazar veya ISBN"
                value={bookSearch}
                onChange={(e) => setBookSearch(e.target.value)}
              />
            </Label>
            <Label>
              Kitap
              <Select
                id="res-book"
                required
                value={form.book}
                onChange={(e) => setForm({ ...form, book: e.target.value })}
              >
                <option value="">Kitap seçin…</option>
                {books.data?.results.map((b) => (
                  <option key={b.id} value={b.id}>
                    #{b.id} · {b.turkish_title || b.title} (Müsait: {b.available_copies})
                  </option>
                ))}
              </Select>
            </Label>
            {isStaff && (
              <Label>
                Üye no
                <Input
                  id="res-member"
                  inputMode="numeric"
                  required
                  value={form.member}
                  onChange={(e) => setForm({ ...form, member: e.target.value.replace(/\D/g, "") })}
                />
              </Label>
            )}
            <div className="sm:col-span-3">
              <Button type="submit" disabled={create.isPending}>
                Rezervasyon yap
              </Button>
            </div>
          </form>
          <ErrorAlert error={create.error ?? cancel.error} />
          {notice && <SuccessAlert>{notice}</SuccessAlert>}
        </CardContent>
      </Card>

      <Card>
        <CardContent className="grid gap-4">
          <div className="flex flex-wrap items-end gap-3">
            <Label>
              Durum
              <Select
                id="res-filter-status"
                value={query.status}
                onChange={(e) => setQuery({ ...query, status: e.target.value, page: 1 })}
              >
                <option value="">Tümü</option>
                <option value="BEKLIYOR">Bekliyor</option>
                <option value="HAZIR">Hazır</option>
                <option value="TAMAMLANDI">Tamamlandı</option>
                <option value="IPTAL">İptal</option>
                <option value="SURESI_DOLDU">Süresi doldu</option>
              </Select>
            </Label>
            {isStaff && (
              <>
                <Label>
                  Kitap no
                  <Input
                    id="res-filter-book"
                    inputMode="numeric"
                    className="w-28"
                    value={query.book}
                    onChange={(e) => setQuery({ ...query, book: e.target.value.replace(/\D/g, ""), page: 1 })}
                  />
                </Label>
                <Label>
                  Üye no
                  <Input
                    id="res-filter-member"
                    inputMode="numeric"
                    className="w-28"
                    value={query.member}
                    onChange={(e) => setQuery({ ...query, member: e.target.value.replace(/\D/g, ""), page: 1 })}
                  />
                </Label>
              </>
            )}
          </div>

          <ErrorAlert error={list.error} />

          {!list.data?.results.length ? (
            <p className="py-6 text-center text-sm text-muted-foreground">Rezervasyon kaydı yok.</p>
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Kitap</Th>
                  {isStaff && <Th>Üye</Th>}
                  <Th>Durum</Th>
                  <Th>Sıra</Th>
                  <Th>Ayrılan Nüsha</Th>
                  <Th>Alma Son Tarihi</Th>
                  <Th>Oluşturma</Th>
                  <Th className="text-right">İşlem</Th>
                </tr>
              </thead>
              <tbody>
                {list.data.results.map((r) => {
                  const active = r.status === "BEKLIYOR" || r.status === "HAZIR";
                  return (
                    <tr key={r.id}>
                      <Td className="max-w-64 truncate font-medium" title={r.book_title}>
                        {r.book_title}
                      </Td>
                      {isStaff && (
                        <Td>
                          {r.member_name} <span className="text-muted-foreground">#{r.member}</span>
                        </Td>
                      )}
                      <Td>
                        <Badge tone={STATUS_TONE[r.status]}>{r.status_display}</Badge>
                      </Td>
                      <Td className="tabular-nums">{r.queue_position ? `${r.queue_position}.` : "—"}</Td>
                      <Td className="font-mono text-xs">{r.copy_barcode ?? "—"}</Td>
                      <Td className="tabular-nums">{formatDateTime(r.pickup_deadline)}</Td>
                      <Td className="tabular-nums">{formatDateTime(r.created_at)}</Td>
                      <Td>
                        <div className="flex justify-end">
                          {active && (
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={cancel.isPending}
                              onClick={() => cancel.mutate(r.id)}
                            >
                              İptal et
                            </Button>
                          )}
                        </div>
                      </Td>
                    </tr>
                  );
                })}
              </tbody>
            </Table>
          )}
          <Pager page={query.page} count={list.data?.count ?? 0} onChange={(page) => setQuery({ ...query, page })} />
        </CardContent>
      </Card>
    </>
  );
}
