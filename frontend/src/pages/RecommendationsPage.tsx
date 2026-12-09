import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { isStaff, useMe } from "@/auth/auth";
import { ErrorAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { api } from "@/lib/api";
import type { RecommendationResponse, RecommendationStrategy } from "@/lib/types";

/** Hangi stratejinin kullanildigi uyeye acikca soylenir (oneri raporu 7.2, Factory + Strategy). */
export const STRATEGY_TEXT: Record<RecommendationStrategy, { label: string; detail: string }> = {
  ALS: { label: "Size özel", detail: "Ödünç geçmişinize ve benzer okurların seçimlerine göre hazırlandı." },
  TUR: { label: "Tercih ettiğiniz türler", detail: "Seçtiğiniz türlerde son bir yılın en çok okunan kitapları." },
  POPULERLIK: { label: "Popüler", detail: "Henüz ödünç geçmişiniz olmadığı için son bir yılın en çok okunan kitapları." },
};

/** ML-1 "Sana önerilenler" (/oneriler; asistanin oneri niyeti buraya yonlendirir).
 * Uye kendi listesini gorur; personel uye no girerek bir uyenin listesine bakar. */
export function RecommendationsPage() {
  const { data: me } = useMe();
  const staff = isStaff(me);
  const [member, setMember] = useState("");

  const recs = useQuery({
    queryKey: ["oneri", staff ? member : "me"],
    queryFn: () => api<RecommendationResponse>("/oneri/", { params: { member: staff ? member : undefined } }),
    enabled: !!me && (!staff || member !== ""),
    retry: false,
  });
  const strategy = recs.data ? STRATEGY_TEXT[recs.data.strategy] : null;

  return (
    <>
      <div className="grid gap-1">
        <h1 className="text-xl font-semibold">{staff ? "Üye önerileri" : "Sana önerilenler"}</h1>
        <p className="text-sm text-muted-foreground">
          Öneriler her gece güncellenir. Ödünç aldığınız kitap listeden hemen çıkar; hizmet dışı kitaplar gösterilmez.
        </p>
      </div>
      {staff && (
        <Label className="w-40">
          Üye no
          <Input id="rec-member" inputMode="numeric" value={member} onChange={(e) => setMember(e.target.value.replace(/\D/g, ""))} />
        </Label>
      )}
      <ErrorAlert error={recs.error} />
      {strategy && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <Badge tone="info">{strategy.label}</Badge>
          <span className="text-muted-foreground">{strategy.detail}</span>
        </div>
      )}
      {recs.isPending && recs.fetchStatus === "fetching" && <p className="text-sm text-muted-foreground">Yükleniyor…</p>}
      {recs.data && recs.data.results.length === 0 && (
        <p className="text-sm text-muted-foreground">Şu an gösterilecek öneri yok.</p>
      )}
      <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {(recs.data?.results ?? []).map((book, i) => (
          <li key={book.id}>
            <Card className="h-full">
              <CardContent className="grid gap-1">
                <span className="text-xs text-muted-foreground">{i + 1}.</span>
                <Link to={`/kitap/${book.id}`} className="font-medium hover:underline">
                  {book.turkish_title || book.title}
                </Link>
                {book.turkish_title && book.turkish_title !== book.title && (
                  <span className="text-xs text-muted-foreground">{book.title}</span>
                )}
                <span className="text-sm text-muted-foreground">
                  {book.author_names.join(", ")}
                  {book.year ? ` · ${book.year}` : ""}
                </span>
              </CardContent>
            </Card>
          </li>
        ))}
      </ol>
    </>
  );
}
