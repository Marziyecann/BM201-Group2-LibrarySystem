import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { ErrorAlert, Pager, SuccessAlert, TemporaryPassword } from "@/components/feedback";
import { FineTable, MemberSummaryCards } from "@/components/MemberSummary";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";
import { api, type Page } from "@/lib/api";
import type { Fine, Loan, Member, MemberSummary, ReturnResult } from "@/lib/types";
import { formatDate } from "@/lib/utils";

import { LoanTable } from "./LoansPage";
import { returnNotice } from "./OverduePage";

/** U-4: Personel icin uyenin bilgileri, ozeti, odunc ve ceza gecmisi (/uyeler/:id). */
export function MemberDetailPage() {
  const id = Number(useParams().id);
  const qc = useQueryClient();
  const [loanQuery, setLoanQuery] = useState({ status: "", page: 1 });
  const [finePage, setFinePage] = useState(1);
  const [notice, setNotice] = useState("");
  const [account, setAccount] = useState<Member | null>(null);

  const member = useQuery({ queryKey: ["members", id], queryFn: () => api<Member>(`/uyelik/members/${id}/`) });
  const summary = useQuery({ queryKey: ["members", id, "summary"], queryFn: () => api<MemberSummary>(`/uyelik/members/${id}/summary/`) });
  const loans = useQuery({
    queryKey: ["loans", { member: id, ...loanQuery }],
    queryFn: () => api<Page<Loan>>("/odunc/loans/", { params: { member: id, ...loanQuery } }),
    placeholderData: keepPreviousData,
  });
  const fines = useQuery({
    queryKey: ["fines", { member: id, page: finePage }],
    queryFn: () => api<Page<Fine>>("/ceza/", { params: { member: id, page: finePage } }),
    placeholderData: keepPreviousData,
  });
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["members"] });
    qc.invalidateQueries({ queryKey: ["loans"] });
    qc.invalidateQueries({ queryKey: ["fines"] });
  };

  const memberAction = useMutation({
    mutationFn: (name: "suspend" | "activate" | "create-account") => api<Member>(`/uyelik/members/${id}/${name}/`, { method: "POST" }),
    onSuccess: (m) => {
      if (m.temporary_password) setAccount(m);
      refresh();
    },
  });
  const loanAction = useMutation({
    mutationFn: ({ loan, name }: { loan: number; name: "return" | "renew" }) =>
      api<ReturnResult>(`/odunc/loans/${loan}/${name}/`, { method: "POST" }),
    onSuccess: (loan, { name }) => {
      setNotice(name === "return" ? returnNotice(loan) : `Süre uzatıldı. Yeni son teslim: ${formatDate(loan.due_date)}.`);
      refresh();
    },
  });

  const m = member.data;
  if (member.error) return <ErrorAlert error={member.error} />;
  if (!m) return <p className="text-sm text-muted-foreground">Yükleniyor…</p>;

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="grid gap-1">
          <Link className="text-sm text-primary underline" to="/uyeler">
            ← Üyeler
          </Link>
          <h1 className="text-xl font-semibold">
            {m.name} <span className="font-normal text-muted-foreground">#{m.id}</span>
          </h1>
          <p className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <Badge tone={m.status === "AKTIF" ? "success" : "warning"}>
              {m.status_display}
              {m.suspension_reason && ` · ${m.suspension_reason_display}`}
            </Badge>
            <span>{m.email || "e-posta yok"}</span>·<span>{m.phone || "telefon yok"}</span>·<span>Katılım {formatDate(m.join_date)}</span>·
            <span>{m.username ? `Hesap: ${m.username}` : "Giriş hesabı yok"}</span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link className={buttonVariants({ size: "sm" })} to={`/hizli-islem?uye=${m.id}`}>
            Ödünç ver
          </Link>
          {m.status === "AKTIF" ? (
            <Button variant="outline" size="sm" onClick={() => memberAction.mutate("suspend")}>
              Askıya al
            </Button>
          ) : (
            <Button variant="outline" size="sm" onClick={() => memberAction.mutate("activate")}>
              Aktifleştir
            </Button>
          )}
          {!m.username && (
            <Button variant="outline" size="sm" disabled={!m.email} onClick={() => memberAction.mutate("create-account")}>
              Hesap aç
            </Button>
          )}
        </div>
      </div>
      {account?.temporary_password && account.username && (
        <TemporaryPassword username={account.username} password={account.temporary_password} onClose={() => setAccount(null)} />
      )}
      <ErrorAlert error={memberAction.error ?? loanAction.error ?? summary.error} />
      {notice && <SuccessAlert>{notice}</SuccessAlert>}
      {summary.data && <MemberSummaryCards summary={summary.data} />}

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-end justify-between gap-3">
          <CardTitle>Ödünç geçmişi</CardTitle>
          <Label>
            Durum
            <Select id="detail-loan-status" value={loanQuery.status} onChange={(e) => setLoanQuery({ status: e.target.value, page: 1 })}>
              <option value="">Tümü</option>
              <option value="AKTIF">Aktif</option>
              <option value="IADE_EDILDI">İade edildi</option>
              <option value="KAYIP">Kayıp</option>
            </Select>
          </Label>
        </CardHeader>
        <CardContent>
          <ErrorAlert error={loans.error} />
          <LoanTable
            loans={loans.data?.results ?? []}
            actions={(loan) =>
              loan.status === "AKTIF" && (
                <>
                  <Button size="sm" onClick={() => loanAction.mutate({ loan: loan.id, name: "return" })}>
                    İade al
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => loanAction.mutate({ loan: loan.id, name: "renew" })}>
                    Uzat
                  </Button>
                </>
              )
            }
          />
          <Pager page={loanQuery.page} count={loans.data?.count ?? 0} onChange={(page) => setLoanQuery({ ...loanQuery, page })} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <CardTitle>Ceza geçmişi</CardTitle>
          {/* Tahsilat ve iptal Taha'nin Ceza ve borc ekraninda (C-2, C-4); orada uye no #{m.id} ile suzulur. */}
          <Link className="text-sm text-primary underline" to="/cezalar">
            Tahsil et / iptal: Ceza ve borç ekranı (üye no {m.id}) →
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
