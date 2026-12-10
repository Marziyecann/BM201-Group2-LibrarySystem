import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";

import { ErrorAlert, Pager, SuccessAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Table, Td, Th } from "@/components/ui/table";
import { api, type Page } from "@/lib/api";
import type { Loan } from "@/lib/types";
import { formatDate } from "@/lib/utils";

export function LoanStatus({ loan }: { loan: Loan }) {
  if (loan.is_overdue) return <Badge tone="danger">Gecikmiş</Badge>;
  return <Badge tone={loan.status === "AKTIF" ? "info" : "neutral"}>{loan.status_display}</Badge>;
}

/** Personel ekrani: O-1 odunc verme (uye no + barkod), O-2 iade alma, O-3 sure uzatma. */
export function LoansPage() {
  const qc = useQueryClient();
  const barcodeRef = useRef<HTMLInputElement>(null);
  const [lendForm, setLendForm] = useState({ member: "", barcode: "" });
  const [notice, setNotice] = useState("");
  const [query, setQuery] = useState({ status: "AKTIF", member: "", page: 1 });

  const list = useQuery({
    queryKey: ["loans", query],
    queryFn: () => api<Page<Loan>>("/odunc/loans/", { params: query }),
    placeholderData: keepPreviousData,
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["loans"] });

  const lend = useMutation({
    mutationFn: () => api<Loan>("/odunc/loans/", { method: "POST", body: { member: Number(lendForm.member), barcode: lendForm.barcode } }),
    onSuccess: (loan) => {
      setNotice(`${loan.book_title} (${loan.copy_barcode}) ${loan.member_name} adlı üyeye verildi. Son teslim: ${formatDate(loan.due_date)}.`);
      setLendForm({ ...lendForm, barcode: "" }); // ayni uyeye arka arkaya kitap verilebilsin
      barcodeRef.current?.focus();
      refresh();
    },
  });
  const loanAction = useMutation({
    mutationFn: ({ id, name }: { id: number; name: "return" | "renew" }) => api<Loan>(`/odunc/loans/${id}/${name}/`, { method: "POST" }),
    onSuccess: (loan, { name }) => {
      setNotice(
        name === "return"
          ? `${loan.copy_barcode} iade alındı.`
          : `${loan.copy_barcode} için süre uzatıldı. Yeni son teslim: ${formatDate(loan.due_date)}.`,
      );
      refresh();
    },
  });

  function submitLend(e: FormEvent) {
    e.preventDefault();
    setNotice("");
    lend.mutate();
  }

  return (
    <>
      <h1 className="text-xl font-semibold">Ödünç ve iade</h1>
      <Card>
        <CardHeader>
          <CardTitle>Ödünç ver</CardTitle>
          <p className="text-sm text-muted-foreground">
            Kontroller: üye aktif, geciken ödüncü yok, borcu limitin altında, aktif ödünç sınırı dolmamış, nüsha müsait ya da bu üyeye ayrılmış. Güncel sınırlar: <Link className="text-primary underline" to="/kurallar">Kurallar</Link>.
          </p>
        </CardHeader>
        <CardContent className="grid gap-4">
          <form className="flex flex-wrap items-end gap-3" onSubmit={submitLend}>
            <Label>
              Üye no
              <Input
                id="lend-member"
                inputMode="numeric"
                required
                className="w-32"
                value={lendForm.member}
                onChange={(e) => setLendForm({ ...lendForm, member: e.target.value })}
              />
            </Label>
            <Label className="min-w-56 flex-1">
              Nüsha barkodu
              <Input
                id="lend-barcode"
                ref={barcodeRef}
                required
                placeholder="KB000001"
                value={lendForm.barcode}
                onChange={(e) => setLendForm({ ...lendForm, barcode: e.target.value })}
              />
            </Label>
            <Button type="submit" disabled={lend.isPending}>
              Ödünç ver
            </Button>
          </form>
          <ErrorAlert error={lend.error ?? loanAction.error} />
          {notice && <SuccessAlert>{notice}</SuccessAlert>}
        </CardContent>
      </Card>

      <Card>
        <CardContent className="grid gap-4">
          <div className="flex flex-wrap items-end gap-3">
            <Label>
              Durum
              <Select id="loan-status" value={query.status} onChange={(e) => setQuery({ ...query, status: e.target.value, page: 1 })}>
                <option value="AKTIF">Aktif</option>
                <option value="IADE_EDILDI">İade edildi</option>
                <option value="KAYIP">Kayıp</option>
                <option value="">Tümü</option>
              </Select>
            </Label>
            <Label>
              Üye no
              <Input
                id="loan-member"
                inputMode="numeric"
                className="w-32"
                value={query.member}
                onChange={(e) => setQuery({ ...query, member: e.target.value.replace(/\D/g, ""), page: 1 })}
              />
            </Label>
          </div>
          <ErrorAlert error={list.error} />
          <LoanTable
            loans={list.data?.results ?? []}
            showMember
            actions={(loan) =>
              loan.status === "AKTIF" && (
                <>
                  <Button size="sm" onClick={() => loanAction.mutate({ id: loan.id, name: "return" })}>
                    İade al
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => loanAction.mutate({ id: loan.id, name: "renew" })}>
                    Uzat
                  </Button>
                </>
              )
            }
          />
          <Pager page={query.page} count={list.data?.count ?? 0} onChange={(page) => setQuery({ ...query, page })} />
        </CardContent>
      </Card>
    </>
  );
}

export function LoanTable({ loans, showMember, actions }: { loans: Loan[]; showMember?: boolean; actions: (loan: Loan) => ReactNode }) {
  if (!loans.length) return <p className="py-6 text-center text-sm text-muted-foreground">Kayıt yok.</p>;
  return (
    <Table>
      <thead>
        <tr>
          <Th>Barkod</Th>
          <Th>Kitap</Th>
          {showMember && <Th>Üye</Th>}
          <Th>Ödünç</Th>
          <Th>Son teslim</Th>
          <Th>İade</Th>
          <Th>Durum</Th>
          <Th className="text-right">İşlem</Th>
        </tr>
      </thead>
      <tbody>
        {loans.map((loan) => (
          <tr key={loan.id}>
            <Td className="font-mono text-xs">{loan.copy_barcode}</Td>
            <Td className="max-w-72 truncate" title={loan.book_title}>
              {loan.book_title}
            </Td>
            {showMember && (
              <Td>
                {loan.member_name} <span className="text-muted-foreground">#{loan.member}</span>
              </Td>
            )}
            <Td className="tabular-nums">{formatDate(loan.loan_date)}</Td>
            <Td className={loan.is_overdue ? "font-medium text-destructive tabular-nums" : "tabular-nums"}>
              {formatDate(loan.due_date)}
              {loan.renew_count > 0 && <span className="text-xs text-muted-foreground"> (uzatıldı)</span>}
            </Td>
            <Td className="tabular-nums">{formatDate(loan.return_date)}</Td>
            <Td>
              <LoanStatus loan={loan} />
            </Td>
            <Td>
              <div className="flex justify-end gap-1">{actions(loan)}</div>
            </Td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}
