import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { hasRole, useMe } from "@/auth/auth";
import { ErrorAlert, SuccessAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";
import type { Book, CopyItem, CopyStatus, RecommendedBook, Reservation } from "@/lib/types";
import { formatDate } from "@/lib/utils";

const STATUS_TONE: Record<CopyStatus, "success" | "info" | "warning" | "danger" | "neutral"> = {
  MUSAIT: "success",
  ODUNCTE: "info",
  AYRILDI: "warning",
  KAYIP: "danger",
  HASARLI: "danger",
  HIZMET_DISI: "neutral",
};

/** Kitap detay sayfasi: bibliyografik bilgi, nushalar, hizli rezervasyon ve benzer kitaplar (ML-2). */
export function BookDetailPage() {
  const { id } = useParams();
  const bookId = Number(id);
  const qc = useQueryClient();
  const { data: me } = useMe();
  const isMember = hasRole(me, "Üye");
  const [notice, setNotice] = useState("");

  const book = useQuery({
    queryKey: ["katalog-book", bookId],
    queryFn: () => api<Book>(`/katalog/books/${bookId}/`),
    enabled: Number.isFinite(bookId),
  });

  const copies = useQuery({
    queryKey: ["katalog-book-copies", bookId],
    queryFn: () => api<Page<CopyItem>>("/katalog/copies/", { params: { book: bookId } }),
    enabled: Boolean(book.data),
  });

  const similar = useQuery({
    queryKey: ["oneri-benzer", bookId],
    queryFn: () => api<{ book: number; results: RecommendedBook[] }>(`/oneri/benzer/${bookId}/`),
    enabled: Boolean(book.data),
  });

  const reserve = useMutation({
    mutationFn: () => api<Reservation>("/rezervasyon/", { method: "POST", body: { book: bookId } }),
    onSuccess: (res) => {
      setNotice(`Rezervasyon oluşturuldu (sıra: ${res.queue_position ?? 1}).`);
      qc.invalidateQueries({ queryKey: ["katalog-book", bookId] });
      qc.invalidateQueries({ queryKey: ["katalog-book-copies", bookId] });
    },
  });

  return (
    <>
      <div className="flex items-center justify-between gap-3">
        <Link to="/katalog" className="text-sm text-primary hover:underline">
          ← Kataloğa dön
        </Link>
      </div>

      <ErrorAlert error={book.error || copies.error || reserve.error} />
      {notice && <SuccessAlert>{notice}</SuccessAlert>}

      {book.data && (
        <Card>
          <CardContent className="grid gap-6 md:grid-cols-[160px_1fr]">
            <div>
              {book.data.cover_image ? (
                <img
                  src={book.data.cover_image}
                  alt={book.data.title}
                  className="h-56 w-40 rounded-md border object-cover"
                />
              ) : (
                <div className="flex h-56 w-40 items-center justify-center rounded-md border bg-muted text-3xl font-semibold text-muted-foreground">
                  {book.data.title.slice(0, 1).toUpperCase()}
                </div>
              )}
            </div>
            <div className="grid gap-3">
              <div>
                <h1 className="text-2xl font-semibold">{book.data.turkish_title || book.data.title}</h1>
                {book.data.turkish_title && <p className="text-sm text-muted-foreground">{book.data.title}</p>}
              </div>
              <div className="flex flex-wrap gap-2">
                <Badge tone={book.data.available_copies > 0 ? "success" : "neutral"}>
                  {book.data.available_copies > 0 ? `${book.data.available_copies} müsait nüsha` : "Müsait nüsha yok"}
                </Badge>
                {!book.data.is_active && <Badge tone="danger">Hizmet dışı</Badge>}
                {book.data.category_names.map((c) => (
                  <Badge key={c}>{c}</Badge>
                ))}
              </div>
              <div className="grid gap-1 text-sm">
                <p>
                  <span className="text-muted-foreground">Yazarlar:</span> {book.data.author_names.join(", ") || "—"}
                </p>
                <p>
                  <span className="text-muted-foreground">Yayınevi:</span> {book.data.publisher_name ?? "—"}
                </p>
                <p>
                  <span className="text-muted-foreground">Yayın yılı:</span> {book.data.year ?? "—"}
                </p>
                <p>
                  <span className="text-muted-foreground">ISBN:</span> {book.data.isbn || "—"}
                </p>
              </div>
              {book.data.description && <p className="text-sm leading-relaxed text-muted-foreground">{book.data.description}</p>}
              {isMember && book.data.is_active && book.data.available_copies === 0 && (
                <div>
                  <Button size="sm" disabled={reserve.isPending} onClick={() => reserve.mutate()}>
                    {reserve.isPending ? "Rezerve ediliyor..." : "Rezervasyon yap"}
                  </Button>
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      {book.data && (
        <>
          <Card>
            <CardHeader>
              <CardTitle>Nüshalar</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <thead>
                  <tr>
                    <Th>Barkod</Th>
                    <Th>Durum</Th>
                    <Th>Edinme tarihi</Th>
                  </tr>
                </thead>
                <tbody>
                  {copies.data?.results.map((c) => (
                    <tr key={c.id}>
                      <Td className="font-mono">{c.barcode}</Td>
                      <Td>
                        <Badge tone={STATUS_TONE[c.status]}>{c.status_display}</Badge>
                      </Td>
                      <Td>{formatDate(c.acquired_date)}</Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
              {copies.data && copies.data.results.length === 0 && (
                <p className="text-sm text-muted-foreground">Bu kitap için kayıtlı nüsha bulunmuyor.</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Bu kitabı alanlar şunları da aldı</CardTitle>
            </CardHeader>
            <CardContent>
              {similar.data && similar.data.results.length > 0 ? (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {similar.data.results.map((item) => (
                    <Link key={item.id} to={`/kitap/${item.id}`}>
                      <div className="grid gap-1 rounded-md border p-3 transition-colors hover:border-primary/50">
                        <p className="font-medium">{item.turkish_title || item.title}</p>
                        {item.turkish_title && item.turkish_title !== item.title && (
                          <p className="text-xs text-muted-foreground">{item.title}</p>
                        )}
                        <p className="text-xs text-muted-foreground">
                          {item.author_names.join(", ") || "—"}
                          {item.year ? ` · ${item.year}` : ""}
                        </p>
                      </div>
                    </Link>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">Henüz benzer kitap önerisi hesaplanmamış.</p>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </>
  );
}
