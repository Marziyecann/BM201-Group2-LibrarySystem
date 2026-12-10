import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import { ErrorAlert, Pager, SuccessAlert } from "@/components/feedback";
import { FineTable, MemberSummaryCards } from "@/components/MemberSummary";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, type Page } from "@/lib/api";
import type { Fine, Loan, Profile } from "@/lib/types";
import { formatDate } from "@/lib/utils";

import { LoanTable } from "./LoansPage";

/** U-5: Uyenin kendi profili, borc ozeti, elindeki kitaplar ve cezalari. Backend yalnizca kendi kayitlarini dondurur. */
export function ProfilePage() {
  const qc = useQueryClient();
  const [phone, setPhone] = useState<string | null>(null); // null: duzenlenmiyor
  const [notice, setNotice] = useState("");
  const [finePage, setFinePage] = useState(1);

  const profile = useQuery({ queryKey: ["profile"], queryFn: () => api<Profile>("/uyelik/me/") });
  const active = useQuery({ queryKey: ["loans", "mine", "active"], queryFn: () => api<Page<Loan>>("/odunc/loans/", { params: { status: "AKTIF" } }) });
  const fines = useQuery({
    queryKey: ["fines", "mine", finePage],
    queryFn: () => api<Page<Fine>>("/ceza/", { params: { page: finePage } }),
    placeholderData: keepPreviousData,
  });

  const savePhone = useMutation({
    mutationFn: (value: string) => api<Profile>("/uyelik/me/", { method: "PATCH", body: { phone: value } }),
    onSuccess: (p) => {
      qc.setQueryData(["profile"], p);
      setPhone(null);
      setNotice("Telefon numaranız güncellendi.");
    },
  });
  const renew = useMutation({
    mutationFn: (id: number) => api<Loan>(`/odunc/loans/${id}/renew/`, { method: "POST" }),
    onSuccess: (loan) => {
      setNotice(`${loan.book_title} için süre uzatıldı. Yeni son teslim: ${formatDate(loan.due_date)}.`);
      qc.invalidateQueries({ queryKey: ["loans"] });
      qc.invalidateQueries({ queryKey: ["profile"] });
    },
  });

  const p = profile.data;
  if (profile.error) return <ErrorAlert error={profile.error} />;
  if (!p) return <p className="text-sm text-muted-foreground">Yükleniyor…</p>;

  function submitPhone(e: FormEvent) {
    e.preventDefault();
    setNotice("");
    savePhone.mutate(phone ?? "");
  }

  return (
    <>
      <div className="grid gap-1">
        <h1 className="text-xl font-semibold">Profilim</h1>
        <p className="text-sm text-muted-foreground">Ad ve e-posta değişikliği için kütüphane görevlisine başvurun.</p>
      </div>
      <ErrorAlert error={savePhone.error ?? renew.error} />
      {notice && <SuccessAlert>{notice}</SuccessAlert>}

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <CardTitle>
            {p.name} <span className="font-normal text-muted-foreground">· Üye no {p.id}</span>
          </CardTitle>
          <Badge tone={p.status === "AKTIF" ? "success" : "warning"}>{p.status_display}</Badge>
        </CardHeader>
        <CardContent className="grid gap-4 text-sm">
          {p.status === "ASKIDA" && (
            <p className="rounded-md border border-warning/40 bg-warning/10 px-3 py-2">
              {p.suspension_reason === "BORC"
                ? "Üyeliğiniz borç limiti aşıldığı için askıda. Borcunuz limitin altına inince otomatik olarak açılır."
                : "Üyeliğiniz kütüphane tarafından askıya alındı. Bilgi için kütüphaneye başvurun."}{" "}
              Askıdaki üye ödünç alamaz, süre uzatamaz ve rezervasyon yapamaz.
            </p>
          )}
          <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <dt className="text-xs text-muted-foreground">E-posta (kullanıcı adı)</dt>
              <dd>{p.email}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Telefon</dt>
              <dd>
                {phone === null ? (
                  <span className="flex items-center gap-2">
                    {p.phone || "—"}
                    <Button variant="ghost" size="sm" onClick={() => setPhone(p.phone)}>
                      Değiştir
                    </Button>
                  </span>
                ) : (
                  <form className="flex items-center gap-2" onSubmit={submitPhone}>
                    <Input id="profile-phone" autoFocus className="h-8" value={phone} onChange={(e) => setPhone(e.target.value)} />
                    <Button size="sm" type="submit" disabled={savePhone.isPending}>
                      Kaydet
                    </Button>
                    <Button size="sm" type="button" variant="ghost" onClick={() => setPhone(null)}>
                      Vazgeç
                    </Button>
                  </form>
                )}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Üyelik tarihi</dt>
              <dd>{formatDate(p.join_date)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Tür tercihleri</dt>
              <dd>{p.category_names.length ? p.category_names.join(", ") : "—"}</dd>
            </div>
          </dl>
          <Link className="text-primary underline" to="/parola">
            Parolamı değiştir
          </Link>
        </CardContent>
      </Card>

      <MemberSummaryCards summary={p.summary} />

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <CardTitle>Elimdeki kitaplar</CardTitle>
          <Link className="text-sm text-primary underline" to="/oduncler">
            Tüm ödünç geçmişim →
          </Link>
        </CardHeader>
        <CardContent>
          <ErrorAlert error={active.error} />
          <LoanTable
            loans={active.data?.results ?? []}
            actions={(loan) =>
              !loan.is_overdue &&
              loan.renew_count === 0 && (
                <Button variant="outline" size="sm" disabled={renew.isPending} onClick={() => renew.mutate(loan.id)}>
                  Süreyi uzat
                </Button>
              )
            }
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <CardTitle>Cezalarım</CardTitle>
          <Link className="text-sm text-primary underline" to="/cezalar">
            Ceza ve borç ekranı →
          </Link>
        </CardHeader>
        <CardContent>
          <ErrorAlert error={fines.error} />
          <FineTable fines={fines.data?.results ?? []} />
          <Pager page={finePage} count={fines.data?.count ?? 0} onChange={setFinePage} />
        </CardContent>
      </Card>
    </>
  );
}
