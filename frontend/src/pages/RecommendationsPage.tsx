import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import { isStaff, useMe } from "@/auth/auth";
import { ErrorAlert, SuccessAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { api } from "@/lib/api";
import type {
  Category,
  RecommendationResponse,
  RecommendationStrategy,
  RecommendedBook,
  TurTercihi,
  YeniGelenlerResponse,
} from "@/lib/types";

/** Hangi stratejinin kullanildigi uyeye acikca soylenir (oneri raporu 7.2, Factory + Strategy). */
export const STRATEGY_TEXT: Record<RecommendationStrategy, { label: string; detail: string }> = {
  ALS: { label: "Size özel", detail: "Ödünç geçmişinize ve benzer okurların seçimlerine göre hazırlandı." },
  TUR: { label: "Tercih ettiğiniz türler", detail: "Seçtiğiniz türlerde son bir yılın en çok okunan kitapları." },
  POPULERLIK: { label: "Popüler", detail: "Henüz ödünç geçmişiniz olmadığı için son bir yılın en çok okunan kitapları." },
};

function BookCard({ book, rank }: { book: RecommendedBook; rank?: number }) {
  return (
    <li>
      <Card className="h-full">
        <CardContent className="grid gap-1">
          {rank !== undefined && <span className="text-xs text-muted-foreground">{rank}.</span>}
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
  );
}

/** ML-3: Uye en az 3 tur secer; yeterli tercihi yoksa kart acik gelir. */
function TurTercihiCard() {
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<number[] | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);

  const prefs = useQuery({
    queryKey: ["oneri", "tercih"],
    queryFn: () => api<TurTercihi>("/oneri/tercihler/"),
    retry: false,
  });
  const cats = useQuery({
    queryKey: ["katalog", "categories"],
    queryFn: () => api<Category[]>("/katalog/categories/"),
    retry: false,
  });

  const save = useMutation({
    mutationFn: (categories: number[]) => api<TurTercihi>("/oneri/tercihler/", { method: "PUT", body: { categories } }),
    onSuccess: (data) => {
      qc.setQueryData(["oneri", "tercih"], data);
      setEditing(false);
      setDraft(null);
      setSavedNotice(true);
      qc.invalidateQueries({ queryKey: ["oneri"] });
    },
  });

  const min = prefs.data?.min ?? 3;
  const savedIds = prefs.data?.categories.map((c) => c.id) ?? [];
  const hasEnough = (prefs.data?.categories.length ?? 0) >= min;
  const isOpen = editing || (prefs.data !== undefined && !hasEnough);
  const selected = draft ?? savedIds;

  function toggle(id: number) {
    setSavedNotice(false);
    save.reset();
    const cur = draft ?? savedIds;
    setDraft(cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]);
  }

  function openEditor() {
    setSavedNotice(false);
    save.reset();
    setDraft(savedIds);
    setEditing(true);
  }

  function cancelEditor() {
    save.reset();
    setDraft(null);
    setEditing(false);
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    if (selected.length >= min) save.mutate(selected);
  }

  if (prefs.isPending) return null;

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <CardTitle>Tür tercihleriniz</CardTitle>
          {prefs.data && !isOpen && (
            <Button type="button" variant="outline" size="sm" onClick={openEditor}>
              Düzenle
            </Button>
          )}
        </div>
        {prefs.data && !hasEnough && (
          <p className="text-sm text-muted-foreground">Size uygun kitapları önerebilmemiz için en az {min} tür seçin.</p>
        )}
      </CardHeader>
      <CardContent className="grid gap-3">
        <ErrorAlert error={prefs.error ?? cats.error ?? save.error} />
        {savedNotice && <SuccessAlert>Tür tercihleriniz kaydedildi.</SuccessAlert>}
        {prefs.data && !isOpen && (
          <div className="flex flex-wrap gap-2">
            {prefs.data.categories.map((c) => (
              <Badge key={c.id} tone="info">
                {c.name}
              </Badge>
            ))}
          </div>
        )}
        {prefs.data && isOpen && (
          <form className="grid gap-3" onSubmit={submit}>
            <fieldset className="grid gap-2">
              <legend className="mb-1 text-sm font-medium">Türler</legend>
              <div className="flex flex-wrap gap-2">
                {(cats.data ?? []).map((cat) => (
                  <label
                    key={cat.id}
                    className="inline-flex cursor-pointer items-center gap-2 rounded-md border px-3 py-1.5 text-sm hover:bg-muted/50"
                  >
                    <input
                      type="checkbox"
                      checked={selected.includes(cat.id)}
                      onChange={() => toggle(cat.id)}
                      className="accent-primary"
                    />
                    {cat.name}
                  </label>
                ))}
              </div>
            </fieldset>
            <p className="text-xs text-muted-foreground">
              {selected.length} tür seçildi (en az {min})
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <Button type="submit" disabled={selected.length < min || save.isPending}>
                Kaydet
              </Button>
              {hasEnough && (
                <Button type="button" variant="ghost" onClick={cancelEditor}>
                  Vazgeç
                </Button>
              )}
            </div>
          </form>
        )}
      </CardContent>
    </Card>
  );
}

/** ML-4: Tercih edilen turlerde (ya da tum katalogda) son eklenen kitaplar.
 * HomePage'e de eklenebilmesi icin export edilir. */
export function NewArrivals({ member }: { member?: string }) {
  const arrivals = useQuery({
    queryKey: ["oneri", "yeni-gelenler", member ?? "me"],
    queryFn: () => api<YeniGelenlerResponse>("/oneri/yeni-gelenler/", { params: { member } }),
    enabled: member !== "",
    retry: false,
  });

  if (member === "") return null;

  return (
    <section className="grid gap-3">
      <div className="grid gap-1">
        <h2 className="text-lg font-semibold">Yeni gelenler</h2>
        {arrivals.data && (
          <p className="text-sm text-muted-foreground">
            {arrivals.data.preferred
              ? `Tercih ettiğiniz türlerde son ${arrivals.data.days} günde eklenen kitaplar`
              : `Son ${arrivals.data.days} günde eklenen kitaplar`}
          </p>
        )}
      </div>
      <ErrorAlert error={arrivals.error} />
      {arrivals.isPending && arrivals.fetchStatus === "fetching" && <p className="text-sm text-muted-foreground">Yükleniyor…</p>}
      {arrivals.data && arrivals.data.results.length === 0 && (
        <p className="text-sm text-muted-foreground">Son {arrivals.data.days} günde bu türlerde yeni kitap eklenmedi.</p>
      )}
      {arrivals.data && arrivals.data.results.length > 0 && (
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {arrivals.data.results.map((book) => (
            <BookCard key={book.id} book={book} />
          ))}
        </ul>
      )}
    </section>
  );
}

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
      {me && !staff && <TurTercihiCard />}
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
          <BookCard key={book.id} book={book} rank={i + 1} />
        ))}
      </ol>
      {me && <NewArrivals member={staff ? member : undefined} />}
    </>
  );
}
