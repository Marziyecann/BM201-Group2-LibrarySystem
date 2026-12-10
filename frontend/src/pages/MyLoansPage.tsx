import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { ErrorAlert, Pager, SuccessAlert } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { api, type Page } from "@/lib/api";
import type { Loan } from "@/lib/types";
import { formatDate } from "@/lib/utils";

import { LoanTable } from "./LoansPage";

/** Uye ekrani: kendi oduncleri (backend yalnizca kendi kayitlarini dondurur) ve O-3 sure uzatma. */
export function MyLoansPage() {
  const qc = useQueryClient();
  const [page, setPage] = useState(1);
  const [notice, setNotice] = useState("");
  const list = useQuery({ queryKey: ["loans", "mine", page], queryFn: () => api<Page<Loan>>("/odunc/loans/", { params: { page } }) });
  const renew = useMutation({
    mutationFn: (id: number) => api<Loan>(`/odunc/loans/${id}/renew/`, { method: "POST" }),
    onSuccess: (loan) => {
      setNotice(`Süre uzatıldı. Yeni son teslim: ${formatDate(loan.due_date)}.`);
      qc.invalidateQueries({ queryKey: ["loans"] });
    },
  });

  return (
    <>
      <div className="grid gap-1">
        <h1 className="text-xl font-semibold">Ödünçlerim</h1>
        <p className="text-sm text-muted-foreground">Uzatma hakkı ve süresi <Link className="text-primary underline" to="/kurallar">Kurallar</Link> sayfasında yazar. Gecikmiş ya da bekleyeni olan kitap uzatılamaz.</p>
      </div>
      <Card>
        <CardContent className="grid gap-4">
          <ErrorAlert error={list.error ?? renew.error} />
          {notice && <SuccessAlert>{notice}</SuccessAlert>}
          <LoanTable
            loans={list.data?.results ?? []}
            actions={(loan) =>
              loan.status === "AKTIF" &&
              !loan.is_overdue &&
              loan.renew_count === 0 && (
                <Button variant="outline" size="sm" disabled={renew.isPending} onClick={() => renew.mutate(loan.id)}>
                  Süreyi uzat
                </Button>
              )
            }
          />
          <Pager page={page} count={list.data?.count ?? 0} onChange={setPage} />
        </CardContent>
      </Card>
    </>
  );
}
